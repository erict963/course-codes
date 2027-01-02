"""Read Northeastern's university catalog and London programme handbooks."""

import re
import subprocess
import unicodedata
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from _common.scraper_http import request

CATALOG = 'https://catalog.northeastern.edu/course-descriptions/'
HANDBOOKS = 'https://www.nulondon.ac.uk/academic-handbook/programme-specifications-and-handbooks/'
LONDON_SEMESTER_LISTS = (
    'https://www.nulondon.ac.uk/wp-content/uploads/2025/07/Semester-In-Fall-25-course-list.pdf',
    'https://www.nulondon.ac.uk/wp-content/uploads/2025/07/Semester-In-Spring-26-courses.pdf',
)
LOCAL_CODE = re.compile(r'([A-Z][A-Z0-9]*[0-9]{3,}[A-Z]?)\s+(.+)')


def catalog_codes(session):
    index = BeautifulSoup(request(session, 'GET', CATALOG).text, 'html.parser')
    subjects = {
        urljoin(CATALOG, link['href'])
        for link in index.select('#textcontainer a[href^="/course-descriptions/"]')
    }
    if not subjects:
        raise ValueError('Missing Northeastern subject listing')
    codes = set()
    for url in sorted(subjects):
        subject = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
        entries = subject.select('#textcontainer .courseblocktitle, #textcontainer .codecol a.code')
        if not entries:
            raise ValueError(f'Missing course descriptions at {url}')
        for entry in entries:
            code = entry.get_text(' ', strip=True).split('.', 1)[0]
            codes.add(' '.join(code.split()).upper())
    print(f'Northeastern catalog: {len(codes)} codes from {len(subjects)} subjects')
    return codes


def browser_soup(page, url):
    response = page.goto(url, wait_until='domcontentloaded', timeout=30000)
    return response.status, BeautifulSoup(page.content(), 'html.parser')


def local_identifier(code, title):
    title = unicodedata.normalize('NFKD', title).encode('ascii', 'ignore').decode().upper()
    title = re.sub(r'[^A-Z0-9& :.,/()+-]', '', title)
    title = ' '.join(title.split())
    limit = 39 - len(code)
    if len(title) > limit:
        title = title[:limit + 1].rsplit(' ', 1)[0][:limit].rstrip(' -,:.')
    return f'{code} {title}'


def london_equivalences(session):
    """Read the local identifier and Boston equivalent columns of the published tables."""
    equivalents = {}
    for url in LONDON_SEMESTER_LISTS:
        pdf = request(session, 'GET', url).content
        text = subprocess.run(
            ['pdftotext', '-layout', '-', '-'], input=pdf, capture_output=True, check=True,
        ).stdout.decode()
        rows = re.findall(r'\b(L[A-Z]{3,}\d{4,}[A-Z]?)\s+[^\n]+? {2,}([A-Z]{2,5})\s*(\d{4})\b', text)
        if not rows:
            raise ValueError(f'Missing Boston course equivalents in {url}')
        for local, subject, number in rows:
            equivalents.setdefault(local, set()).add(f'{subject} {number}')
    return equivalents


def london_codes():
    entries = {}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        page = browser.new_page()
        page.route(
            '**/*', lambda route: route.continue_()
            if route.request.resource_type == 'document' else route.abort(),
        )
        status, index = browser_soup(page, HANDBOOKS)
        cohorts = {
            urljoin(HANDBOOKS, link['href'].split('#', 1)[0])
            for link in index.select('main a[href*="/cohort-"]')
        }
        if status != 200 or not cohorts:
            raise ValueError('Missing Northeastern London cohort listings')
        programmes = set()
        for url in sorted(cohorts):
            status, cohort = browser_soup(page, url)
            links = {
                urljoin(url, link['href']) for link in cohort.select('main section p a[href]')
                if re.search(r'/cohort-\d\d-\d\d/[^/#]+', link['href'])
            }
            if status != 200 or not links:
                raise ValueError(f'Missing London programme listing at {url}')
            programmes.update(links)
        missing = []
        for url in sorted(programmes):
            status, programme = browser_soup(page, url)
            if status == 404:
                missing.append(url)
                continue
            if status != 200:
                raise ValueError(f'London programme returned HTTP {status} at {url}')
            for link in programme.select('main a[href]'):
                match = LOCAL_CODE.fullmatch(' '.join(link.stripped_strings))
                if match:
                    code, title = match.groups()
                    entries[code] = title
        browser.close()
    if not entries:
        raise ValueError('Missing London course descriptors')
    if missing:
        print('London handbook links returning 404:', *missing, sep='\n')
    print(f'London handbook: {len(entries)} codes across {len(programmes)} programme and course-list links')
    return entries


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        codes = catalog_codes(session)
        equivalents = london_equivalences(session)
    london = london_codes()
    return sorted(codes | {
        local_identifier(code, title) for code, title in london.items()
        if not equivalents.get(code, set()) & codes
    })
