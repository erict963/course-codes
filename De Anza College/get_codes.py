"""Read De Anza's public eLumen course catalog."""

import re

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_YEAR = '2026-2027'
TENANT = 'deanza.elumenapp.com'
API = 'https://api-prod.elumenapp.com/catalog/sites/publish/content'
COURSE_NUMBER = re.compile(r'[CD]\d[\dA-Z,.]+')


def read_page(session: requests.Session, slug: str) -> BeautifulSoup:
    response = request(session, 'GET', f'{API}/{CATALOG_YEAR},{slug}', params={'tenant': TENANT})
    return BeautifulSoup(response.text, 'html.parser')


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        index = read_page(session, 'course-listings')
        subjects = [
            link['href'].split('/', 1)[1]
            for link in index.select('a.stretched-link[href$="-courses"]')
            if link['href'].startswith(f'{CATALOG_YEAR}/')
        ]
        if not subjects:
            raise ValueError('No De Anza College catalog subjects found.')

        for slug in [*dict.fromkeys(subjects), 'noncredit-course-listings']:
            page = read_page(session, slug)
            cards = page.select('.course-item[data-code]')
            if not cards:
                raise ValueError(f'No De Anza College courses found on {slug}.')
            for card in cards:
                catalog_code = ' '.join(card['data-code'].split())
                prefix, _, number = catalog_code.rpartition(' ')
                if not prefix or COURSE_NUMBER.fullmatch(number) is None:
                    raise ValueError(f'Unexpected De Anza College identifier on {slug}: {catalog_code!r}')
                # The public catalog display removes the local D prefix, zero padding,
                # and placeholder period. Common Course Numbers retain the C prefix.
                number = number.rstrip('.')
                if number.startswith('D'):
                    number = number[1:].lstrip('0')
                codes.append(f"{prefix.replace(' ', '')} {number}")

    return codes
