"""Read the Davis General Catalog, DVM curriculum and CPE course profiles."""

import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from _common.destiny_catalog import fetch_noncredit
from _common.noncredit import instructional, titled_code
from _common.scraper_http import request

INDEX = 'https://catalog.ucdavis.edu/courses-subject-code/'
VETERINARY = 'https://www.vetmed.ucdavis.edu/dvm/top-level-competencies'
EXTENSION = 'https://extensionpv.ucdavis.edu'
REDIRECTS = {
    'dvm': 'Courses in DVM are not displayed',
    'lda': 'now replaced by Landscape & Environmental Design',
}


def subject_codes(path):
    with requests.Session() as session:
        response = request(session, 'GET', urljoin(INDEX, path))
    page = BeautifulSoup(response.content, 'html.parser')
    rows = page.select('.courseblock')
    if not rows:
        notice = REDIRECTS.get(path.split('/')[-2])
        if notice and notice in ' '.join(page.stripped_strings):
            return set()
        raise ValueError(f'No Davis courses at {path}')
    codes = set()
    for row in rows:
        code = row.select_one('h3 .detail-code')
        title = row.select_one('h3 .detail-title')
        if code is None or title is None:
            raise ValueError(f'Incomplete Davis heading at {path}: {row.text[:75]}')
        if re.search(r'\b(?:Placement Test|Proficiency Exam|Qualifying Exam|Transfer Credit)\b',
                     title.get_text(strip=True), re.I):
            continue
        codes.add(' '.join(code.stripped_strings).strip())
    return codes


def academic_codes():
    with requests.Session() as session:
        page = BeautifulSoup(request(session, 'GET', INDEX).content, 'html.parser')
    subjects = {a['href'] for a in page.select('a[href]')
                if re.fullmatch(r'/courses-subject-code/[^/]+/', a['href'])}
    if not {'/courses-subject-code/dvm/', '/courses-subject-code/mgb/'} <= subjects:
        raise ValueError('Incomplete Davis subject index')
    codes = set()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for offerings in pool.map(subject_codes, sorted(subjects)):
            codes.update(offerings)
    print(f'{len(codes)} academic identifiers across {len(subjects)} subjects', flush=True)
    return codes


def veterinary_codes():
    # Direct HTTP returns 403. The school's curriculum lists each clinical rotation.
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            page = browser.new_page()
            page.goto(VETERINARY, wait_until='domcontentloaded')
            page.locator('table td').filter(has_text='DVM445').first.wait_for()
            cells = page.locator('table tr td:first-child').all_text_contents()
        finally:
            browser.close()
    codes = set()
    for cell in cells:
        match = re.match(r'(DVM|VET)\s*(\d{3}[A-Z]*)\b', cell.strip())
        if match:
            codes.add(' '.join(match.groups()))
    if not {'DVM 445', 'DVM 499'} <= codes:
        raise ValueError('Incomplete veterinary rotations')
    return codes


def select_extension(code, title, description):
    if not instructional(title, description):
        return None
    if re.fullmatch(r'[A-Z]+[ -]?\d+[A-Z]?', code):
        return code
    label = titled_code(code, title)
    # Leave complete phrases when a long subtitle runs past the trie limit.
    if label.count('(') > label.count(')'):
        label = label.rsplit('(', 1)[0].rstrip()
    while label.rsplit(' ', 1)[-1] in {
        'A', 'AN', 'AND', '&', 'AT', 'BY', 'FOR', 'FROM', 'IN', 'OF', 'ON', 'OR', 'THE', 'TO', 'WITH',
    }:
        label = label.rsplit(' ', 1)[0].rstrip(' :.,/-')
    return label


def fetch_codes() -> list[str]:
    codes = veterinary_codes()
    with ThreadPoolExecutor(max_workers=1) as pool:
        academic = pool.submit(academic_codes)
        codes.update(fetch_noncredit(EXTENSION, select_extension, include_areas=True))
        codes.update(academic.result())
    return sorted(codes)
