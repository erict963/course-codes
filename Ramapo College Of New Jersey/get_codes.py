"""Read Ramapo's published course search from its public Coursedog API."""

import json
from uuid import uuid4

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_ORIGIN = 'https://catalog.ramapo.edu'
API_ORIGIN = 'https://app.coursedog.com'
PAGE_SIZE = 250
SCHEDULE_URL = 'https://myssb.ramapo.edu/StudentRegistrationSsb/ssb/'


def _expand(payload, index):
    """Resolve a value from Nuxt's flat array of references."""
    value = payload[index]
    if isinstance(value, dict):
        return {key: _expand(payload, child) for key, child in value.items()}
    if isinstance(value, list):
        return [_expand(payload, child) for child in value]
    return value


def fetch_codes() -> list[str]:
    codes = []
    seen_rows = set()
    with requests.Session() as session:
        response = request(session, 'GET', CATALOG_ORIGIN + '/courses')
        script = BeautifulSoup(response.text, 'html.parser').find(id='__NUXT_DATA__')
        if script is None or not script.string:
            raise ValueError('The Ramapo course search did not publish its catalog settings.')
        payload = json.loads(script.string)
        settings = next(
            (item for item in payload if isinstance(item, dict) and 'activeCatalog' in item),
            None,
        )
        if settings is None:
            raise ValueError('The Ramapo course search did not identify its active catalog.')
        dates = _expand(payload, settings['effectiveDatesRange'])
        start = dates['effectiveStartDate']
        end = dates['effectiveEndDate'] or start
        school = payload[settings['school']]
        url = f'{API_ORIGIN}/api/v1/cm/{school}/courses/search/%24filters'
        params = {
            'catalogId': payload[settings['activeCatalog']],
            'limit': PAGE_SIZE,
            'orderBy': '_id',
            'formatDependents': 'false',
            'effectiveDatesRange': f'{start},{end}',
            'ignoreEffectiveDating': 'false',
            'ignoreTotalCount': 'false',
            'columns': 'subjectCode,courseNumber',
        }
        filters = {'condition': 'AND', 'filters': [_expand(payload, settings['coursesFilters'])]}
        headers = {
            'Origin': CATALOG_ORIGIN,
            'Referer': CATALOG_ORIGIN + '/',
            'X-Requested-With': 'catalog',
        }

        total = None
        while total is None or len(codes) < total:
            params['skip'] = len(codes)
            page = request(
                session, 'POST', url, params=params, json=filters, headers=headers,
            ).json()
            rows = page['data']
            if total is None:
                total = page['listLength']
            if not rows or page['listLength'] != total or page['skip'] != len(codes):
                raise ValueError('Ramapo catalog pagination returned inconsistent results.')
            for row in rows:
                if row['_id'] in seen_rows:
                    raise ValueError(f"Ramapo catalog repeated course row {row['_id']!r}.")
                seen_rows.add(row['_id'])
                codes.append(f"{row['subjectCode']} {row['courseNumber']}")
        if len(codes) != total:
            raise ValueError('Ramapo catalog returned a different total than advertised.')
        codes.extend(_continuing_education_codes(session))
    return codes


def _continuing_education_codes(session):
    """Read noncredit offerings from the separate Banner terms."""
    request(session, 'GET', SCHEDULE_URL + 'term/termSelection', params={'mode': 'search'})
    term_offset = 1
    terms = []
    while True:
        page = request(session, 'GET', SCHEDULE_URL + 'classSearch/getTerms', params={
            'searchTerm': '', 'offset': term_offset, 'max': PAGE_SIZE,
        }).json()
        terms.extend(term['code'] for term in page if 'Cont Ed' in term['description'])
        if len(page) < PAGE_SIZE:
            break
        term_offset += len(page)

    codes = []
    for term in terms:
        search_id = uuid4().hex
        response = request(session, 'POST', SCHEDULE_URL + 'term/search', params={'mode': 'search'}, data={
            'term': term, 'studyPath': '', 'studyPathText': '', 'startDatepicker': '',
            'endDatepicker': '', 'uniqueSessionId': search_id,
        }).json()
        if not response.get('fwdURL'):
            raise ValueError(f'Ramapo Banner could not select continuing education term {term}.')
        offset = 0
        while True:
            page = request(session, 'GET', SCHEDULE_URL + 'searchResults/searchResults', params={
                'txt_term': term, 'pageOffset': offset, 'pageMaxSize': PAGE_SIZE,
                'uniqueSessionId': search_id,
            }).json()
            if not page['success']:
                raise ValueError(f'Ramapo Banner could not load continuing education term {term}.')
            rows = page['data'] or []
            codes.extend(f"{row['subject']} {row['courseNumber']}" for row in rows)
            offset += len(rows)
            if offset == page['totalCount']:
                break
            if not rows or offset > page['totalCount']:
                raise ValueError(f'Ramapo Banner pagination failed for term {term}.')
    return codes
