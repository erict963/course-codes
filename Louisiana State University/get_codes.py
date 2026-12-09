"""Read LSU's general, law, and health sciences course catalogs."""

import re
from io import BytesIO
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

from _common.acalog_catalog import COURSE_LINK, fetch_page
from _common.scraper_http import request

CATALOGS = (
    'https://catalog.lsu.edu/content.php?catoid=35&navoid=3486',
    'https://catalog.lsu.edu/content.php?catoid=36&navoid=3607',
    'https://lsuhsc.catalog.acalog.com/content.php?catoid=18&navoid=3861',
    'https://catalog.lsuhs.edu/content.php?catoid=37&navoid=1773',
)
GENERAL_CODE = re.compile(r'^([A-Z&]+(?: [A-Z&]+)? \d{4}[A-Z]?)(?: |$)', re.IGNORECASE)
CLINICAL_PREFIXES = ('ELECT ', 'SELECT ')
MAX_CODE_LENGTH = 40
TITLE_PHRASES = re.compile(
    r'^SUB[ -]INTERNSHIP *(?:[-:] *)?(?:IN )?|'
    r'^(?:INTRODUCTION TO|CLERKSHIP IN|CLINICAL CORRELATIONS IN|CLINICAL ELECTIVE IN|RESEARCH IN) '
)
DVM_BULLETIN = 'https://www.lsu.edu/vetmed/dvm_program/bulletin_class_of_2029_and_beyond.pdf'
DVM_RUBRIC = re.compile(
    r'(?:Comparative Biomedical Sciences|Pathobiological Sciences|Veterinary Clinical Sciences|'
    r'Veterinary Medicine)\s*•\s*(CBS|PBS|VCS|VMED)\b'
)
DVM_COURSE = re.compile(r'^ *(?:(?:VMED|CBS|PBS|VCS) )?([57]\d{3}(?:[,/] *\d{4})*) +[A-Z]', re.MULTILINE)


def dvm_codes():
    with requests.Session() as session:
        response = request(session, 'GET', DVM_BULLETIN)
    bulletin = PdfReader(BytesIO(response.content))
    text = '\n'.join(page.extract_text() for page in bulletin.pages)
    _, start, descriptions = text.partition('COURSES OF INSTRUCTION')
    descriptions, end, _ = descriptions.partition('\nFACULTY\n')
    sections = DVM_RUBRIC.split(descriptions)[1:]
    if not start or not end or set(sections[::2]) != {'CBS', 'PBS', 'VCS', 'VMED'}:
        raise ValueError('Could not identify LSU veterinary bulletin course sections.')
    for rubric, section in zip(sections[::2], sections[1::2]):
        for numbers in DVM_COURSE.findall(section):
            yield from (f'{rubric} {number}' for number in re.findall(r'\d{4}', numbers))


def course_labels(page, index_url):
    pages = {1: index_url}
    visited = set()
    records = set()
    while pages.keys() - visited:
        number = min(pages.keys() - visited)
        url = pages[number]
        catalog = fetch_page(page, url, COURSE_LINK)
        links = catalog.select(COURSE_LINK)
        record_ids = {link['href'] for link in links}
        if not record_ids - records:
            raise ValueError(f'No new course records on page {number} of {index_url}.')
        for link in links:
            if link['href'] not in records:
                yield ' '.join(link.get_text(' ', strip=True).split())
        records.update(record_ids)
        for link in catalog.select('a[aria-label^="Page "][href]'):
            target = urljoin(url, link['href'])
            page_number = parse_qs(urlsplit(target).query).get('filter[cpage]')
            if page_number:
                pages.setdefault(int(page_number[0]), target)
        visited.add(number)


def clinical_code(code, title):
    title = title.replace('–', '-').replace('—', '-')
    title = ' '.join(re.sub(r'[^A-Z0-9& :.,/()-]+', ' ', title).split())
    available = MAX_CODE_LENGTH - len(code) - 1
    if len(title) > available:
        substitute = 'SUB-I ' if title.startswith(('SUB INTERNSHIP', 'SUB-INTERNSHIP')) else ''
        title = TITLE_PHRASES.sub(substitute, title)
    if len(title) > available:
        shortened, _, _ = title[:available + 1].rpartition(' ')
        title = (shortened or title[:available]).rstrip(' ,.-')
        title = re.sub(r' (?:AND|IN|OF|TO)$', '', title)
    if not title:
        raise ValueError(f'Missing short description for LSU clinical elective {code}.')
    return f'{code} {title}'


def fetch_codes() -> list[str]:
    codes = []
    with sync_playwright() as playwright:
        # Catalog listings can return HTTP 202 with an empty body outside headed Chrome.
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            page = browser.new_page()
            for index_url in CATALOGS:
                for label in course_labels(page, index_url):
                    if index_url == CATALOGS[0]:
                        match = GENERAL_CODE.match(label)
                        if not match:
                            raise ValueError(f'Missing LSU course code in {label!r}.')
                        codes.append(match.group(1).upper())
                        continue

                    code, separator, title = label.upper().partition(' - ')
                    if not separator:
                        raise ValueError(f'Missing LSU course delimiter in {label!r}.')
                    if code.startswith('DIPLOMA ') and title == 'REGISTERED FOR GRADUATION ONLY':
                        continue
                    if code.startswith(CLINICAL_PREFIXES):
                        code = clinical_code(code, title)
                    codes.append(code)
        finally:
            browser.close()
    codes.extend(dvm_codes())
    return codes
