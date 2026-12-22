"""Read Rowan's academic, professional, and continuing education catalogs."""

import json
import re
from urllib.parse import urljoin

import requests
from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_catalog, fetch_page
from _common.ed2go_catalog import fetch_ed2go_codes
from _common.scraper_http import request

CATALOG = 'https://catalog.rowan.edu/'
SECTION_TALLY = 'https://sectiontally.rowan.edu'
PROFESSIONAL_CATALOG = 'https://onlinepd.rowan.edu/'
LABOR_COURSE_CODE = re.compile(r'^(?:(?:Spring|Summer|Fall|Winter) \d{4}: )?(BTA \d{3})\b')
FUNDAMENTALS = 'https://www.ed2go.com/rowan/SearchResults.aspx?Sort=Relevance'
CAREER = 'https://careertraining.rowan.edu/training-programs/?PAGE_SIZE=50'
CATALOG_OPTION = 'select[name="catalog"] option[value]'
# Leave of absence, ensemble placement, and standalone proficiency and clinical exams.
NON_INSTRUCTIONAL = {'MED 01400', 'MUS 01100', 'MUS 04244', 'OST 7160M', 'OST 8009M'}


def academic_codes():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        page = browser.new_page()
        home = fetch_page(page, CATALOG, CATALOG_OPTION)
        option = next(
            (item for item in home.select(CATALOG_OPTION)
             if item.get_text(strip=True).endswith('Rowan University Academic Catalog')),
            None,
        )
        if option is None:
            raise ValueError('Missing the current Rowan University Academic Catalog')
        url = urljoin(CATALOG, f'index.php?catoid={option["value"]}')
        codes = fetch_catalog(page, url, course_link='td.width a[href*="preview_course_nopop.php"]')
        browser.close()
    print(f'Rowan academic catalog: {len(codes)} codes')
    return set(codes)


def scheduled_codes(session):
    base = f'{SECTION_TALLY}/section-tally'
    terms = request(session, 'GET', f'{base}/terms/', params={'type': 'current'}).json()['terms']
    if not terms:
        raise ValueError('Rowan Section Tally did not publish any current terms')
    codes = set()
    for item in terms:
        term = item['code']
        response = request(
            session, 'GET', f'{base}/get-sections/',
            params={'term_code': term, 'draw': 1, 'start': 0, 'length': -1},
            headers={
                'X-Requested-With': 'XMLHttpRequest',
                'Referer': f'{SECTION_TALLY}/sections?term_code={term}',
            },
        ).json()
        rows = response['data']
        if len(rows) != response['recordsTotal'] or len(rows) != response['recordsFiltered']:
            raise ValueError(f'Incomplete Rowan Section Tally response for term {term}')
        for row in rows:
            if row['term_code'] != term:
                raise ValueError(f'Got a section from term {row["term_code"]} while fetching {term}')
            # Rowan uses PLC for placeholders and placement requirements.
            if row['subject'] != 'PLC':
                codes.add(f'{row["subject"]} {row["course_number"]}')
    print(f'Rowan Section Tally: {len(codes)} codes across {len(terms)} current terms')
    return codes


def professional_codes(session):
    codes = set()
    visited = set()
    page_number = 1
    while True:
        response = request(session, 'GET', PROFESSIONAL_CATALOG, params={'page': page_number})
        payload = response.text.partition('ENV = ')[2]
        if not payload:
            raise ValueError('Missing the Rowan Online Professional Development catalog payload')
        data, _ = json.JSONDecoder().raw_decode(payload)
        listing = data['products_initial_data']
        for product in listing['products']:
            visited.add(product['id'])
            # The Bargaining Table Academy publishes course numbers in its listing titles.
            match = LABOR_COURSE_CODE.match(product['title'])
            if product['type'] == 'Course' and match:
                codes.add(match[1])
        if page_number >= listing['totalPages']:
            if len(visited) != listing['totalRows']:
                raise ValueError('Incomplete Rowan Online Professional Development catalog')
            break
        page_number += 1
    print(f'Rowan professional development: {len(codes)} course codes across {len(visited)} listings')
    return codes


def fetch_codes() -> list[str]:
    academic = academic_codes()
    with requests.Session() as session:
        scheduled = scheduled_codes(session)
        professional = professional_codes(session)
    ed2go = fetch_ed2go_codes(FUNDAMENTALS, CAREER)
    ed2go = {
        'GES147 MEDICAL ADMINISTRATIVE ASSISTANT' if code.startswith('GES147 ') else code
        for code in ed2go
    }
    return sorted(((academic | scheduled) - NON_INSTRUCTIONAL) | ed2go | professional)
