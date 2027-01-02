"""Combine UCI's general catalog, Law semesters, medical electives and DCE."""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.noncredit import instructional, titled_code
from _common.scraper_http import request

INDEX = 'https://catalogue.uci.edu/allcourses/'
WEB_SOC = 'https://www.reg.uci.edu/perl/WebSoc'
ELECTIVES = 'https://ucisom.instructure.com/courses/115'
DCE = 'https://ce.uci.edu/api/ProgramAPI/'
# Five legacy subject pages have headings but no course blocks.
EMPTY = {'mgmt_hc', 'linguis', 'pub_pol', 'pp_d', 'cbems'}
COURSEWORK = re.compile(
    r'written proposal|textbooks and supplemental materials|recordings of your classes', re.I,
)


def subject_codes(path):
    with requests.Session() as session:
        page = BeautifulSoup(request(session, 'GET', urljoin(INDEX, path)).content, 'html.parser')
    rows = page.select('.courseblock')
    if not rows and (path.split('/')[-2] not in EMPTY or not page.select_one('main h1')):
        raise ValueError(f'Missing course listings at {path}')
    codes = set()
    for row in rows:
        code = row.select_one('.detail-code')
        title = row.select_one('.detail-title')
        if not code or not title:
            raise ValueError(f'Incomplete UCI course heading at {path}')
        if re.search(r'\b(?:Placement Test|Proficiency Exam|Qualifying Exam|Transfer Credit)\b',
                     title.get_text(strip=True), re.I):
            continue
        codes.add(' '.join(code.get_text().split()).removesuffix('.'))
    return codes


def general_catalog(session):
    page = BeautifulSoup(request(session, 'GET', INDEX).content, 'html.parser')
    paths = {a['href'] for a in page.select('a[href]') if re.fullmatch('/allcourses/[^/]+/', a['href'])}
    if not paths:
        raise ValueError('Empty UCI course index')
    codes = set()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for offerings in pool.map(subject_codes, sorted(paths)):
            codes.update(offerings)
    print(f'{len(paths)} subjects, {len(codes)} general catalog codes', flush=True)
    return codes


def law_codes(session):
    page = BeautifulSoup(request(session, 'GET', WEB_SOC).content, 'html.parser')
    terms = [o['value'] for o in page.select('select[name="YearTerm"] option') if '(Law)' in o.text]
    if not terms or len(terms) != len(set(terms)):
        raise ValueError('Missing or repeated UCI Law semesters')
    codes = set()
    for term in terms:
        response = request(session, 'POST', WEB_SOC, data={
            'YearTerm': term, 'Dept': 'LAW', 'Submit': 'Display Web Results',
        })
        titles = BeautifulSoup(response.content, 'html.parser').select('.CourseTitle')
        if not titles:
            raise ValueError(f'No WebSOC law courses for {term}')
        for title in titles:
            subject, number, name = title.get_text(' ', strip=True).split(maxsplit=2)
            if subject.upper() != 'LAW':
                raise ValueError(f'Unexpected department in law semester {term}: {subject}')
            if 'PLACEHOLDER' not in name.upper() and name.upper() != 'GENERAL LAW HOLDER':
                codes.add(f'LAW {number}')
    print(f'{len(terms)} Law semesters, {len(codes)} codes', flush=True)
    return codes


def medical_codes(session):
    # Public Canvas pages embed the HTML in the WIKI_PAGE JSON object.
    page = BeautifulSoup(request(session, 'GET', ELECTIVES).content, 'html.parser')
    marker = '"WIKI_PAGE":'
    script = next((s.text for s in page.select('script') if marker in s.text), None)
    if not script:
        raise ValueError('Missing UCI elective catalog data')
    record, _ = json.JSONDecoder().raw_decode(script.split(marker, 1)[1].lstrip())
    body = BeautifulSoup(record['body'], 'html.parser')
    codes = set()
    for item in body.select('details li a'):
        text = item.get_text(' ', strip=True)
        if 'ON HOLD' in item.find_parent('li').get_text().upper() or text == 'Visiting Student Elective':
            continue
        match = re.fullmatch(r'(\d{3}[A-Z0-9]*):\s*(.+)', text)
        if not match:
            raise ValueError(f'Unrecognized medical elective: {text}')
        codes.add(titled_code(*match.groups()))
    if not codes:
        raise ValueError('No UCI medical electives')
    print(f'{len(codes)} medical electives', flush=True)
    return codes


def extension_codes(session):
    seasons = request(session, 'GET', DCE + 'GetSeasonList').json()['seasons']
    if not seasons:
        raise ValueError('No UCI continuing education terms')
    codes = set()
    for season in seasons:
        payload = {
            'AcademicYear': season['academicYear'], 'AcademicTerm': season['academicTerm'],
            'DeliveryMode': '', 'CategoryID': '', 'CourseLength': 50, 'CreditType': 0,
            'PageSize': -1, 'PageNumber': 1, 'Keyword': '',
        }
        result = request(session, 'POST', DCE + 'GetCourseSearch', json=payload).json()
        if not result['isSuccess'] or result['hasMore'] or not result['courses']:
            raise ValueError(f'Incomplete DCE search for {season}')
        for row in result['courses']:
            # Credit-bearing classes are graded. For noncredit offerings verify
            # instructional work and exclude one-off leadership masterclasses.
            if row['credits'] or (
                row['scheduleMeetings'] != 1
                and instructional(row['name'], row['description'] or '', extra_evidence=COURSEWORK)
            ):
                codes.add(row['eventId'].replace('_', ' '))
    print(f'{len(seasons)} DCE terms, {len(codes)} codes', flush=True)
    return codes


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        codes = medical_codes(session)
        codes.update(extension_codes(session))
        codes.update(law_codes(session))
        codes.update(general_catalog(session))
    return sorted(codes)
