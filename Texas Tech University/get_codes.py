"""Read Texas Tech's undergraduate/graduate and School of Law catalogs."""

from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_index

INDEXES = (
    'https://catalog.ttu.edu/content.php?catoid=26&navoid=2326',
    'https://catalog.ttu.edu/content.php?catoid=27&navoid=2398',
)


def fetch_codes() -> list[str]:
    codes = set()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            page = browser.new_page()
            for url in INDEXES:
                catalog = fetch_index(page, url)
                print(f'{url}: {len(catalog)} codes', flush=True)
                codes.update(catalog)
        finally:
            browser.close()
    return sorted(codes)
