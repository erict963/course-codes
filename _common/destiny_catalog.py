"""Read public Destiny One searches and assess individual course descriptions."""

from concurrent.futures import ThreadPoolExecutor
from threading import local
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

SEARCH = ('/search/publicCourseAdvancedSearch.do?method=doPaginatedSearch'
          '&searchType=direct&courseSearch.courseDescriptionKeyword=')
DETAIL = '/search/publicCourseSearchDetails.do?method=load&courseId='
AREA = '/public/category/programArea.do?method=load&selectedProgramAreaId='


def _profiles(page):
    return {
        parse_qs(urlsplit(a['href']).query)['courseId'][0]
        for a in page.select('a[href*="publicCourseSearchDetails.do"][href*="courseId="]')
    }


def fetch_noncredit(origin, select, *, include_areas=False):
    ids = set()
    areas = set()
    with requests.Session() as session:
        url = origin + SEARCH
        while url:
            page = BeautifulSoup(request(session, 'GET', url).content, 'html.parser')
            found = _profiles(page)
            if not found - ids:
                raise ValueError(f'Empty or repeated course results at {url}')
            ids.update(found)
            for link in page.select('a[href*="type=subject"]'):
                areas.add(parse_qs(urlsplit(link['href']).query)['objectId'][0])
            following = page.select_one('a[title="Next page"][href]')
            url = urljoin(url, following['href']) if following else None
        if include_areas:
            if not areas:
                raise ValueError(f'No program areas for {origin}')
            for area in sorted(areas):
                url = origin + AREA + area
                page = BeautifulSoup(request(session, 'GET', url).content, 'html.parser')
                found = _profiles(page)
                if not found:
                    streams = page.select('a[href*="programStream.do"]')
                    if not streams:
                        raise ValueError(f'No courses or streams at {url}')
                    for link in streams:
                        stream = request(session, 'GET', urljoin(url, link['href']))
                        found.update(_profiles(BeautifulSoup(stream.content, 'html.parser')))
                ids.update(found)

    workers = local()

    def check(course_id):
        if not hasattr(workers, 'session'):
            workers.session = requests.Session()
        url = origin + DETAIL + course_id
        response = request(workers.session, 'GET', url)
        page = BeautifulSoup(response.content, 'html.parser')
        code = page.select_one('h1 .courseCode')
        title = page.select_one('h1 .title')
        if code is None or title is None:
            raise ValueError(f'Missing course heading at {url}')
        description = ' '.join(
            part.get_text(' ', strip=True) for part in page.select('.courseDescriptionCollapsibleWrapper')
        )
        return select(code.get_text(strip=True).upper(), ' '.join(title.get_text(' ', strip=True).split()),
                      ' '.join(description.split()))

    codes = set()
    with ThreadPoolExecutor(max_workers=5) as pool:
        for count, value in enumerate(pool.map(check, sorted(ids)), 1):
            if value:
                codes.add(value)
            if count % 250 == 0 or count == len(ids):
                print(f'{origin}: reviewed {count}/{len(ids)} profiles, {len(codes)} codes', flush=True)
    return codes
