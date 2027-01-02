"""Read course descriptions from ATA's published campus catalogs."""

from io import BytesIO
import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from _common.scraper_http import request

DISCLOSURES_URL = 'https://www.ata.edu/disclosures/'
CATALOG_HEADING = re.compile(r'(?:\d+\s+)?COURSE DESCRIPTIONS(?:\s+\d+)?')
CREDIT_HOURS = re.compile(r'\d+(?:\.\d+)?\s+Credit Hours?', re.IGNORECASE)
# Fort Myers can append a quoted O for online courses.
INLINE_CREDITS = re.compile(r'\(\d+(?:\.\d+)?\s*cr\.?\)?(?: ["“]O["”])?$', re.IGNORECASE)
COURSE_CODE = re.compile(r'^([A-Z]{2,6}\s*\d{3}[A-Z]*)\s+', re.IGNORECASE)


def read_descriptions(pdf: bytes, *, supplement: bool) -> set[str]:
    codes = set()
    for page in PdfReader(BytesIO(pdf)).pages:
        text = page.extract_text(extraction_mode='layout')
        lines = [' '.join(line.split()) for line in text.splitlines() if line.strip()]
        if not lines or (not supplement and not CATALOG_HEADING.fullmatch(lines[0])):
            continue
        for heading, credit_line in zip(lines, lines[1:]):
            if not (CREDIT_HOURS.fullmatch(credit_line) or INLINE_CREDITS.search(heading)):
                continue
            match = COURSE_CODE.match(heading)
            if match is None:
                raise ValueError(f'Unexpected ATA course description heading: {heading!r}')
            codes.add(' '.join(match[1].upper().split()))
    return codes


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        session.headers['User-Agent'] = 'course-codes/1.0'
        disclosures = request(session, 'GET', DISCLOSURES_URL)
        page = BeautifulSoup(disclosures.text, 'html.parser')
        campuses = page.select('.et_pb_tab_content')
        codes = set()
        for campus in campuses:
            heading = campus.find('h2')
            if heading is None or not heading.get_text(strip=True).endswith('Campus Disclosures'):
                continue
            name = heading.get_text(' ', strip=True)
            links = {
                link.get_text(' ', strip=True): urljoin(disclosures.url, link['href'])
                for link in campus.select('a[href]')
            }
            catalog_url = links.get('Course Catalog') or links.get('Campus Catalog')
            if not catalog_url:
                raise ValueError(f'No catalog linked under {name}.')
            catalog = request(session, 'GET', catalog_url)
            campus_codes = read_descriptions(catalog.content, supplement=False)
            if not campus_codes:
                raise ValueError(f'No course descriptions found in {catalog_url}.')
            if 'Catalog Supplement' in links:
                supplement = request(session, 'GET', links['Catalog Supplement'])
                campus_codes.update(read_descriptions(supplement.content, supplement=True))
            codes.update(campus_codes)
        if not codes:
            raise ValueError('No ATA campus catalogs found on the disclosures page.')

    return sorted(codes)
