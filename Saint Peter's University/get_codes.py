"""Read both levels of Saint Peter's University Courses of Instruction."""

import re

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG = 'https://catalogs.saintpeters.edu/{}/coursesofinstruction/'
# One Card and billing placeholders, pending defense status, and standalone exams.
NON_COURSES = {'ACE-101', 'GRAD-000', 'DISS-890', 'DS-860', 'GB-860', 'GE-699'}


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        for level in ('undergraduate', 'graduate'):
            url = CATALOG.format(level)
            response = request(session, 'GET', url)
            soup = BeautifulSoup(response.content, 'html.parser')
            headings = soup.select('.courseblocktitle')
            if not headings:
                raise ValueError(f'No course headings at {url}')
            for heading in headings:
                code = heading.get_text(strip=True).split('.', 1)[0]
                if not re.fullmatch(r'[A-Z]+-[0-9]+[A-Z]*', code):
                    raise ValueError(f'Unexpected course code at {url}: {code!r}')
                if code not in NON_COURSES:
                    codes.append(code)
    return codes
