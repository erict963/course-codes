"""Read the Coastline College course index and catalog addendum."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_URL = 'https://catalog.cccd.edu/coastline/'
COURSE_PATH = re.compile(r'/coastline/courses/[^/]+/')


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        catalog = BeautifulSoup(request(session, 'GET', CATALOG_URL).text, 'html.parser')
        index_url = urljoin(CATALOG_URL, 'courses/')
        index = BeautifulSoup(request(session, 'GET', index_url).text, 'html.parser')
        codes = []
        for link in index.select('#textcontainer a[href]'):
            if not COURSE_PATH.fullmatch(link['href']):
                continue
            label = ' '.join(link.get_text(' ', strip=True).split())
            code, separator, _ = label.partition(' - ')
            if not separator:
                raise ValueError(f'Missing course-code delimiter in {label!r} at {index_url}.')
            codes.append(code)
        if not codes:
            raise ValueError(f'No course codes found at {index_url}.')

        for link in catalog.select('a[href="/coastline/catalog-addendum/"]')[:1]:
            url = urljoin(CATALOG_URL, link['href'])
            addendum = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            content = addendum.select_one('#textcontainer')
            if content is None:
                raise ValueError(f'No catalog addendum content found at {url}.')
            for course_link in content.select('.sc_courseinline a.code'):
                codes.append(' '.join(course_link.get_text(' ', strip=True).split()))

    return codes
