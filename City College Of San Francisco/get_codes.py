"""Read CCSF's online catalog and its matching printed course descriptions."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import re

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from _common.scraper_http import request

CATALOG_URL = 'https://ccsf.curricunet.com/catalog/'
PDF_YEAR = '2026-2027'
PDF_URL = 'https://www.ccsf.edu/sites/default/files/2026/document/ccsf-catalog-2026-27.pdf'
CREDIT_STATUS = re.compile(r'Credit \([^)]*\)|Noncredit')


def get_json(session, endpoint, **params):
    return request(session, 'GET', CATALOG_URL + endpoint, params=params).json()


def get_page(session, catalog_id, page_id):
    return get_json(session, '_getPage', catalogId=catalog_id, id=page_id)


def get_children(session, catalog_id, page):
    return [
        child
        for block in page['body']
        for group in block.get('navlist', [])
        for child in get_json(session, '_getNavigation', id=catalog_id, parentId=group['id'])['navs']
    ]


def extract_codes(page):
    codes = []
    for block in page['body']:
        soup = BeautifulSoup(block.get('text') or '', 'html.parser')
        for heading in soup.select('.course-title-units-header'):
            subject = heading.select_one('.course-subject').get_text(' ', strip=True)
            number = heading.select_one('.course-number').get_text(' ', strip=True)
            codes.append(' '.join(f'{subject} {number}'.split()))
    return codes


def read_printed_codes(session):
    response = request(session, 'GET', PDF_URL)
    codes = set()
    in_courses = False
    for page in PdfReader(BytesIO(response.content)).pages:
        lines = [' '.join(line.split()) for line in page.extract_text(extraction_mode='layout').splitlines() if line.strip()]
        if not lines:
            continue
        if lines[0] == 'COURSES':
            in_courses = True
        if lines[0] == 'TRANSFER INFORMATION':
            break
        if not in_courses:
            continue
        for index, line in enumerate(lines):
            if not CREDIT_STATUS.fullmatch(line):
                continue
            for preceding_line in reversed(lines[max(0, index - 3):index]):
                code, delimiter, _ = preceding_line.partition(' - ')
                if delimiter:
                    codes.add(code)
                    break
            else:
                raise ValueError(f'Missing course heading in {PDF_URL}: {lines[max(0, index - 3):index]!r}')
    if not codes:
        raise ValueError(f'No course descriptions found in {PDF_URL}.')
    return codes


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        catalog = max(get_json(session, '_getCatalogs'), key=lambda item: item['Title'])
        catalog_id = catalog['Id']
        sections = get_json(session, '_getNavigation', id=catalog_id, navigationtypeId=1)['navs']
        courses = next(section for section in sections if section['text'] == 'Courses')
        tabs = get_children(session, catalog_id, get_page(session, catalog_id, courses['id']))
        subjects_tab = next(tab for tab in tabs if tab['text'] == 'Courses by Subject')
        subjects = get_children(session, catalog_id, get_page(session, catalog_id, subjects_tab['id']))
        if not subjects:
            raise ValueError(f'No course subjects found in {catalog["Title"]}.')
        printed_codes = read_printed_codes(session) if catalog['Title'] == f'Catalog {PDF_YEAR}' else set()

        # The current addendum's policy page has no course listings.
        addendum = next((section for section in sections if section['text'] == 'Addendum'), None)
        codes = set(printed_codes)
        if addendum:
            for tab in get_children(session, catalog_id, get_page(session, catalog_id, addendum['id'])):
                codes.update(extract_codes(get_page(session, catalog_id, tab['id'])))

    def read_subject(subject):
        with requests.Session() as session:
            try:
                page = get_page(session, catalog_id, subject['id'])
            except (requests.ConnectionError, requests.Timeout):
                # Fall back only when the matching catalog PDF lists the subject.
                prefix = subject['text'].rsplit('(', 1)[-1].removesuffix(')')
                if any(code.rsplit(' ', 1)[0] == prefix for code in printed_codes):
                    return []
                raise
            return extract_codes(page)

    with ThreadPoolExecutor(max_workers=6) as workers:
        for subject_codes in workers.map(read_subject, subjects):
            codes.update(subject_codes)
    return sorted(codes)
