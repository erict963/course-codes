"""Read Houston City College’s credit and continuing education catalogs."""

from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_catalog, fetch_page

CATALOG_ORIGIN = 'https://catalog.hccs.edu'
CATALOG_OPTION = 'select[name="catalog"] option[value]'


def fetch_codes() -> list[str]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            page = browser.new_page()
            home = fetch_page(page, f'{CATALOG_ORIGIN}/', CATALOG_OPTION)
            options = home.select(CATALOG_OPTION)
            ids = []
            for name in ('HCC Catalog & Student Handbook', 'CE Catalog'):
                catalog_id = next(
                    (option['value'] for option in options if option.get_text(strip=True).endswith(name)),
                    None,
                )
                if catalog_id is None:
                    raise ValueError(f'Missing Houston catalog {name!r}.')
                ids.append(catalog_id)
            return [
                code
                for catalog_id in ids
                for code in fetch_catalog(page, f'{CATALOG_ORIGIN}/index.php?catoid={catalog_id}')
            ]
        finally:
            browser.close()
