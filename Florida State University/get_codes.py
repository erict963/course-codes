"""Read the active courses in Florida State's General Bulletin."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.coursedog_catalog import fetch_active_courses
from _common.scraper_http import request

CATALOG_ORIGIN = 'https://bulletin.fsu.edu'
INTERNATIONAL_COURSES = 'https://international.fsu.edu/courses'
INTERNATIONAL_CODE = re.compile(r'([A-Z]+)\s*(\d{4}[A-Z]*)(?:\s*\|\s*Section\s+\w+)?')
OFFER_FILTER = {
    'id': 'offerNumber-course',
    'condition': 'field',
    'name': 'offerNumber',
    'inputType': 'number',
    'group': 'course',
    'type': 'isNot',
    'value': 99,
}


def fetch_codes() -> list[str]:
    codes = []
    for row in fetch_active_courses(CATALOG_ORIGIN, OFFER_FILTER):
        code = row['code']
        if code == 'LAW****':
            continue  # Transfer credit placeholder.
        subject = row['subjectCode']
        if not code.startswith(subject) or code == subject:
            raise ValueError(f'Unexpected Florida State course code {code!r} for {subject!r}.')
        # The public heading is authoritative when the catalog-number field disagrees.
        codes.append(f'{subject} {code.removeprefix(subject).strip()}')

    with requests.Session() as session:
        url = INTERNATIONAL_COURSES
        seen_pages = set()
        while url:
            if url in seen_pages:
                raise ValueError(f'International Programs course page repeated at {url}.')
            seen_pages.add(url)
            response = request(session, 'GET', url)
            page = BeautifulSoup(response.text, 'html.parser')
            listings = page.select('.views-field-field-course-id .field-content')
            if not listings:
                raise ValueError(f'No International Programs courses found at {url}.')
            for listing in listings:
                identifier = listing.get_text(' ', strip=True)
                match = INTERNATIONAL_CODE.fullmatch(identifier)
                if not match:
                    raise ValueError(f'Unexpected international course identifier {identifier!r}.')
                codes.append(f'{match[1]} {match[2]}')
            next_link = page.select_one('.pager a[rel="next"][href]')
            url = urljoin(url, next_link['href']) if next_link else None
    return codes
