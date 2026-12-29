"""Read the university's complete course inventories and the School of Law."""

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

INVENTORIES = (
    'https://catalog.ua.edu/undergraduate/about/academic-regulations/records/all-courses/',
    'https://catalog.ua.edu/graduate/about/academic-policies/all-courses/',
    'https://catalog.ua.edu/law/',
)


def fetch_codes() -> list[str]:
    codes = set()
    with requests.Session() as session:
        for url in INVENTORIES:
            page = BeautifulSoup(request(session, 'GET', url).content, 'html.parser')
            rows = page.select('.courseblock')
            if not rows:
                raise ValueError(f'Empty course inventory at {url}')
            print(f'{url}: {len(rows)} listings')
            for row in rows:
                code = row['data-code'].strip()
                if not code:
                    raise ValueError(f'Missing course identifier at {url}')
                codes.add(code)
    # Chemistry candidacy defense and music education admission exam.
    return sorted(codes - {'CH 681', 'MUE 631'})
