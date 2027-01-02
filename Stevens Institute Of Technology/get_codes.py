"""Read Stevens’ published course search from its public Coursedog API."""

import json
import re

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_ORIGIN = 'https://stevens.catalog.prod.coursedog.com'
API_ORIGIN = 'https://app.coursedog.com'
PAGE_SIZE = 250


def _expand(payload, index):
    """Resolve a value from Nuxt's flat array of references."""
    value = payload[index]
    if isinstance(value, dict):
        return {key: _expand(payload, child) for key, child in value.items()}
    if isinstance(value, list):
        return [_expand(payload, child) for child in value]
    return value


def fetch_codes() -> list[str]:
    records = []
    seen_rows = set()
    with requests.Session() as session:
        response = request(session, 'GET', CATALOG_ORIGIN + '/courses')
        script = BeautifulSoup(response.text, 'html.parser').find(id='__NUXT_DATA__')
        if script is None or not script.string:
            raise ValueError('The Stevens course search did not publish its catalog settings.')
        payload = json.loads(script.string)
        settings = next(
            (item for item in payload if isinstance(item, dict) and 'activeCatalog' in item),
            None,
        )
        if settings is None:
            raise ValueError('The Stevens course search did not identify its active catalog.')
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
            'columns': 'name,code',
        }
        filters = {'condition': 'AND', 'filters': [_expand(payload, settings['coursesFilters'])]}
        headers = {
            'Origin': CATALOG_ORIGIN,
            'Referer': CATALOG_ORIGIN + '/',
            'X-Requested-With': 'catalog',
        }

        total = None
        while total is None or len(records) < total:
            params['skip'] = len(records)
            page = request(
                session, 'POST', url, params=params, json=filters, headers=headers,
            ).json()
            rows = page['data']
            if total is None:
                total = page['listLength']
            if not rows or page['listLength'] != total or page['skip'] != len(records):
                raise ValueError('Stevens catalog pagination returned inconsistent results.')
            for row in rows:
                if row['_id'] in seen_rows:
                    raise ValueError(f"Stevens catalog repeated course row {row['_id']!r}.")
                seen_rows.add(row['_id'])
                records.append(row)
        if len(records) != total:
            raise ValueError('Stevens catalog returned a different total than advertised.')
    # Course codes preserve each published group of cross-listed subjects.
    assessment = re.compile(
        r' (Qualifying|Preliminary|Comprehensive|Doctoral|Cert) Exam| Examination$| Proposal Defense$'
    )
    return [row['code'] for row in records if not assessment.search(row['name'])]
