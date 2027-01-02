"""Read Georgia Tech's combined undergraduate and graduate catalog."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_URL = 'https://catalog.gatech.edu/coursesaz/'
COURSE_CODE = re.compile(r'^([A-Z]+\s+[0-9][A-Z0-9]{3,4})\.')


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        response = request(session, 'GET', CATALOG_URL)
        catalog = BeautifulSoup(response.text, 'html.parser')
        subjects = catalog.select('#textcontainer a[href^="/coursesaz/"]')
        if not subjects:
            raise ValueError(f'No subjects found at {CATALOG_URL}.')

        for subject in subjects:
            url = urljoin(CATALOG_URL, subject['href'])
            response = request(session, 'GET', url)
            page = BeautifulSoup(response.text, 'html.parser')
            headings = page.select('#textcontainer .courseblocktitle strong')
            if not headings:
                raise ValueError(f'No course headings found at {url}.')

            for heading in headings:
                title = heading.get_text(' ', strip=True)
                match = COURSE_CODE.match(title)
                if not match:
                    raise ValueError(f'Could not extract the course code from {title!r} at {url}.')
                codes.append(' '.join(match[1].split()))

    return codes
