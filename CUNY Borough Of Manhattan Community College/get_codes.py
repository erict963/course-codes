"""Read BMCC's published course search through its public Coursedog API."""

import json

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_ORIGIN = 'https://bmcc.catalog.cuny.edu'
API_ORIGIN = 'https://app.coursedog.com'
PAGE_SIZE = 250
COURSE_FILTERS = {
    'condition': 'AND',
    'filters': [{
        'condition': 'and',
        'filters': [
            {
                'id': 'status-course',
                'condition': 'field',
                'name': 'status',
                'inputType': 'select',
                'group': 'course',
                'type': 'is',
                'value': 'Active',
                'customField': False,
            },
            {
                'id': 'catalogPrint-course',
                'condition': 'field',
                'name': 'catalogPrint',
                'inputType': 'boolean',
                'group': 'course',
                'type': 'is',
                'value': True,
                'customField': False,
            },
        ],
    }],
}


def fetch_codes() -> list[str]:
    codes = []
    seen_rows = set()
    with requests.Session() as session:
        response = request(session, 'GET', CATALOG_ORIGIN + '/courses')
        script = BeautifulSoup(response.text, 'html.parser').find(id='__NUXT_DATA__')
        if script is None or not script.string:
            raise ValueError('BMCC course search did not publish its catalog settings.')
        # Nuxt stores structured objects and values in a flat array of references.
        payload = json.loads(script.string)
        settings = next(
            (item for item in payload if isinstance(item, dict) and 'activeCatalog' in item),
            None,
        )
        if settings is None:
            raise ValueError('BMCC course search did not identify its active catalog.')
        date_range = payload[settings['effectiveDatesRange']]
        start = payload[date_range['effectiveStartDate']]
        end = payload[date_range['effectiveEndDate']] or start
        school_id = payload[settings['school']]
        url = f'{API_ORIGIN}/api/v1/cm/{school_id}/courses/search/%24filters'
        params = {
            'catalogId': payload[settings['activeCatalog']],
            'limit': PAGE_SIZE,
            'orderBy': '_id',
            'formatDependents': 'false',
            'effectiveDatesRange': f'{start},{end}',
            'ignoreEffectiveDating': 'false',
            'ignoreTotalCount': 'false',
            'columns': 'code,subjectCode,courseNumber',
        }
        headers = {
            'Origin': CATALOG_ORIGIN,
            'Referer': CATALOG_ORIGIN + '/',
            'X-Requested-With': 'catalog',
        }

        total = None
        while total is None or len(codes) < total:
            params['skip'] = len(codes)
            page = request(
                session, 'POST', url, params=params, json=COURSE_FILTERS, headers=headers,
            ).json()
            rows = page['data']
            if total is None:
                total = page['listLength']
            if not rows or page['listLength'] != total or page['skip'] != len(codes):
                raise ValueError('BMCC catalog pagination returned inconsistent results.')
            for row in rows:
                if row['_id'] in seen_rows:
                    raise ValueError(f"BMCC catalog repeated course row {row['_id']!r}.")
                seen_rows.add(row['_id'])
                codes.append(f"{row['subjectCode']} {row['courseNumber']}")
        if len(codes) != total:
            raise ValueError('BMCC catalog returned a different total than advertised.')
    return codes
