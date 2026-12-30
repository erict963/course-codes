"""University of Houston academic catalogs, current law schedules and UH Online."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_index
from _common.ed2go_catalog import fetch_ed2go_codes
from _common.scraper_http import request

CATALOGS = (
    'https://publications.uh.edu/content.php?catoid=63&navoid=24653',
    'https://publications.uh.edu/content.php?catoid=64&navoid=25265',
)
LAW = 'https://www.law.uh.edu/schedule/'
SKILLS = 'https://www.ed2go.com/uh/SearchResults.aspx?Sort=Relevance'
CAREER = 'https://careertraining.uh.edu/training-programs/?PAGE_SIZE=50'


def law_courses(session):
    page = BeautifulSoup(request(session, 'GET', LAW).content, 'html.parser')
    terms = {link['href'] for link in page.select('h2 a[href]')
             if re.fullmatch(r'(Spring|Summer|Fall|Winter)\d{4}\.asp', link['href'], re.I)}
    if not terms:
        raise ValueError('Missing UH Law Center term schedules')
    for term in sorted(terms):
        url = urljoin(LAW, term)
        schedule = BeautifulSoup(request(session, 'GET', url).content, 'html.parser')
        links = schedule.select('a[href*="class_information.asp?cid="]')
        if not links:
            raise ValueError(f'Missing course links at {url}')
        for link in links:
            title = ' '.join(link.text.split())
            if title.startswith('Graduate Certificate in Real Estate -'):
                continue  # Program link without a course number.
            number = title.split()[0]
            if not re.fullmatch(r'\d{4}', number):
                raise ValueError(f'Unexpected law schedule entry at {url}: {title}')
            yield 'LAW ' + number


def fetch_codes() -> list[str]:
    codes = set()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            page = browser.new_page()
            for url in CATALOGS:
                rows = fetch_index(page, url)
                print(f'{url}: {len(rows)} codes', flush=True)
                codes.update(rows)
        finally:
            browser.close()
    # Standalone comprehensive exams and dissertation defense.
    codes.difference_update({'COMM 6198', 'COMM 6395', 'PHCA 8199'})
    with requests.Session() as session:
        supplemental = set(law_courses(session)) - codes
        print(f'Law schedules: {len(supplemental)} additional courses', flush=True)
        codes.update(supplemental)
    codes.update(fetch_ed2go_codes(SKILLS, CAREER))
    return sorted(codes)
