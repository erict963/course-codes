"""Read ATSU course descriptions from the public catalog."""

from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup
from playwright.sync_api import Page, sync_playwright

CATALOG_URL = 'https://catalog.atsu.edu/'
COURSE_LINK = 'a[href*="preview_course_nopop.php"]'
INDEX_LINK = 'a.navbar:text-is("Course Descriptions")'


def fetch_page(browser_page: Page, url: str, ready: str) -> BeautifulSoup:
    browser_page.goto(url, wait_until='domcontentloaded')
    browser_page.locator(ready).first.wait_for(state='attached')
    return BeautifulSoup(browser_page.content(), 'html.parser')


def fetch_codes() -> list[str]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chromium')
        try:
            return fetch_catalog(browser.new_page())
        finally:
            browser.close()


def fetch_catalog(browser_page: Page) -> list[str]:
    home = fetch_page(browser_page, CATALOG_URL, INDEX_LINK)
    index = home.find('a', class_='navbar', string='Course Descriptions')
    if index is None:
        raise ValueError('ATSU catalog homepage has no course-description link.')
    index_url = urljoin(CATALOG_URL, index['href'])

    pages = {1: index_url}
    visited = set()
    codes = set()
    while pages.keys() - visited:
        number = min(pages.keys() - visited)
        url = pages[number]
        page = fetch_page(browser_page, url, COURSE_LINK)
        links = page.select(COURSE_LINK)
        if not links:
            raise ValueError(f'No ATSU courses found on catalog page {number}.')
        page_codes = set()
        for link in links:
            label = ' '.join(link.get_text(' ', strip=True).split())
            code, separator, _ = label.partition(' - ')
            if not separator:
                raise ValueError(f'Missing course-code delimiter in {label!r}.')
            page_codes.add(code)
        if not page_codes - codes:
            raise ValueError(f'ATSU catalog page {number} repeats previously seen codes.')
        codes.update(page_codes)

        for link in page.select('a[aria-label^="Page "][href]'):
            target = urljoin(url, link['href'])
            query = parse_qs(urlsplit(target).query)
            if 'filter[cpage]' in query:
                pages.setdefault(int(query['filter[cpage]'][0]), target)
        visited.add(number)

    return sorted(codes)
