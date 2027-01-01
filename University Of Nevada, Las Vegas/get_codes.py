"""UNLV undergraduate, graduate, professional and lifelong learning courses."""
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_index
from _common.scraper_http import request

CATALOG = 'https://catalog.unlv.edu/content.php?catoid={}&navoid={}'
SCHEDULE = ('https://register.edoutreach.unlv.edu/wconnect/ShowSchedule.awp'
            '?&Mode=GROUP&Group=:FULL&Title=All+Courses')
ASSESSMENTS = {'CEE 499', 'CRJ 794', 'CRJ 796', 'SPAN 799'}

# Reviewed catalog codes for preparation, assigned work, practice labs,
# portfolio projects and writing feedback. No bundled or term-based IDs.
LIFELONG = {
    'BD6106', 'CP6220', 'EL1115', 'EL1116', 'EL1118', 'EL1119', 'EL1121',
    'EL1122', 'EL1124', 'EL1125', 'GE1105', 'GR1166', 'LA1136', 'LA1138',
    'LN1100', 'LN1101', 'ME6121', 'NA1100', 'PM6103', 'PM6104', 'PM6105',
    'PM6106', 'PM6107', 'PM6112', 'RG6180', 'RP1104', 'TL1101', 'WM8106',
    'WM8156', 'WM8187', 'WR1105',
}


def catalog_code(url):
    with requests.Session() as session:
        html = request(session, 'GET', url).text
    if '<legend>Courses in this package</legend>' in html:
        return None
    if 'Course:' not in html or '<h1>' not in html:
        raise ValueError(f'Missing UNLV course details at {url}')
    # The other-dates link explicitly names a catalog code, distinct from
    # the enrollment number. Some profiles only have an enrollment number.
    match = re.search(r'cocatcode=\[([^\]]+)\]', html, re.I)
    return match[1] if match and match[1] in LIFELONG else None


def fetch_codes() -> list[str]:
    codes = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        try:
            page = browser.new_page()
            for catalog, index in ((53, 17221), (52, 16689)):
                for value in fetch_index(page, CATALOG.format(catalog, index)):
                    # The department curricula omit Acalog's trailing asterisk.
                    code = value.upper().removesuffix('*')
                    if code not in ASSESSMENTS:
                        codes.append(code)
        finally:
            browser.close()

    with requests.Session() as session:
        listing = BeautifulSoup(request(session, 'GET', SCHEDULE).content, 'html.parser')
    urls = {urljoin(SCHEDULE, a['href']) for a in listing.select('a[href^="CourseStatus.awp"]')}
    if not urls:
        raise ValueError('Empty UNLV Lifelong Learning schedule')
    with ThreadPoolExecutor(max_workers=5) as pool:
        codes.extend(filter(None, pool.map(catalog_code, sorted(urls))))
    return codes
