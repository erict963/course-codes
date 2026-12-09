"""Read Loyola Marymount's academic, law, and Extension catalogs."""

import re
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

BULLETIN_URL = 'https://bulletin.lmu.edu/course-descriptions/all-programs/'
LAW_URL = 'https://webdb.lls.edu/courses/crs-listing.php'
EXTENSION_URL = 'https://registration.xendirect.com/lmuextension/search.cfm'
COHORT_CODE = re.compile(r'SDCXCOHORT \d+')


def extension_codes(session):
    response = request(session, 'GET', EXTENSION_URL)
    search = BeautifulSoup(response.text, 'html.parser')
    form = search.select_one('form:has(select[name="sesID"])')
    if form is None:
        raise ValueError('No session picker in the LMU Extension catalog.')

    session_options = form.select('select[name="sesID"] option[value]:not([value="0"])')
    if not session_options:
        raise ValueError('No sessions in the LMU Extension catalog.')

    results_url = urljoin(response.url, form['action'])
    course_urls = set()
    for option in session_options:
        response = request(
            session, 'POST', results_url,
            data={'keyword': '', 'sesID': option['value'], 'catID': '0'},
        )
        results = BeautifulSoup(response.text, 'html.parser')
        links = results.select('a[href^="courseDisplay.cfm?schID="]')
        if not links:
            raise ValueError(f'No LMU Extension courses found for {option.get_text(strip=True)}.')
        course_urls.update(urljoin(response.url, link['href']) for link in links)

    for url in sorted(course_urls):
        detail = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
        cell = detail.select_one('td:has(> strong:-soup-contains("Course Code")) + td')
        if cell is None:
            raise ValueError(f'Missing LMU Extension course code at {url}.')
        code = ' '.join(cell.get_text(' ', strip=True).upper().split())
        if not code:
            raise ValueError(f'Empty LMU Extension course code at {url}.')
        if not COHORT_CODE.fullmatch(code):
            yield code


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        bulletin = BeautifulSoup(request(session, 'GET', BULLETIN_URL).text, 'html.parser')
        codes = [
            ' '.join(entry.get_text(' ', strip=True).split())
            for entry in bulletin.select('#textcontainer .detail-code')
        ]
        if not codes:
            raise ValueError('No course codes in the Loyola Marymount Academic Bulletin.')

        law = BeautifulSoup(request(session, 'GET', LAW_URL).text, 'html.parser')
        law_links = law.select('a[href^="crs-description.php?c="]')
        if not law_links:
            raise ValueError('No course codes in the Loyola Law School catalog.')
        codes.extend(parse_qs(urlsplit(link['href']).query)['c'][0] for link in law_links)

        codes.extend(extension_codes(session))

    return codes
