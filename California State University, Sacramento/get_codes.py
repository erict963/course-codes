"""Read Sacramento State's current undergraduate and graduate course catalog."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

COURSES_URL = 'https://catalog.csus.edu/courses-a-z/'
SUBJECT_PATH = re.compile(r'/courses-a-z/[^/]+/')
COURSE_TITLE = '.courseblocktitle .title'


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        index = BeautifulSoup(request(session, 'GET', COURSES_URL).text, 'html.parser')
        subjects = dict.fromkeys(
            link['href'] for link in index.select('#textcontainer a[href]')
            if SUBJECT_PATH.fullmatch(link['href']) and link['href'] != '/courses-a-z/how-to-read/'
        )
        if not subjects:
            raise ValueError(f'No course subjects found at {COURSES_URL}.')

        for path in subjects:
            url = urljoin(COURSES_URL, path)
            catalog = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            titles = catalog.select(COURSE_TITLE)
            if not titles:
                raise ValueError(f'No courses found at {url}.')
            for title in titles:
                label = ' '.join(title.get_text(' ', strip=True).split())
                code, separator, _ = label.partition('. ')
                if not separator:
                    raise ValueError(f'Missing course-code delimiter in {label!r} at {url}.')
                codes.append(code)

    return codes
