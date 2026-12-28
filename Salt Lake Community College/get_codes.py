"""Combine SLCC's academic, Workforce Training and ed2go catalogs."""

import re
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_catalog
from _common.ed2go_catalog import fetch_ed2go_codes
from _common.scraper_http import request

WORKFORCE = 'https://www.enrole.com/slcc/jsp/index.jsp'
FUNDAMENTALS = 'https://www.ed2go.com/slcc/SearchResults.aspx?Sort=Relevance'
CAREER = 'https://careertraining.slcc.edu/training-programs/?PAGE_SIZE=50'
COURSE_LINK = 'td.width a[href*="preview_course_nopop.php"]'


def workforce_codes():
    codes = set()
    pending = {WORKFORCE}
    visited = set()
    with requests.Session() as session:
        while pending:
            url = pending.pop()
            visited.add(url)
            page = BeautifulSoup(request(session, 'GET', url).content, 'html.parser')
            links = page.select('a[href*="categoryId="], a[href*="courseId="]')
            if not links:
                raise ValueError(f'No Workforce Training navigation at {url}')
            for link in links:
                target = urljoin(WORKFORCE, link['href'])
                if target.startswith(WORKFORCE + '?categoryId=') and target not in visited:
                    pending.add(target)
                query = parse_qs(urlsplit(target).query)
                if 'courseId' in query:
                    codes.add(query['courseId'][0])
    if not codes:
        raise ValueError('Missing SLCC Workforce Training courses')
    # These are applications for funding.
    return codes - {'STFS999', 'SWFS999', 'UWFS999'}


def fetch_codes() -> list[str]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            academic = fetch_catalog(browser.new_page(), 'https://catalog.slcc.edu/',
                                     course_link=COURSE_LINK)
        finally:
            browser.close()
    workforce = workforce_codes()
    print(f'Academic: {len(academic)}, Workforce: {len(workforce)}')
    online = fetch_ed2go_codes(FUNDAMENTALS, CAREER)
    # Some ed2go listings publish local Workforce numbers missing from Enrole.
    for listing in online:
        match = re.match(r'^\S+ (WT[A-Z]{2}) ?([0-9]+)[: ]', listing)
        if match:
            workforce.add(match[1] + match[2])
    return sorted(set(academic) | workforce | online)
