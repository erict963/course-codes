"""University of New Haven's shared undergraduate and graduate course catalog."""
from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_index

CATALOGS = (
    'https://catalog.newhaven.edu/content.php?catoid=36&navoid=2331',
    'https://catalog.newhaven.edu/content.php?catoid=37&navoid=2410',
)
# Continuing registration, language proficiency testing and a non-thesis exam.
EXCLUDED = {'DHYG 1002', 'PSCI 2249', 'CMBI 7694'}


def fetch_codes() -> list[str]:
    codes = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        try:
            page = browser.new_page()
            for url in CATALOGS:
                codes.extend(code for code in fetch_index(page, url) if code not in EXCLUDED)
        finally:
            browser.close()
    return codes
