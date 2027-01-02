"""Read Clemson's current undergraduate and graduate course catalogs."""

import re
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_catalog, fetch_page

CATALOG_URL = 'https://catalog.clemson.edu/'
CATALOG_OPTIONS = 'form[name="select_catalog"] option[value]'
COURSE_LINK = 'td.width a[href*="preview_course_nopop.php"]'
CURRENT_CATALOG = re.compile(r'\d{4}-\d{4} (Undergraduate|Graduate) Catalog')


def fetch_codes() -> list[str]:
    codes = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome')
        try:
            page = browser.new_page()
            index = fetch_page(page, CATALOG_URL, CATALOG_OPTIONS)
            catalogs = {}
            for option in index.select(CATALOG_OPTIONS):
                match = CURRENT_CATALOG.fullmatch(option.get_text(strip=True))
                if match:
                    catalogs[match[1]] = option['value']
            if catalogs.keys() != {'Undergraduate', 'Graduate'}:
                raise ValueError(f'Missing current undergraduate or graduate catalog at {CATALOG_URL}.')

            for catalog_id in catalogs.values():
                url = urljoin(CATALOG_URL, f'index.php?catoid={catalog_id}')
                codes.extend(fetch_catalog(page, url, 'Courses of Instruction', COURSE_LINK))
        finally:
            browser.close()
    return codes
