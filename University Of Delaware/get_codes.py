"""Delaware undergraduate and graduate catalogs and statewide OLLI listings."""

import re
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import Error, sync_playwright

from _common.acalog_catalog import COURSE_LINK, fetch_page
from _common.noncredit import titled_code
from _common.scraper_http import request

CATALOGS = (
    'https://catalog.udel.edu/content.php?catoid=97&navoid=35898',
    'https://catalog.udel.edu/content.php?catoid=96&navoid=35419',
)
OLLI = 'https://www.olli.udel.edu/digital-catalog/'


# Leave, sustaining and study-away registration records.
ADMIN = {
    'UNIV 363', 'UNIV 369', 'UNIV 370', 'UNIV 371', 'UNIV 372', 'UNIV 373',
    'UNIV 500', 'UNIV 550', 'UNIV 654', 'UNIV 655', 'UNIV 670', 'UNIV 895',
    'UNIV 899', 'UNIV 999', 'NURS 999',
}


def eligible(code, title):
    if code in ADMIN:
        return False
    if not code.startswith('PCS '):
        return True
    # PCS publishes its identifiers in the graduate catalog. Keep exam prep,
    # math bridge, nursing refresher and courses with graded work, interactive
    # exercises or assignments. Exclude bundles, events and seminar series.
    if 'bundle' in title.lower():
        return False
    number = int(code.split()[1])
    return (101 <= number <= 114 or 117 <= number <= 119 or 121 <= number <= 128
            or number in {133, 136, 142, 144, 145, 146, 147, 148, 151}
            or 137 <= number <= 141 or 152 <= number <= 163)


def academic(page, index):
    pages = {1: index}
    visited = set()
    codes = set()
    while pages.keys() - visited:
        number = min(pages.keys() - visited)
        url = pages[number]
        for attempt in range(3):
            try:
                soup = fetch_page(page, url, COURSE_LINK)
                break
            except Error:
                if attempt == 2:
                    raise
                page.goto('about:blank')
        if number % 10 == 0:
            print(f'{index}: read page {number}', flush=True)
        current = set()
        for row in soup.select(COURSE_LINK):
            text = ' '.join(row.text.split())
            if text == '-':  # Empty record at the head of the graduate index.
                continue
            code, separator, title = text.partition(' - ')
            if not separator:
                raise ValueError(f'Unrecognized Delaware listing: {text}')
            if not eligible(code, title):
                continue
            current.add(code)
        if not current - codes:
            raise ValueError(f'Repeated or empty Delaware page at {url}')
        codes.update(current)
        for link in soup.select('a[aria-label^="Page "][href]'):
            target = urljoin(url, link['href'])
            query = parse_qs(urlsplit(target).query)
            if 'filter[cpage]' in query:
                pages.setdefault(int(query['filter[cpage]'][0]), target)
        visited.add(number)
    print(f'{index}: {len(visited)} pages and {len(codes)} courses', flush=True)
    return codes


def lifelong():
    soup = BeautifulSoup(request(requests, 'GET', OLLI).content, 'html.parser')
    courses = soup.select('a.frm-detail-link[href*="/course/"]')
    if not courses or soup.select_one('a.next.page-numbers'):
        raise ValueError('Incomplete Delaware OLLI directory')
    codes = set()
    for link in courses:
        description = link.parent.parent.get_text(' ', strip=True)
        # Avoid independent art projects, open studios and reading groups.
        if not re.search(r'homework|quizzes|\bweekly assignments|writing assignments|'
                         r'specific assignments|practice exams?|problem sets?', description, re.I):
            continue
        heading = link.find_previous('h4').get_text(' ', strip=True)
        match = re.fullmatch(r'(.+?)\s*\(([A-Z]+[0-9]+)\)', heading)
        if not match:
            raise ValueError(f'Unexpected OLLI course: {heading}')
        title, code = match.groups()
        codes.add(titled_code(code, title))
    print(f'OLLI: {len(courses)} profiles and {len(codes)} courses', flush=True)
    return codes


def fetch_codes() -> list[str]:
    codes = lifelong()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        try:
            page = browser.new_page()
            page.set_default_navigation_timeout(60000)
            page.route('**/*', lambda route: route.abort() if route.request.resource_type in
                       ('image', 'font', 'media', 'stylesheet') else route.continue_())
            for index in CATALOGS:
                codes.update(academic(page, index))
        finally:
            browser.close()
    return sorted(codes)
