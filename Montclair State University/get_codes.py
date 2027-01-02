import re
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_URL = 'http://catalog.montclair.edu/coursesaz/'
SUBJECT_PATH = re.compile(r'/coursesaz/[^/]+/')


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        index = BeautifulSoup(request(session, 'GET', CATALOG_URL).text, 'html.parser')
        subjects = sorted({
            urljoin(CATALOG_URL, link['href'])
            for link in index.select('a[href]')
            if SUBJECT_PATH.fullmatch(urlsplit(link['href']).path)
        })
        if not subjects:
            raise ValueError(f'No subjects found at {CATALOG_URL}')

        for url in subjects:
            page = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            titles = page.select('.courseblocktitle')
            if not titles:
                raise ValueError(f'No courses found at {url}')
            for title in titles:
                # Courseleaf separates the code from the title with two spaces.
                fields = re.split(r'\s{2,}', title.get_text().strip(), maxsplit=1)
                if len(fields) != 2:
                    raise ValueError(f'Unexpected course heading at {url}: {title.get_text()}')
                codes.append(' '.join(fields[0].split()))

    return codes
