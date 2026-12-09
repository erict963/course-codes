"""Read the Cypress College CourseLeaf catalog using installed Google Chrome."""

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from playwright.sync_api import Page, sync_playwright

CATALOG_URL = 'https://catalog.nocccd.edu/cypress-college/'
SUBJECT_PATH = re.compile(r'^/cypress-college/course-descriptions/[^/]+/$')
COURSE_CODE = re.compile(r'[A-Z0-9&/]+ [A-Z]*\d+[A-Z0-9.]*(?: [A-Z]+)?')


def load_catalog_page(page: Page, url: str) -> BeautifulSoup:
    response = page.goto(url, wait_until='domcontentloaded')
    if response is None or response.status != 200:
        raise ValueError(f'Cypress College catalog did not return a page at {url}.')
    catalog = BeautifulSoup(page.content(), 'html.parser')
    if catalog.select_one('#textcontainer') is None:
        raise ValueError(f'Cypress College catalog contents missing at {url}.')
    return catalog


def read_course_headings(catalog: BeautifulSoup, url: str) -> list[str]:
    codes = []
    for heading in catalog.select('p.courseblocktitle strong'):
        code, separator, _ = heading.get_text().partition('\N{NO-BREAK SPACE}')
        code = ' '.join(code.split())
        if not separator or COURSE_CODE.fullmatch(code) is None:
            raise ValueError(f'Unexpected Cypress College course heading at {url}: {heading.get_text()!r}')
        codes.append(code)
    return codes


def fetch_codes() -> list[str]:
    codes = []
    with sync_playwright() as playwright:
        # The public catalog returns an empty response without a visible Chrome session.
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            page = browser.new_page()
            index = load_catalog_page(page, CATALOG_URL + 'course-descriptions/')
            subjects = {
                urljoin(CATALOG_URL, link['href'])
                for link in index.find_all('a', href=SUBJECT_PATH)
            }
            if not subjects:
                raise ValueError('No Cypress College catalog subjects found.')

            for url in sorted(subjects):
                subject = load_catalog_page(page, url)
                subject_codes = read_course_headings(subject, url)
                if not subject_codes:
                    raise ValueError(f'No Cypress College course headings found at {url}.')
                codes.extend(subject_codes)

            updates_url = CATALOG_URL + 'updates-to-the-catalog/'
            updates = load_catalog_page(page, updates_url)
            updates_text = updates.select_one('#textcontainer')
            if updates_text.select('a[href], table'):
                raise ValueError(f'Check Cypress College catalog updates for new course listings at {updates_url}.')
            codes.extend(read_course_headings(updates, updates_url))
        finally:
            browser.close()

    return codes
