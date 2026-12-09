"""Read Highline’s catalog and published course update summary."""

import re
from io import BytesIO

import requests
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

from _common.acalog_catalog import fetch_catalog
from _common.scraper_http import request

CATALOG_URL = 'https://catalog.highline.edu/index.php?catoid=32'
UPDATES_URL = (
    'https://academicaffairs.highline.edu/wp-content/uploads/sites/74/2026/07/'
    '2026-27-Catalog-Updates.pdf'
)
NEW_COURSE = re.compile(r'^\s*●\s+([A-Z]+&? \d+[A-Z]?)\s+– .+: New Course\s*$', re.M)


def fetch_codes() -> list[str]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            codes = fetch_catalog(browser.new_page(), CATALOG_URL)
        finally:
            browser.close()

    with requests.Session() as session:
        response = request(session, 'GET', UPDATES_URL)
    updates = '\n'.join(page.extract_text() for page in PdfReader(BytesIO(response.content)).pages)
    if 'Course Updates' not in updates:
        raise ValueError(f'Missing course updates in {UPDATES_URL}.')
    return codes + NEW_COURSE.findall(updates)
