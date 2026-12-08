"""Read the university catalog and the Downtown Paralegal Studies listings."""

import re

import requests
from bs4 import BeautifulSoup

from _common.acalog_catalog import fetch_course_identifiers
from _common.scraper_http import request

PARALEGAL_URL = (
    'https://www.calstatela.edu/dtla/paralegal-studies-certificate-program-downtown-la'
)


def fetch_codes() -> list[str]:
    codes = fetch_course_identifiers('https://ecatalog.calstatela.edu/index.php')
    with requests.Session() as session:
        page = BeautifulSoup(request(session, 'GET', PARALEGAL_URL).text, 'html.parser')
    paralegal_codes = []
    for course in page.select('main strong'):
        label = ' '.join(course.get_text(' ', strip=True).split())
        match = re.match(r'^PLS \d{4}\b', label)
        if match:
            paralegal_codes.append(match[0])
    if not paralegal_codes:
        raise ValueError(f'No Paralegal Studies courses found at {PARALEGAL_URL}.')
    return codes + paralegal_codes
