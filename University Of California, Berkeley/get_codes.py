"""Read both Berkeley catalogs, Extension search and its academic area feeds."""

from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.coursedog_catalog import fetch_active_courses
from _common.scraper_http import request

SEARCH = (
    'https://extension.berkeley.edu/search/publicCourseAdvancedSearch.do'
    '?method=doPaginatedSearch&searchType=direct&courseSearch.courseDescriptionKeyword='
)
AREA = 'https://spocc.berkeley.edu/courses/area/'


def extension_codes(session):
    codes = set()
    areas = set()
    url = SEARCH
    while url:
        page = BeautifulSoup(request(session, 'GET', url).content, 'html.parser')
        found = {tag.get_text(strip=True) for tag in page.select('.courseCode')}
        if not found - codes:
            raise ValueError('Empty or repeated Berkeley Extension course results')
        codes.update(found)
        for link in page.select('a[href*="type=subject"]'):
            areas.add(link.get_text(strip=True).rsplit(' (', 1)[0])
        following = page.select_one('a[title="Next page"][href]')
        url = urljoin(url, following['href']) if following else None

    # The subject feeds include additional offerings without an open section.
    if not areas:
        raise ValueError('Missing Berkeley Extension subject filters')
    for area in sorted(areas):
        rows = request(session, 'GET', AREA + area, params={'_format': 'json'}).json()
        if not rows:
            raise ValueError(f'Empty Berkeley Extension subject: {area}')
        codes.update(row['courseId'] for row in rows)
    return codes


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        codes = extension_codes(session)
    print(f'Extension: {len(codes)}', flush=True)
    for level in ('undergraduate', 'graduate'):
        origin = f'https://{level}.catalog.berkeley.edu'
        rows = fetch_active_courses(origin, use_catalog_filters=True)
        print(f'{level}: {len(rows)}', flush=True)
        for row in rows:
            subject, number = row['subjectCode'], row['courseNumber']
            if not subject or not number:
                raise ValueError(f"Missing Berkeley course identifier: {row['code']!r}")
            codes.add(f'{subject} {number}')
    return sorted(codes)
