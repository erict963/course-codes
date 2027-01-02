"""Read CSUN's current undergraduate and graduate course directory."""

from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_page

DIRECTORY_URL = 'https://catalog.csun.edu/course-directory/'
SUBJECT_LINK = 'a.dept-item[href]'
COURSE_HEADING = 'a.csun-subhead[href*="/courses/"] h3'


def fetch_codes() -> list[str]:
    codes = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chromium')
        try:
            page = browser.new_page()
            directory = fetch_page(page, DIRECTORY_URL, SUBJECT_LINK)
            for subject in directory.select(SUBJECT_LINK):
                url = urljoin(DIRECTORY_URL, subject['href'])
                catalog = fetch_page(page, url, COURSE_HEADING)
                for heading in catalog.select(COURSE_HEADING):
                    label = ' '.join(heading.get_text(' ', strip=True).split())
                    code, separator, _ = label.partition('. ')
                    if not separator:
                        raise ValueError(f'Missing course-code delimiter in {label!r} at {url}.')
                    codes.append(code)
        finally:
            browser.close()
    return codes
