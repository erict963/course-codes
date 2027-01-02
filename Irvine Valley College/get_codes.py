"""Read Irvine Valley's current catalog, including its Emeritus and CCN listings."""

from urllib.parse import urlencode

from bs4 import BeautifulSoup
from playwright.sync_api import Page, sync_playwright

CATALOG_URL = 'https://irvine.curriqunet.com/Catalog'


def get_json(browser_page: Page, endpoint: str, **params) -> dict:
    return browser_page.evaluate(
        """async url => {
            const response = await fetch(url, {signal: AbortSignal.timeout(45000)});
            if (!response.ok) throw new Error(`Catalog request failed: ${response.status} ${url}`);
            return response.json();
        }""",
        f'{CATALOG_URL}/{endpoint}?{urlencode(params)}',
    )


def read_page(browser_page: Page, catalog_id: int, section: dict) -> dict:
    return get_json(browser_page, '_getPage', catalogId=catalog_id, id=section['id'])


def get_children(browser_page: Page, catalog_id: int, section: dict) -> list[dict]:
    page = read_page(browser_page, catalog_id, section)
    return [
        child
        for block in page['body']
        for group in block.get('navlist', [])
        for child in get_json(browser_page, '_getNavigation', id=catalog_id, parentId=group['id'])['navs']
    ]


def read_codes(page: dict) -> list[str]:
    codes = []
    for block in page['body']:
        content = BeautifulSoup(block.get('text') or '', 'html.parser')
        for heading in content.select('.course-title-header'):
            subject = heading.select_one('.course-subject').get_text(' ', strip=True)
            number = heading.select_one('.course-number').get_text(' ', strip=True)
            codes.append(' '.join(f'{subject} {number}'.split()))
    # The catalog includes a Language subject page with an empty course block.
    if not codes and page['page']['text'] != 'LANG-Language':
        raise ValueError(f'No course codes found in {page["page"]["text"]}.')
    return codes


def read_addendum(page: dict) -> list[str]:
    codes = []
    # The addendum stores headings and their lists in separate content blocks.
    content = BeautifulSoup(
        '\n'.join(block.get('text') or '' for block in page['body']), 'html.parser'
    )
    for heading in content.select('h3'):
        if heading.get_text(strip=True) in {'New Courses', 'Reactivated Courses'}:
            course_list = heading.find_next_sibling()
            if course_list is None or course_list.name != 'ul':
                raise ValueError('A course list is missing from the Irvine Valley catalog addendum.')
            codes.extend(' '.join(item.get_text(' ', strip=True).split()) for item in course_list.select('li'))
    return codes


def fetch_codes() -> list[str]:
    with sync_playwright() as playwright:
        # The catalog's JSON endpoints return HTTP 403 to direct requests.
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            browser_page = browser.new_page()
            response = browser_page.goto(CATALOG_URL, wait_until='domcontentloaded')
            if response is None or not response.ok:
                raise ValueError(f'Could not open the Irvine Valley catalog at {CATALOG_URL}.')
            navigation = get_json(browser_page, '_getNavigation', id='', navigationtypeId=1)
            catalog_id = navigation['moduleid']
            catalog_sections = {section['text'].strip(): section for section in navigation['navs']}
            tabs = {
                tab['text'].strip(): tab
                for tab in get_children(browser_page, catalog_id, catalog_sections['Courses'])
            }
            subjects = get_children(browser_page, catalog_id, tabs['Courses Index'])
            if not subjects:
                raise ValueError('No subjects found in the Irvine Valley catalog course index.')

            addendum = catalog_sections.get('Additions, Revisions, and Deletions')
            codes = read_addendum(read_page(browser_page, catalog_id, addendum)) if addendum else []
            sections = subjects + [tabs['Emeritus Institute Courses'], tabs['Common Course Number (CCN)']]
            codes.extend(
                code
                for section in sections
                for code in read_codes(read_page(browser_page, catalog_id, section))
            )
            return codes
        finally:
            browser.close()
