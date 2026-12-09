"""Read Lone Star's credit, continuing education, and dual-credit catalogs."""

import re

import requests

from _common.scraper_http import request

CATALOG_HOME = 'https://www.lonestar.edu/catalog/'
CATALOG_API = 'https://lonestar.kuali.co/api/v1/catalog'
CATALOG_ID = re.compile(r"window\.catalogId\s*=\s*['\"]([a-f0-9]+)['\"]")
CATALOG_YEAR = re.compile(r'(\d{4})\s*[-–]\s*(\d{4})')
COURSE_CODE = re.compile(r'([A-Z]+)\s*(\d+)')
EXAM_ONLY_CODES = {'MUSIXXXX', 'WLDGXXX1', 'WLDGXXXX'}


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        home = request(session, 'GET', CATALOG_HOME).text
        credit_id = CATALOG_ID.search(home)
        if credit_id is None:
            raise ValueError('No credit catalog ID found on the Lone Star catalog homepage.')

        catalogs = request(session, 'GET', f'{CATALOG_API}/public/catalogs').json()
        by_id = {catalog['_id']: catalog['title'].strip() for catalog in catalogs}
        credit_year = CATALOG_YEAR.search(by_id[credit_id[1]])
        if credit_year is None:
            raise ValueError('No academic year found for the Lone Star credit catalog.')

        titles = [f'{credit_year[1]}–{credit_year[2]} Continuing Education Catalog', 'Dual-Credit Catalog']
        by_title = {title: catalog_id for catalog_id, title in by_id.items()}
        catalog_ids = [credit_id[1], *(by_title[title] for title in titles)]

        codes = []
        for catalog_id in catalog_ids:
            courses = request(
                session, 'GET', f'{CATALOG_API}/courses/{catalog_id}', params={'q': ''}
            ).json()
            if not courses:
                raise ValueError(f'No courses found in Lone Star catalog {catalog_id}.')
            identifiers = [entry['__catalogCourseId'] for entry in courses]

            addenda = request(session, 'GET', f'{CATALOG_API}/addenda/{catalog_id}').json()
            for entry in addenda:
                if entry['itemType'] == 'courses' and entry['type'] == 'new':
                    identifier, separator, _ = entry['title'].partition(' - ')
                    if not separator:
                        raise ValueError(f'Missing course code in addendum entry {entry["title"]!r}.')
                    identifiers.append(identifier)

            for identifier in identifiers:
                identifier = identifier.strip()
                if identifier in EXAM_ONLY_CODES:
                    continue
                match = COURSE_CODE.fullmatch(identifier)
                if match is None:
                    raise ValueError(f'Unexpected Lone Star course code {identifier!r}.')
                codes.append(' '.join(match.groups()))

    return codes
