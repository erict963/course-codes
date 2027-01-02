from urllib.parse import urldefrag, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_URL = 'https://catalog.vcccd.edu/moorpark/'
PROGRAMS_PATH = '/moorpark/programs-courses/'


def fetch_codes() -> list[str]:
    def get_page(url):
        return BeautifulSoup(request(session, 'GET', url).text, 'html.parser')

    with requests.Session() as session:
        index = get_page(urljoin(CATALOG_URL, PROGRAMS_PATH))
        subjects = sorted({
            urljoin(CATALOG_URL, link['href'])
            for link in index.select('#disciplinesandprogramstextcontainer a[href]')
            if link['href'].startswith(PROGRAMS_PATH)
            and urlsplit(link['href']).path.removeprefix(PROGRAMS_PATH).count('/') == 1
        })
        if not subjects:
            raise ValueError('No subjects found in the Moorpark catalog')

        codes = []
        for url in subjects:
            page = get_page(url)
            entries = page.select('.courseblock .detail-code')
            if not entries and page.select_one('a[href="#coursestextcontainer"]'):
                raise ValueError(f'No courses found in the Courses tab at {url}')
            codes.extend(' '.join(entry.get_text().split()) for entry in entries)
        if not codes:
            raise ValueError('No course descriptions found in the Moorpark catalog')

        addendum = get_page(urljoin(CATALOG_URL, 'addendum/'))
        if not addendum.select_one('#textcontainer'):
            raise ValueError('Missing Moorpark catalog addendum content')
        codes.extend(
            ' '.join(link.get_text().split())
            for link in addendum.select('#textcontainer a.bubblelink.code')
        )
        programs = sorted({
            urljoin(CATALOG_URL, urldefrag(link['href']).url)
            for link in addendum.select(f'#textcontainer a[href^="{PROGRAMS_PATH}"]')
        })
        for url in programs:
            page = get_page(url)
            for entry in page.select('#contentarea .sc_courselist .codecol a.bubblelink.code'):
                codes.append(' '.join(entry.get_text().split()))

    return codes
