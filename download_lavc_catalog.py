"""Download the current Los Angeles Valley College catalog using installed Chrome."""

import argparse
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

CATALOG_INDEX = 'https://www.lavc.edu/academics/catalogs'


def download_catalog(destination: Path) -> None:
    with sync_playwright() as playwright, playwright.chromium.launch(
        channel='chrome', headless=False
    ) as browser:
        page = browser.new_page(accept_downloads=True)
        response = page.goto(CATALOG_INDEX, wait_until='domcontentloaded')
        if response is None or not response.ok:
            status = response.status if response else 'no response'
            raise RuntimeError(f'LA Valley catalog index returned {status}.')

        # The college lists the current edition before its catalog archives.
        link = page.get_by_role('link', name=re.compile(r'^LAVC Catalog \d{4}-\d{4}$')).first
        # Download the same-origin PDF in Chrome instead of opening its viewer.
        link.evaluate("(element) => element.setAttribute('download', '')")
        with page.expect_download() as pending:
            link.click()
        download = pending.value
        with download.path().open('rb') as pdf:
            if pdf.read(5) != b'%PDF-':
                raise ValueError('LA Valley catalog download is not a PDF.')
        download.save_as(destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    download_catalog(parser.parse_args().destination)
