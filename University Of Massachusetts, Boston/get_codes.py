"""UMass Boston annual catalogs, current schedules and counselor training."""
import re
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_catalog
from _common.scraper_http import request

CATALOG = 'https://catalog.umb.edu/'
SCHEDULE = 'https://courses.umb.edu/search/'
ACEP = 'https://www.umb.edu/academics/program-finder/addictions-counselor-educational-program-acep/'


def scheduled_courses(url):
    with requests.Session() as session:
        html = request(session, 'GET', url).text
    titles = re.findall(r'class="program__name">([^<]+)', html)
    if not titles:
        raise ValueError(f'No courses at {url}')
    codes = []
    for title in titles:
        match = re.match(r'([A-Z-]+(?: [A-Z]+)? [0-9]+[A-Z]*) ', title)
        if not match:
            raise ValueError(f'Unexpected course heading: {title}')
        if title != 'CAS 600 Program Fee':
            codes.append(match[1])
    return codes


def fetch_codes() -> list[str]:
    codes = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        try:
            page = browser.new_page()
            for catalog in (70, 71):
                index = fetch_catalog(page, f'{CATALOG}index.php?catoid={catalog}')
                codes.extend(code.upper() for code in index)  # BIOl 311 in annual catalog
        finally:
            browser.close()

    with requests.Session() as session:
        catalog = request(session, 'GET', ACEP).text
        counselor = set(re.findall(r'\((ACDTSP[0-9]+)\)', catalog))
        if len(counselor) < 8:
            raise ValueError('Incomplete addictions counselor course list')
        codes.extend(counselor)

        page = BeautifulSoup(request(session, 'GET', SCHEDULE + '?courseStudyLevel=Undergraduate').text, 'html.parser')
        terms = [option['value'] for option in page.select('#cs-term option[value]')]
        if not terms:
            raise ValueError('No UMass Boston terms')
        urls = []
        for term in terms:
            url = SCHEDULE + term + '/'
            html = request(session, 'GET', url).text
            # The number of sections per page varies by term and subject.
            pages = re.findall(r'href="[^"]*\?page=([0-9]+)&"', html)
            if not pages:
                raise ValueError(f'Missing pagination for {term}')
            last = max(map(int, pages))
            urls.append(url)
            urls.extend(f'{url}?page={n}&' for n in range(2, last + 1))
    with ThreadPoolExecutor(max_workers=4) as pool:
        for group in pool.map(scheduled_courses, urls):
            codes.extend(group)
    return codes
