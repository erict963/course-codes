"""Read the San José State academic catalog and both SJSU ed2go catalogs."""

from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_catalog
from _common.ed2go_catalog import fetch_ed2go_codes

COURSE_LINK = 'td.width a[href*="preview_course_nopop.php"]'
FUNDAMENTALS = 'https://www.ed2go.com/sjsu/SearchResults.aspx?Sort=Relevance'
CAREER = 'https://careertraining.ed2go.com/sjsu/training-programs/?PAGE_SIZE=50'


def fetch_codes() -> list[str]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            academic = fetch_catalog(
                browser.new_page(), 'https://catalog.sjsu.edu/', course_link=COURSE_LINK
            )
        finally:
            browser.close()
    print(f'Academic: {len(academic)}')
    online = fetch_ed2go_codes(FUNDAMENTALS, CAREER)
    return sorted(set(academic) | online)
