"""Read UCSB's active academic catalog and PaCE search, including UCEAP."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.coursedog_catalog import fetch_active_courses
from _common.destiny_catalog import SEARCH
from _common.noncredit import instructional
from _common.scraper_http import request

CATALOG = 'https://catalog.ucsb.edu'
PACE = 'https://enroll.professional.ucsb.edu'
PRACTICE = re.compile(
    r'mock exams?|guided exercises|mock interviews and feedback|hands-on trainings in the cleanroom|'
    r'conducting behavior assessments under the direct supervision|clinical internship in child life',
    re.I,
)


def extension(session):
    seen = set()
    url = PACE + SEARCH
    while url:
        page = BeautifulSoup(request(session, 'GET', url).content, 'html.parser')
        links = page.select('td .courseName a[href*="courseId="]')
        if not links:
            raise ValueError(f'Empty PaCE results at {url}')
        for link in links:
            profile = urljoin(url, link['href'])
            if profile in seen:
                raise ValueError(f'Repeated PaCE listing at {profile}')
            seen.add(profile)
            # CPA courses share one redirected program page. The results
            # table retains the individual identifiers for all four courses.
            code = ' '.join(link.find_parent('td').select_one('.courseCode').text.split())
            if re.search(r' (?:EAP|X[1-4])', code):
                # Study abroad or academic/professional credit coursework.
                yield code
                continue
            detail = BeautifulSoup(request(requests, 'GET', profile).content, 'html.parser')
            parts = detail.select('.courseDescriptionCollapsibleWrapper')
            if not parts:
                raise ValueError(f'Missing PaCE description at {profile}')
            description = ' '.join(part.get_text(' ', strip=True) for part in parts)
            if instructional(link.get_text(strip=True), description, extra_evidence=PRACTICE):
                yield code
        following = page.select_one('a[title="Next page"][href]')
        url = urljoin(url, following['href']) if following else None
    print(f'PaCE listings: {len(seen)}')


def fetch_codes() -> list[str]:
    rows = fetch_active_courses(CATALOG, use_catalog_filters=True)
    codes = [f"{row['subjectCode']} {row['courseNumber']}" for row in rows]
    with requests.Session() as session:
        codes.extend(extension(session))
    print(f'Academic: {len(rows)}, PaCE selected: {len(codes) - len(rows)}')
    return codes
