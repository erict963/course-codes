"""Read Iowa State's undergraduate, graduate, and professional course catalog."""

from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_URL = 'https://catalog.iastate.edu/azcourses/'
# The 2026–27 index links to a missing path for User Experience Design.
SUBJECT_PATHS = {'/azcourses/userexperiencedesign/': '/azcourses/uxd/'}


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        index = BeautifulSoup(request(session, 'GET', CATALOG_URL).text, 'html.parser')
        paths = dict.fromkeys(
            SUBJECT_PATHS.get(link['href'], link['href'])
            for link in index.select('#textcontainer a[href^="/azcourses/"]')
            if link['href'] != '/azcourses/'
        )
        if not paths:
            raise ValueError(f'No course subjects found at {CATALOG_URL}.')

        for path in paths:
            url = urljoin(CATALOG_URL, path)
            subject = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            inventory = subject.select_one('#courseinventorycontainer .courses')
            if inventory is None:
                raise ValueError(f'No course inventory found at {url}.')
            headings = inventory.select('.courseblocktitle strong')
            if not headings and inventory.get_text(strip=True):
                raise ValueError(f'No course titles found at {url}.')
            for heading in headings:
                title = heading.get_text(' ', strip=True)
                code, separator, _ = title.partition(':')
                if not separator or not code.strip():
                    raise ValueError(f'Missing course code in {title!r} at {url}.')
                codes.append(' '.join(code.split()))

    return codes
