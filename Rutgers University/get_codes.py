import json
import re
from itertools import product

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

SCHEDULE_URL = 'https://classes.rutgers.edu/soc/'
CAMPUSES = (
    'NB', 'NK', 'CM', 'ONLINE_NB', 'ONLINE_NK', 'ONLINE_CM',
    'B', 'CC', 'H', 'CU', 'MC', 'WM', 'L', 'AC', 'J', 'D', 'RV',
)
TERM_ORDER = (0, 1, 7, 9)


def offered_terms(html: str) -> list[tuple[int, int]]:
    page = BeautifulSoup(html, 'html.parser')
    current = json.loads(page.select_one('#initJsonData').get_text())['currentTermDate']
    year = int(current['year'])
    term_index = TERM_ORDER.index(int(current['term']))
    # The schedule builds its picker from the live current term and eight previous terms.
    terms = []
    for _ in range(len(page.select('input[name="semester"]'))):
        terms.append((year, TERM_ORDER[term_index]))
        if term_index == 0:
            year -= 1
        term_index = (term_index - 1) % len(TERM_ORDER)
    if not terms:
        raise ValueError("Rutgers schedule has no term options")
    return terms


def fetch_codes() -> list[str]:
    titles = {}
    with requests.Session() as session:
        terms = offered_terms(request(session, 'GET', SCHEDULE_URL).text)
        for (year, term), campus in product(terms, CAMPUSES):
            # The campus feed includes both levels. The schedule UI filters it client-side.
            courses = request(session, 'GET', SCHEDULE_URL + 'api/courses.json', params={
                'year': year, 'term': term, 'campus': campus,
            }).json()
            if not isinstance(courses, list):
                raise ValueError(f"Unexpected Rutgers course response for {year}/{term} at {campus}")
            print(f'Fetched {len(courses)} courses for {year}/{term} at {campus}')
            for course in courses:
                titles.setdefault(course['courseString'], course['title'])

    codes = [f'{code} {title}'.replace('-', ' ') for code, title in titles.items()]
    return [re.sub(r"""["'().,+/?@]""", '', code) for code in codes]
