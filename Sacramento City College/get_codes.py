"""Read course descriptions in Sacramento City College's official catalog."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

COLLEGE_URL = 'https://scc.losrios.edu/catalog'
PROGRAM_INDEX = re.compile(r'^/\d{4}-\d{4}-official-catalog/programs-of-study/list-of-programs$')
COURSE_CODE = re.compile(r'^([A-Z0-9&]+ [A-Z]*\d+[A-Z0-9]*(?:\.\d+)?)\s')


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        home = request(session, 'GET', COLLEGE_URL)
        catalog = BeautifulSoup(home.text, 'html.parser').find('a', href=PROGRAM_INDEX)
        if catalog is None:
            raise ValueError('Sacramento City College did not link to an official catalog.')
        index_url = urljoin(home.url, catalog['href'])
        index = request(session, 'GET', index_url)
        programs = {
            urljoin(index.url, link['href'])
            for link in BeautifulSoup(index.text, 'html.parser').select(
                'main a[href*="/list-of-programs/"]'
            )
        }
        if not programs:
            raise ValueError('No Sacramento City College program pages found.')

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
