"""Read PCC's credit, noncredit, and Extension course catalogs."""

import json
import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.augusoft_catalog import course_identifier, fetch_augusoft_codes
from _common.ed2go_catalog import fetch_ed2go_codes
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
    codes.update(fetch_augusoft_codes(EXTENSION))
    codes.update(fetch_ed2go_codes(FUNDAMENTALS, CAREER))
    return sorted(codes | PRINT_CATALOG_CODES)
