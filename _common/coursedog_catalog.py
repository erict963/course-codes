"""Read all rows in the active catalog from a public Coursedog search."""

import json

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

PAGE_SIZE = 500
ACTIVE_COURSE = {
    'id': 'status-course',
    'condition': 'field',
    'name': 'status',
    'inputType': 'select',
    'group': 'course',
    'type': 'is',
    'value': 'Active',
    'customField': False,
}


def _expand(payload, index):
    value = payload[index]
    if isinstance(value, dict):
        return {key: _expand(payload, child) for key, child in value.items()}
    if isinstance(value, list):
        return [_expand(payload, child) for child in value]
    return value


def fetch_active_courses(
    origin: str, *course_filters: dict, use_catalog_filters: bool = False,
) -> list[dict]:
    url = f'{origin}/courses'
    with requests.Session() as session:
        response = request(session, 'GET', url)
        script = BeautifulSoup(response.text, 'html.parser').find(id='__NUXT_DATA__')
        if script is None or not script.string:
            raise ValueError(f'No catalog settings found at {url}.')
        # Nuxt stores objects and values in a flat array of references.
        payload = json.loads(script.string)
        settings = next(
            (item for item in payload if isinstance(item, dict) and 'activeCatalog' in item),
            None,
        )
        if settings is None:
            raise ValueError(f'No active catalog found at {url}.')
        date_range = payload[settings['effectiveDatesRange']]
        start = payload[date_range['effectiveStartDate']]
        end = payload[date_range['effectiveEndDate']] or start
        school = payload[settings['school']]
        endpoint = f'https://app.coursedog.com/api/v1/cm/{school}/courses/search/%24filters'
        params = {
            'catalogId': payload[settings['activeCatalog']],
            'limit': PAGE_SIZE,
            'orderBy': '_id',
            'formatDependents': 'false',
            'effectiveDatesRange': f'{start},{end}',
            'ignoreEffectiveDating': 'false',
            'ignoreTotalCount': 'false',
            'columns': 'code,subjectCode,courseNumber,name',
        }
        headers = {'Origin': origin, 'Referer': f'{origin}/', 'X-Requested-With': 'catalog'}
        filters = {
            'condition': 'AND',
            'filters': [{'condition': 'and', 'filters': [ACTIVE_COURSE, *course_filters]}],
        }
        if use_catalog_filters:
            filters['filters'] = [_expand(payload, settings['coursesFilters']), *course_filters]
        rows = []
        seen_ids = set()
        total = None
        while total is None or len(rows) < total:
            params['skip'] = len(rows)
            page = request(
                session, 'POST', endpoint, params=params, headers=headers, json=filters,
            ).json()
            if total is None:
                total = page['listLength']
            if not page['data'] or page['listLength'] != total or page['skip'] != len(rows):
                raise ValueError(f'Inconsistent catalog pagination at {url}.')
            for row in page['data']:
                if row['_id'] in seen_ids:
                    raise ValueError(f"Catalog at {url} repeated row {row['_id']!r}.")
                seen_ids.add(row['_id'])
                rows.append(row)
        if len(rows) != total:
            raise ValueError(f'Unexpected catalog row count at {url}.')
        return rows
