"""Read the Miami University General Bulletin across all campuses."""

from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_URL = 'https://bulletin.miamioh.edu/courses-instruction/'


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        index = BeautifulSoup(request(session, 'GET', CATALOG_URL).text, 'html.parser')
        subjects = dict.fromkeys(
            link['href'] for link in index.select('#textcontainer a[href^="/courses-instruction/"]')
            if link["href"] != "/courses-instruction/general-information/"

        )
        if not subjects:
            raise ValueError(f'No course subjects found at {CATALOG_URL}.')

        for subject in subjects:
            url = urljoin(CATALOG_URL, subject)
            page = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            headings = page.select('#textcontainer .courseblocktitle strong')
            if not headings:
                raise ValueError(f'No course titles found at {url}.')
            for heading in headings:
                title = heading.get_text(' ', strip=True)
                code, separator, _ = title.partition('. ')
                if not separator or not code:
                    raise ValueError(f'Missing course code in {title!r} at {url}.')
                codes.extend(' '.join(identifier.split()) for identifier in code.split('/'))

    return codes
