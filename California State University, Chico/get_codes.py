"""Read Chico State's current University Catalog using installed Google Chrome."""

import re
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_page

COURSES_URL = 'https://catalog.csuchico.edu/courses/'
SUBJECT_PATH = re.compile(r'/courses/[^/]+/')
COURSE_CODE = '.detail-code'


def fetch_codes() -> list[str]:
    codes = []
    with sync_playwright() as playwright:
        # The public catalog serves a browser challenge to direct HTTP clients.
        browser = playwright.chromium.launch(channel='chrome')
        try:
            page = browser.new_page()
            index = fetch_page(page, COURSES_URL, 'a[href^="/courses/"][href$="/"]')
            subjects = dict.fromkeys(
                link['href'] for link in index.select('a[href^="/courses/"]')
                if SUBJECT_PATH.fullmatch(link['href'])
            )
            if not subjects:
                raise ValueError(f'No course subjects found at {COURSES_URL}')

            for path in subjects:
                url = urljoin(COURSES_URL, path)
                subject = fetch_page(page, url, COURSE_CODE)
                codes.extend(
                    ' '.join(entry.get_text(' ', strip=True).split())
                    for entry in subject.select(COURSE_CODE)
                )
        finally:
            browser.close()

    return codes
