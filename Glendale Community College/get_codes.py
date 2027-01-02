"""Read Glendale’s public catalog and district schedule."""

import requests
from bs4 import BeautifulSoup

from _common.coursedog_catalog import fetch_active_courses
from _common.scraper_http import request

CATALOG_ORIGIN = 'https://gccaz.catalog.maricopa.edu'
SCHEDULE_URL = 'https://classes.sis.maricopa.edu/'
GLENDALE_CREDIT = {
    'id': 'career-course',
    'condition': 'field',
    'name': 'career',
    'inputType': 'careerSelect',
    'group': 'course',
    'type': 'is',
    'value': 'Credit (GCC02)',
    'customField': False,
}
CATALOG_VISIBLE = {
    'id': 'SFoRz-course',
    'condition': 'field',
    'name': 'SFoRz',
    'inputType': 'boolean',
    'group': 'course',
    'type': 'is',
    'value': False,
    'customField': True,
}


def fetch_codes() -> list[str]:
    rows = fetch_active_courses(CATALOG_ORIGIN, GLENDALE_CREDIT, CATALOG_VISIBLE)
    return [row['code'] for row in rows] + fetch_scheduled_codes()


def fetch_scheduled_codes() -> list[str]:
    codes = []
    # Glendale’s public schedule adds sections missing from the catalog,
    # including North Campus and the district’s noncredit listings.
    base_params = {'institutions[]': 'GCC02', 'all_classes': 'true'}
    with requests.Session() as session:
        response = request(session, 'GET', SCHEDULE_URL, params=base_params)
        form = BeautifulSoup(response.text, 'html.parser')
        terms = [option['value'] for option in form.select('select#terms option[value]')]
        modes = [option['value'] for option in form.select('input[name="mode[]"][value]')]
        if not terms or not modes:
            raise ValueError('Glendale schedule is missing terms or delivery modes.')
        # Large unfiltered searches return no rows. The delivery options
        # partition credit sections, while noncredit fits in one request.
        searches = [{'credit_career': 'B', 'mode[]': mode} for mode in modes]
        searches.append({'credit_career': 'NC'})
        for term in terms:
            for search in searches:
                params = {**base_params, 'terms[]': term, **search}
                response = request(session, 'GET', SCHEDULE_URL, params=params)
                page = BeautifulSoup(response.text, 'html.parser')
                courses = page.select('.course > h3')
                if not courses and 'No classes found matching your search criteria.' not in page.get_text():
                    raise ValueError(f'Missing Glendale schedule results at {response.url}.')
                for course in courses:
                    label = course.get_text(' ', strip=True)
                    code, separator, _ = label.partition(':')
                    if not separator:
                        raise ValueError(f'Missing course identifier in {label!r}.')
                    # Schedule headings may append the section type to the code.
                    codes.append(code.removesuffix(' Lab'))
    return codes
