"""Read SoLAcc's academic and continuing education course catalogs."""

import re
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_page
from _common.ed2go_catalog import fetch_ed2go_codes

CATALOG = 'https://catalog.solacc.edu/'
COURSE_LINK = 'td.width a[href*="preview_course_nopop.php"]'
FUNDAMENTALS = 'https://www.ed2go.com/solacc/SearchResults.aspx?Sort=Relevance'
CAREER = 'https://careertraining.ed2go.com/solacc/training-programs/?PAGE_SIZE=50'


def academic_codes(page):
    home = fetch_page(page, CATALOG, 'a.navbar:has-text("Course Descriptions")')
    index = next(a for a in home.select('a.navbar[href]') if a.get_text(strip=True) == 'Course Descriptions')
    url = urljoin(CATALOG, index['href'])
    codes = set()
    number = 1
    while True:
        listing = fetch_page(page, url, COURSE_LINK)
        before = len(codes)
        for link in listing.select(COURSE_LINK):
            label = ' '.join(link.get_text(' ', strip=True).split())
            # The catalog also links degree-plan slots such as GEN.ED. XXX1.
            if re.match(r'^(?:ELECTIVE\.(?:GEN|BUS)|Elective_R_Bus_|GEN\.ED\.) [X0-9A-Z]*X', label):
                continue
            match = re.match(r'^([A-Z]+ [0-9]+[A-Z]?) ', label)
            if not match:
                raise ValueError(f'Unexpected course label at {url}: {label!r}')
            codes.add(match[1])
        if len(codes) == before:
            raise ValueError(f'Empty or repeated course page at {url}')
        number += 1
        following = listing.select_one(f'a[aria-label="Page {number}"][href]')
        if not following:
            return codes
        url = urljoin(url, following['href'])


def fetch_codes() -> list[str]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            academic = academic_codes(browser.new_page())
        finally:
            browser.close()
    print(f'Academic: {len(academic)}')
    return sorted(academic | fetch_ed2go_codes(FUNDAMENTALS, CAREER))
