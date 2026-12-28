"""Read SMU's published academic and Continuing and Professional Education catalogs."""

from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from _common.coursedog_catalog import fetch_active_courses
from _common.scraper_http import request

PUBLISHED = {
    'id': 'catalogPrint-course',
    'condition': 'field',
    'name': 'catalogPrint',
    'inputType': 'boolean',
    'group': 'course',
    'type': 'is',
    'value': True,
    'customField': False,
}
SEARCH = (
    'https://go.smu.edu/search/publicCourseAdvancedSearch.do'
    '?method=doPaginatedSearch&searchType=direct&courseSearch.courseDescriptionKeyword='
)
AREA = 'https://go.smu.edu/public/category/programArea.do?method=load&selectedProgramAreaId='


def professional_codes(session):
    codes = set()
    areas = set()
    url = SEARCH
    while url:
        page = BeautifulSoup(request(session, 'GET', url).content, 'html.parser')
        found = {tag.get_text(strip=True) for tag in page.select('.courseCode')}
        if not found - codes:
            raise ValueError('Empty or repeated CAPE course results')
        codes.update(found)
        for link in page.select('a[href*="type=subject"]'):
            areas.add(parse_qs(urlsplit(link['href']).query)['objectId'][0])
        following = page.select_one('a[title="Next page"][href]')
        url = urljoin(url, following['href']) if following else None

    # Subject pages also list courses without an open section.
    if not areas:
        raise ValueError('No CAPE program areas')
    for area in sorted(areas):
        page = BeautifulSoup(request(session, 'GET', AREA + area).content, 'html.parser')
        entries = page.select('.courseCode')
        if not entries:
            raise ValueError(f'No courses at {AREA + area}')
        codes.update(tag.get_text(strip=True) for tag in entries)
    # Southwest Regional Cyber Implementation Conference sponsorship packages.
    codes.discard("CMMCEVENTSPONSORS")
    return codes


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        codes = professional_codes(session)
    rows = fetch_active_courses('https://catalog.smu.edu', PUBLISHED)
    codes.update(f"{row['subjectCode']} {row['courseNumber']}" for row in rows)
    return sorted(codes)
