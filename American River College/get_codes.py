"""Read course descriptions in American River College's official catalog."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

COLLEGE_URL = 'https://arc.losrios.edu/'
CATALOG_PATH = re.compile(r'^/\d{4}-\d{4}-official-catalog$')
COURSE_CODE = re.compile(r'^([A-Z0-9&]+ [A-Z]*\d+[A-Z0-9]*(?:\.\d+)?)\s')


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        home = request(session, 'GET', COLLEGE_URL)
        catalog = BeautifulSoup(home.text, 'html.parser').find('a', href=CATALOG_PATH)
        if catalog is None:
            raise ValueError('American River College did not link to an official catalog.')
        index_url = urljoin(home.url, catalog['href'] + '/programs-of-study/list-of-programs')
        index = request(session, 'GET', index_url)
        programs = {
            urljoin(index.url, link['href'])
            for link in BeautifulSoup(index.text, 'html.parser').select(
                'main a[href*="/list-of-programs/"]'
            )
        }
        if not programs:
            raise ValueError('No American River College program pages found.')

        for url in sorted(programs):
            response = request(session, 'GET', url)
            page = BeautifulSoup(response.text, 'html.parser')
            for heading in page.select('#tabpanel-3 h3'):
                title = ' '.join(heading.stripped_strings)
                match = COURSE_CODE.match(title)
                if match is None:
                    raise ValueError(f'Unexpected course heading at {url}: {title!r}')
                codes.append(match[1])

    return codes
