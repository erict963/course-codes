"""Read PCC's credit, noncredit, and Extension course catalogs."""

import json
import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from _common.augusoft_catalog import course_identifier, fetch_augusoft_codes
from _common.scraper_http import request

CATALOG = 'https://curriculum.pasadena.edu/'
CREDIT = 'course-descriptions/'
NONCREDIT = 'noncredit-courses/'
EXTENSION = 'https://pasadena.augusoft.net'
FUNDAMENTALS = 'https://www.ed2go.com/pcclearn/SearchResults.aspx?Sort=Relevance'
CAREER = 'https://careertraining.ed2go.com/pasadena/training-programs/?PAGE_SIZE=50'
# Winter 2027 advertises this March-start class before it appears in the registration listings.
# https://pasadena.augusoft.net/customers/PAS/Files/Win27Catalog.pdf
PRINT_CATALOG_CODES = {'4313X ADOBE PHOTOSHOP ESSENTIALS'}
SUBJECT = re.compile(r'^/(?:course-descriptions|noncredit-courses)/[^/]+/$')


def catalog_page(session, path):
    url = urljoin(CATALOG, path)
    return BeautifulSoup(request(session, 'GET', url).text, 'html.parser')


def academic_codes(session):
    subjects = set()
    for path in (CREDIT, NONCREDIT):
        index = catalog_page(session, path)
        links = {link['href'] for link in index.select('main a[href]') if SUBJECT.fullmatch(link['href'])}
        if not links:
            raise ValueError(f'Missing Pasadena subject listing for {path}')
        subjects.update(links)
    codes = set()
    for path in sorted(subjects):
        subject = catalog_page(session, path)
        entries = subject.select('main .courseblock .detail-code_html')
        if not entries:
            raise ValueError(f'Missing Pasadena course descriptions at {path}')
        codes.update(' '.join(entry.get_text(' ', strip=True).split()) for entry in entries)

    addendum = catalog_page(session, 'addendum/').select_one('#coursestextcontainer')
    if addendum is None or 'There are no addendum items at this time.' not in addendum.get_text(' ', strip=True):
        raise ValueError('Review the course section of the PCC catalog addendum for new courses.')

    print(f'PCC academic catalog: {len(codes)} codes across {len(subjects)} subjects')
    return codes


def ed2go_page(page, url):
    response = page.goto(url, wait_until='domcontentloaded', timeout=45000)
    if response.status != 200:
        raise ValueError(f'Ed2go catalog returned HTTP {response.status} at {url}')
    return BeautifulSoup(page.content(), 'html.parser')


def fundamentals_codes(page):
    index = ed2go_page(page, FUNDAMENTALS)
    showing = index.select_one('.pag-text')
    match = re.fullmatch(r'Showing \d+ / (\d+)', showing.get_text(' ', strip=True)) if showing else None
    if not match:
        raise ValueError('Missing ed2go Fundamentals listing size')
    total = int(match[1])
    catalog = ed2go_page(page, f'{FUNDAMENTALS}&MaxResultCount={total}')
    for script in catalog.select('script[type="application/ld+json"]'):
        data = json.loads(script.string)
        for item in data.get('@graph', []):
            if item.get('@type') != 'ItemList':
                continue
            records = [entry['item'] for entry in item['itemListElement']]
            if len(records) != total:
                raise ValueError(f'Ed2go Fundamentals returned {len(records)} of {total} courses')
            return {course_identifier(course['courseCode'].upper(), course['name']) for course in records}
    raise ValueError('Missing ed2go Fundamentals course records')


def career_codes(page):
    listing = ed2go_page(page, CAREER)
    pagination = listing.select_one('.ed-pagination-num')
    pages = re.fullmatch(r'Page 1 of (\d+)', pagination.get_text(' ', strip=True)) if pagination else None
    total = re.search(r'Total Results:\s*(\d+)', listing.get_text(' ', strip=True))
    if not pages or not total:
        raise ValueError('Missing ed2go Career Training pagination')
    records = {}
    for number in range(1, int(pages[1]) + 1):
        if number > 1:
            listing = ed2go_page(page, f'{CAREER}&PAGE_NUMBER={number}')
        for link in listing.select('a.catalog-product-link[onclick]'):
            payload = link['onclick'].partition('publishAnalyticsEvent(')[2]
            data, _ = json.JSONDecoder().raw_decode(payload)
            product, = data['ecommerce']['click']['products']
            records[link['href']] = course_identifier(product['id'].upper(), product['name'])
    if len(records) != int(total[1]):
        raise ValueError(f'Ed2go Career Training returned {len(records)} of {total[1]} courses')
    return set(records.values())


def ed2go_codes():
    with sync_playwright() as playwright:
        # Both school-branded ed2go sites reject direct HTTP outside installed Chrome.
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        page = browser.new_page()
        page.route(
            '**/*', lambda route: route.continue_()
            if route.request.resource_type == 'document' else route.abort(),
        )
        fundamentals = fundamentals_codes(page)
        career = career_codes(page)
        browser.close()
    print(f'PCC ed2go: {len(fundamentals)} Fundamentals codes and {len(career)} Career Training codes')
    return fundamentals | career


def protrain_codes(session):
    url = f'{EXTENSION}/info/landing/protrain-career'
    index = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
    urls = {
        link['href']
        for link in index.select('a[href^="https://pasadena.theknowledgebase.org/"][href*="/catalog/"]')
    }
    if not urls:
        raise ValueError('Missing PCC ProTrain catalog links')
    courses = set()
    for url in sorted(urls):
        response = request(session, 'GET', url)
        payload = response.text.partition('checkoutTracking.viewItemList({')[2]
        if not payload:
            raise ValueError(f'Missing published ProTrain course codes at {url}')
        data, _ = json.JSONDecoder().raw_decode('{' + payload)
        courses.update(course_identifier(item['item_id'], item['item_name']) for item in data['items'])
    print(f'PCC ProTrain: {len(courses)} codes across {len(urls)} live and mentored course lists')
    return courses


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        codes = academic_codes(session) | protrain_codes(session)
    return sorted(codes | fetch_augusoft_codes(EXTENSION) | ed2go_codes() | PRINT_CATALOG_CODES)
