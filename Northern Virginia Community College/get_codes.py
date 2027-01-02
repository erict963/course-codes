"""Read NOVA's academic and Workforce Development course catalogs."""

from urllib.parse import urljoin

from bs4 import BeautifulSoup
from playwright.sync_api import Error, sync_playwright

from _common.augusoft_catalog import fetch_augusoft_codes

CREDIT_CATALOG = 'https://catalog.nvcc.edu/courses/'
WORKFORCE = 'https://nvcc.augusoft.net'
PLACEMENT_TEST = {'7100003'}


def credit_page(page, url, selector):
    for attempt in range(3):
        try:
            response = page.goto(url, wait_until='domcontentloaded', timeout=15000)
            if response.status == 200:
                page.locator(selector).first.wait_for(timeout=5000)
                return BeautifulSoup(page.content(), 'html.parser')
        except Error as error:
            if attempt == 2:
                raise RuntimeError(f'Could not load NOVA catalog at {url}') from error
    raise ValueError(f'Missing NOVA catalog at {url}')


def credit_codes():
    link_selector = '#textcontainer a[href^="/courses/"]'
    course_selector = '#textcontainer .courseblock[data-coursecode]'
    codes = set()
    with sync_playwright() as playwright:
        # Direct HTTP returns an empty 202 for the academic catalog.
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        page = browser.new_page()
        index = credit_page(page, CREDIT_CATALOG, link_selector)
        subjects = {link['href'] for link in index.select(link_selector)}
        for path in sorted(subjects):
            url = urljoin(CREDIT_CATALOG, path)
            subject = credit_page(page, url, course_selector)
            codes.update(' '.join(entry['data-coursecode'].split()) for entry in subject.select(course_selector))
        browser.close()
    print(f'NOVA academic catalog: {len(codes)} codes across {len(subjects)} subjects')
    return codes


def fetch_codes() -> list[str]:
    return sorted(credit_codes() | fetch_augusoft_codes(WORKFORCE, excluded=PLACEMENT_TEST))
