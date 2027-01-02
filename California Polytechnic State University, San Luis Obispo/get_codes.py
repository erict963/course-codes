"""Read the Cal Poly course catalog and its published updates."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

COURSES_URL = 'https://catalog.calpoly.edu/courses/'
UPDATES_URL = 'https://catalog.calpoly.edu/about/updates/'
SUBJECT_PATH = re.compile(r'/courses/[^/]+/')
UPDATE_CODE = re.compile(r'[A-Z]+(?:\s*/\s*[A-Z]+)* [0-9]{3,4}[A-Z]?')


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        index = BeautifulSoup(request(session, 'GET', COURSES_URL).text, 'html.parser')
        subjects = dict.fromkeys(
            link['href'] for link in index.select('#cl-menu a[href]')
            if SUBJECT_PATH.fullmatch(link['href'])
        )
        if not subjects:
            raise ValueError(f'No course subjects found at {COURSES_URL}')

        for path in subjects:
            url = urljoin(COURSES_URL, path)
            subject = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            entries = subject.select('.courseblocktitle .courseblockcode')
            if not entries:
                raise ValueError(f'No course codes found at {url}')
            codes.extend(' '.join(entry.get_text(' ', strip=True).split()) for entry in entries)

        updates = BeautifulSoup(request(session, 'GET', UPDATES_URL).text, 'html.parser')
        rows = updates.select('.tbl_catalogupdates td.column0')
        if not rows:
            raise ValueError(f'No catalog update rows found at {UPDATES_URL}')
        # The first column names either a program or the affected course.
        # A slash between subject prefixes forms one identifier in the supplement.
        for row in rows:
            label = ' '.join(row.get_text(' ', strip=True).split())
            if UPDATE_CODE.fullmatch(label):
                codes.append(re.sub(r'\s*/\s*', '/', label))

    return codes
