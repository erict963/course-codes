"""Read LA Valley College’s published catalog and approved course outlines."""

from concurrent.futures import ThreadPoolExecutor
import re
from pathlib import Path
from tempfile import TemporaryDirectory

import requests
from pypdf import PdfReader

from playwright.sync_api import sync_playwright

from _common.scraper_http import request

CATALOG_INDEX = 'https://www.lavc.edu/academics/catalogs'


def download_catalog(destination: Path) -> None:
    with sync_playwright() as playwright, playwright.chromium.launch(
        channel='chrome', headless=False
    ) as browser:
        page = browser.new_page(accept_downloads=True)
        response = page.goto(CATALOG_INDEX, wait_until='domcontentloaded')
        if response is None or not response.ok:
            status = response.status if response else 'no response'
            raise RuntimeError(f'LA Valley catalog index returned {status}.')

        # The college lists the current edition before its catalog archives.
        link = page.get_by_role('link', name=re.compile(r'^LAVC Catalog \d{4}-\d{4}$')).first
        # Download the same-origin PDF in Chrome instead of opening its viewer.
        link.evaluate("(element) => element.setAttribute('download', '')")
        with page.expect_download() as pending:
            link.click()
        download = pending.value
        with download.path().open('rb') as pdf:
            if pdf.read(5) != b'%PDF-':
                raise ValueError('LA Valley catalog download is not a PDF.')
        download.save_as(destination)


COURSES_URL = 'https://portalapi-laccd.elumenapp.com/public/courses'
TENANT = 'lavc.elumenapp.com'


def fetch_page(page_number: int) -> dict:
    params = {
        'status': 'approved',
        'tenant': TENANT,
        'query': '',
        'pageSize': 25,
        'page': page_number,
    }
    with requests.Session() as session:
        return request(session, 'GET', COURSES_URL, params=params).json()


def fetch_outline_codes() -> list[str]:
    first_page = fetch_page(1)
    pagination = first_page['pagination']
    total_pages = pagination['totalPages']
    total_records = pagination['total']
    if total_records < 1 or total_pages < 1:
        raise ValueError('LA Valley College returned an empty course library.')

    with ThreadPoolExecutor(max_workers=4) as executor:
        pages = [first_page, *executor.map(fetch_page, range(2, total_pages + 1))]

    codes = []
    record_ids = set()
    for page_number, page in enumerate(pages, 1):
        metadata = page['pagination']
        if (metadata['currentPage'], metadata['totalPages'], metadata['total']) != (
            page_number, total_pages, total_records
        ):
            raise ValueError(f'LA Valley College course library changed on page {page_number}.')
        for course in page['_embedded']['courses']:
            if course['tenant'] != TENANT or course['status'] != 'APPROVED':
                raise ValueError(f'Unexpected LA Valley College course record {course["id"]}.')
            subject, number = course['subject'].split(), course['number'].split()
            if not subject or not number:
                raise ValueError(f'Missing identifier in LA Valley College course {course["id"]}.')
            record_ids.add(course['id'])
            codes.append(' '.join([*subject, *number]).upper())
    if len(record_ids) != total_records or len(codes) != total_records:
        raise ValueError('LA Valley College returned incomplete or repeated course records.')
    return codes


COURSE_HEADING = re.compile(
    r'^([A-Z+.]+(?: [A-Z+.]+)*) ([A-Z]?\d{3,4}[A-Z]*(?:-\d+[A-Z]*)*)\s+(?=[A-Z])'
)


def fetch_catalog_codes(catalog: Path) -> list[str]:
    codes = []

    def read_heading(text, _cm, _tm, font, _size):
        if not font or 'Arial-BoldMT' not in str(font.get('/BaseFont', '')):
            return
        match = COURSE_HEADING.match(' '.join(text.split()))
        if match:
            subject, number = match.groups()
            parts = number.split('-')
            # Cooperative education and work experience can share one description.
            if len(parts) > 1 and all(len(part) == 3 and part.isdigit() for part in parts):
                codes.extend(f'{subject} {part}' for part in parts)
            else:
                codes.append(f'{subject} {number}')

    for page in PdfReader(catalog).pages:
        heading = page.extract_text().splitlines()[:3]
        if 'COURSE DESCRIPTIONS' in heading:
            page.extract_text(visitor_text=read_heading)
    if not codes:
        raise ValueError('No LA Valley College course descriptions found in the catalog PDF.')
    return codes


def fetch_codes() -> list[str]:
    with TemporaryDirectory() as directory:
        catalog = Path(directory) / 'catalog.pdf'
        download_catalog(catalog)
        catalog_codes = fetch_catalog_codes(catalog)

    # The published numbering crosswalk and honors curriculum list these
    # variants separately from the approved course library.
    supplemental_codes = ['ENGL C1000E', 'ENGL C1000H']
    return catalog_codes + fetch_outline_codes() + supplemental_codes
