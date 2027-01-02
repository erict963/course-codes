"""UNT academic catalogs, addenda, and professional learning catalog."""
import re
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_index, fetch_page
from _common.noncredit import titled_code
from _common.scraper_http import request

CATALOG = 'https://catalog.unt.edu/content.php?catoid={}&navoid={}'
PROLEARNING = 'https://prolearning.unt.edu/unt/course/course.aspx?catId='

# Reviewed individual category descriptions: credential assignments and
# feedback, exam prep modules, quizzes, case studies, and applied projects.
REVIEWED = {
    '7', '10', '11', '24', '25', '27', '28', '72', '75', '186', '255',
    '256', '259', '272', '299', '349', '362',
}


def category(category_id):
    with requests.Session() as session:
        response = request(session, 'GET', PROLEARNING + category_id)
    page = BeautifulSoup(response.content, 'html.parser')
    if not page.select_one('h1'):
        raise ValueError(f'Missing ProLearning category {category_id}')
    children = set(re.findall(
        r"""href=["'](?:\./|/unt/course/)?course\.aspx\?catId=([0-9]+)""",
        response.text, re.I,
    ))
    codes = set()
    for entry in page.select('[data-courseid]'):
        # CourseID is distinct from the class ID and fiscal-year SKU.
        code = entry['data-courseid']
        if code in REVIEWED:
            codes.add(titled_code(code, entry['data-title']))
    return children, codes


def professional_codes():
    pending = {'9', '6'}  # Course Catalog and UNT WISE
    seen = set()
    codes = set()
    with ThreadPoolExecutor(max_workers=4) as pool:
        while pending:
            batch = sorted(pending)
            seen.update(batch)
            pending.clear()
            for children, found in pool.map(category, batch):
                pending.update(children - seen)
                codes.update(found)
    if not codes:
        raise ValueError('Missing UNT professional courses')
    return codes


def academic_codes(page, catalog, index, addendum):
    codes = set(fetch_index(page, CATALOG.format(catalog, index)))
    updates = fetch_page(page, CATALOG.format(catalog, addendum), 'td.block_content h4')
    headings = {h.get_text(' ', strip=True): h for h in updates.select('td.block_content h4')}
    if 'New Courses' not in headings:
        raise ValueError(f'Missing course addendum for {catalog}')
    for section in ('New Courses', 'Course Changes', 'Course Deletions'):
        if section not in headings:
            continue
        for cell in headings[section].find_next('table').select('tr td:first-child'):
            code = ' '.join(cell.stripped_strings).replace('\xa0', ' ').strip()
            if not code or code == 'Course':
                continue
            if not re.fullmatch(r'[A-Z]+ [0-9]+[A-Z]*', code):
                raise ValueError(f'Unexpected addendum identifier: {code!r}')
            if section == 'Course Deletions':
                codes.discard(code)
            else:
                codes.add(code)
    return codes


def fetch_codes() -> list[str]:
    codes = set()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        try:
            page = browser.new_page()
            codes.update(academic_codes(page, 40, 4629, 4687))
            codes.update(academic_codes(page, 39, 4531, 4522))
        finally:
            browser.close()
    codes.update(professional_codes())
    return list(codes)
