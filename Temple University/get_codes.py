"""Read every term of Temple's public Banner course catalog."""

import re
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import requests

from _common.destiny_catalog import fetch_noncredit
from _common.noncredit import instructional, titled_code
from _common.scraper_http import request

BASE = 'https://prd-xereg.temple.edu/StudentRegistrationSsb/ssb/'
SELECT = BASE + 'term/termSelection?mode=courseSearch'
PAGE_SIZE = 1500
NON_COURSE = re.compile(
    r'MAINTAIN(?:ING)? MATRICULATION|TRANSFER (?:CREDIT|ELECTIVE)|TEST COURSE FOR CD|PLACEHOLDER|PLACEMENT TEST|'
    r'(?:PLACEMENT|COMPREHENSIVE|QUALIFYING|PROFICIENCY) EXAM(?:INATION)?(?:$| \()|'
    r'^COMPETENCY EXAM II?$|^ENROLLED ACT.* EXAM$|^EXAM 3L$',
    re.IGNORECASE,
)


def select_noncredit(code, title, description):
    # The North Philly workshop is a one-week youth activity.
    if code == '1003' and title == 'North Philly Micro Design Challenge':
        return None
    # These profiles describe club activities, cohort registration, or individual
    # talks. Dental faculty biographies also mention unrelated lectures.
    if title in {
        'Gardening Club', 'Labyrinth Self-Discovery and Reflection',
        'Yoga Fundamentals and Gentle Embodiment Series',
        'Rome Scholars - Temple Rome Auditing Program', '2026 ACDE Land Tour CE',
        'ASM Teachers Camp', 'SUMMER: SPLICE Academy',
    }:
        return None
    if code.startswith('CDE') and not re.search(
        r'hands.on (?:clinical training|participation)|quizzes|assignments|coursework',
        description, re.I,
    ):
        return None
    if not instructional(title, description):
        return None
    if not re.fullmatch(r'[A-Z]+[ -]?[0-9]+(?:-?[A-Z])?', code):
        return titled_code(code, title)
    return code


def term_courses(term):
    # Banner stores the selected term in a session, so each term needs its own.
    with requests.Session() as session:
        request(session, 'GET', SELECT)
        key = uuid4().hex
        result = request(session, 'POST', BASE + 'term/search?mode=courseSearch',
                         data={'term': term, 'uniqueSessionId': key}).json()
        if not result.get('fwdURL'):
            raise ValueError(f'Could not select term {term}')
        codes = set()
        seen = set()
        total = None
        while total is None or len(seen) < total:
            page = request(session, 'GET', BASE + 'courseSearchResults/courseSearchResults', params={
                'txt_term': term, 'pageOffset': len(seen), 'pageMaxSize': PAGE_SIZE,
                'uniqueSessionId': key,
            }).json()
            if total is None:
                total = page['totalCount']
            if page['totalCount'] != total or not page['success'] or (total and not page['data']):
                raise ValueError(f'Incomplete catalog for {term} at offset {len(seen)}')
            for row in page['data'] or []:
                if row['id'] in seen:
                    raise ValueError(f'Repeated course row in {term}')
                seen.add(row['id'])
                if not NON_COURSE.search(row['courseTitle'].strip()):
                    codes.add(f"{row['subject']} {row['courseNumber']}")
        if len(seen) != total:
            raise ValueError(f'Unexpected catalog count for {term}')
        print(f"Checked Banner term {term}: {total} listings", flush=True)
        return codes


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        request(session, 'GET', SELECT)
        terms = []
        while True:
            page = request(session, 'GET', BASE + 'courseSearch/getTerms', params={
                'searchTerm': '', 'offset': len(terms) + 1, 'max': PAGE_SIZE,
            }).json()
            terms.extend(term['code'] for term in page)
            if len(page) < PAGE_SIZE:
                break
    if not terms or len(set(terms)) != len(terms):
        raise ValueError('Missing or repeated catalog terms')
    codes = set()
    with ThreadPoolExecutor(max_workers=7) as pool:
        supplemental = pool.submit(
            fetch_noncredit, 'https://noncredit.temple.edu', select_noncredit, include_areas=True,
        )
        for offerings in pool.map(term_courses, terms):
            codes.update(offerings)
        codes.update(supplemental.result())
    return sorted(codes)
