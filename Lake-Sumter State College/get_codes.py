"""Read Lake-Sumter State College's current course catalog."""

import re
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_page

CATALOG_URL = 'https://lssc-public.courseleaf.com/courses/'
SUBJECT_LINK = '#textcontainer a[href^="/courses/"]'
SUBJECT_PATH = re.compile(r'/courses/[^/]+/')
COURSE_CODE = '#textcontainer .courseblock .detail-code'


def fetch_codes() -> list[str]:
    codes = []
    with sync_playwright() as playwright:
        # Direct HTTP gets an empty HTTP 202 response; installed Chrome loads the catalog.
        browser = playwright.chromium.launch(channel='chrome')
        try:
            page = browser.new_page()
            index = fetch_page(page, CATALOG_URL, SUBJECT_LINK)
            subjects = dict.fromkeys(
                link['href'] for link in index.select(SUBJECT_LINK)
                if SUBJECT_PATH.fullmatch(link['href'])
            )
            if not subjects:
                raise ValueError(f'No course subjects found at {CATALOG_URL}.')

            for path in subjects:
                url = urljoin(CATALOG_URL, path)
                subject = fetch_page(page, url, COURSE_CODE)
                codes.extend(
                    ' '.join(entry.get_text(' ', strip=True).split())
                    for entry in subject.select(COURSE_CODE)
                )
        finally:
            browser.close()

    return codes
