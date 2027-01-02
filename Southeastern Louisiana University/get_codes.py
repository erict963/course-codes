"""Read the public Southeastern Louisiana University catalog in installed Google Chrome."""

from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_catalog


def fetch_codes() -> list[str]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            return fetch_catalog(browser.new_page(), 'https://catalog.southeastern.edu/', 'Course Descriptions', 'td.width a[href*="preview_course_nopop.php"]')
        finally:
            browser.close()
