"""Read Middlesex Community College's academic and noncredit courses."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_catalog
from _common.scraper_http import request

CATALOG_URL = 'https://catalog.middlesex.mass.edu/'
COURSE_LINK = 'a[href*="preview_course_nopop.php"][onclick^="showCourse("]'
COMMUNITY_URL = 'https://www.middlesex.edu/community/'
COMMUNITY_PAGES = (
    'business.html',
    'education.html',
    'health.html',
    'stem.html',
    'personalenrichment.html',
    'youthprograms.html',
    'noncredittocredit.html',
)
NONCREDIT_CODE = re.compile(r'\b(BIN|CAR|EDG|HLT|PER|TEC|YTH)\s*(\d{3}[A-Z]?)\b')


def fetch_codes() -> list[str]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome')
        try:
            codes = fetch_catalog(browser.new_page(), CATALOG_URL, course_link=COURSE_LINK)
        finally:
            browser.close()

    with requests.Session() as session:
        for path in COMMUNITY_PAGES:
            url = urljoin(COMMUNITY_URL, path)
            page = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            content = page.select_one('main')
            if content is None:
                raise ValueError(f'No community education content found at {url}.')
            codes.extend(
                f'{prefix} {number}'
                for prefix, number in NONCREDIT_CODE.findall(content.get_text(' ', strip=True))
            )

    return codes
