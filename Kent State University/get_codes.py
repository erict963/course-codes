"""Read Kent State's undergraduate, graduate, and professional course catalog."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_URL = 'https://catalog.kent.edu/coursesaz/'
FLORENCE_URL = 'https://www.kent.edu/globaleducation/education-abroad/florence-semester-courses'
FLORENCE_CODE = re.compile(r'^Course Name\s*:\s*([A-Z]+)\s+(\d{5})\b')


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        index = BeautifulSoup(request(session, 'GET', CATALOG_URL).text, 'html.parser')
        paths = dict.fromkeys(
            link['href'] for link in index.select('#textcontainer a[href^="/coursesaz/"]')
            if link['href'] != '/coursesaz/'
        )
        if not paths:
            raise ValueError(f'No course subjects found at {CATALOG_URL}.')

        for path in paths:
            url = urljoin(CATALOG_URL, path)
            subject = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            inventory = subject.select_one('#textcontainer')
            if inventory is None:
                raise ValueError(f'No course inventory found at {url}.')
            headings = inventory.select('.courseblocktitle strong')
            if not headings and inventory.get_text(strip=True):
                raise ValueError(f'No course titles found at {url}.')
            for heading in headings:
                title = heading.get_text()
                code, separator, _ = title.partition('\xa0\xa0')
                if not separator or not code.strip():
                    raise ValueError(f'Missing course code in {title!r} at {url}.')
                codes.append(' '.join(code.split()))

        florence = BeautifulSoup(request(session, 'GET', FLORENCE_URL).text, 'html.parser')
        florence_codes = [
            ' '.join(match.groups())
            for paragraph in florence.select('p')
            if (match := FLORENCE_CODE.match(paragraph.get_text(' ', strip=True)))
        ]
        if not florence_codes:
            raise ValueError(f'No Florence course codes found at {FLORENCE_URL}.')
        codes.extend(florence_codes)

    return codes
