"""Read course identifiers from a public Acalog course-description index."""

from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup
from playwright.sync_api import Page, sync_playwright

COURSE_LINK = 'a[href*="preview_course_nopop.php"]'


def fetch_page(browser_page: Page, url: str, ready: str) -> BeautifulSoup:
    browser_page.goto(url, wait_until='domcontentloaded')
    browser_page.locator(ready).first.wait_for(state='attached')
    return BeautifulSoup(browser_page.content(), 'html.parser')


def fetch_course_identifiers(
    catalog_url: str,
    *,
    index_label: str = 'Course Descriptions',
    course_link: str = COURSE_LINK,
) -> list[str]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chromium')
        try:
            return fetch_catalog(browser.new_page(), catalog_url, index_label, course_link)
        finally:
            browser.close()


def fetch_catalog(
    browser_page: Page,
    catalog_url: str,
    index_label: str = 'Course Descriptions',
    course_link: str = COURSE_LINK,
) -> list[str]:
    home = fetch_page(browser_page, catalog_url, f'a.navbar:has-text("{index_label}")')
    index = next(
        (link for link in home.select('a.navbar[href]') if link.get_text(' ', strip=True) == index_label),
        None,
    )
    if index is None:
        raise ValueError(f'No course-description link on {catalog_url}.')
    index_url = urljoin(catalog_url, index['href'])

    return fetch_index(browser_page, index_url, course_link)


def fetch_index(browser_page: Page, index_url: str, course_link: str = COURSE_LINK) -> list[str]:
    """Read an Acalog course index, including catalogs without a sidebar link."""
    pages = {1: index_url}
    visited = set()
    codes = set()
    while pages.keys() - visited:
        number = min(pages.keys() - visited)
        url = pages[number]
        page = fetch_page(browser_page, url, course_link)
        links = page.select(course_link)
        if not links:
            raise ValueError(f'No courses found at {url}.')
        page_codes = set()
        for link in links:
            label = ' '.join(link.get_text(' ', strip=True).split())
            code, separator, _ = label.partition(' - ')
            if not separator:
                raise ValueError(f'Missing course-code delimiter in {label!r}.')
            page_codes.add(code)
        if not page_codes - codes:
            raise ValueError(f'Catalog page {number} repeats previously seen codes at {url}.')
        codes.update(page_codes)

        for link in page.select('a[aria-label^="Page "][href]'):
            target = urljoin(url, link['href'])
            query = parse_qs(urlsplit(target).query)
            if 'filter[cpage]' in query:
                pages.setdefault(int(query['filter[cpage]'][0]), target)
        visited.add(number)

    return sorted(codes)
