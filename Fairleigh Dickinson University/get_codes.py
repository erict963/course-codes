"""Read Fairleigh Dickinson's public Self-Service course catalog."""

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_URL = 'https://selfservice.fdu.edu/Student/Courses'
PAGE_SIZE = 250


def fetch_codes() -> list[str]:
    courses = {}
    page_number = 1
    with requests.Session() as session:
        landing = request(session, 'GET', CATALOG_URL)
        html = BeautifulSoup(landing.text, 'html.parser')
        token = html.select_one('input[name="__RequestVerificationToken"]')
        if token is None or not token.get('value'):
            raise ValueError('Fairleigh Dickinson catalog request token is missing.')
        headers = {
            '__RequestVerificationToken': token['value'],
            '__IsGuestUser': 'true',
            'X-Requested-With': 'XMLHttpRequest',
        }

        while True:
            result = request(
                session,
                'POST',
                f'{CATALOG_URL}/PostSearchCriteria',
                headers=headers,
                json={
                    'pageNumber': page_number,
                    'quantityPerPage': PAGE_SIZE,
                    'searchResultsView': 'CatalogListing',
                },
            ).json()
            if result['ErrorMessage'] or result['CurrentPageIndex'] != page_number:
                raise ValueError(f'Unexpected Fairleigh Dickinson catalog response for page {page_number}.')
            rows = result['CourseFullModels']
            if not rows:
                raise ValueError(f'No Fairleigh Dickinson courses listed for page {page_number}.')
            for row in rows:
                course_id = row['Id']
                if course_id in courses:
                    raise ValueError(f'Fairleigh Dickinson catalog repeated course record {course_id}.')
                subject, number = row['SubjectCode'].strip(), row['Number'].strip()
                if not subject or not number:
                    raise ValueError(f'Missing subject or course number in Fairleigh Dickinson record {course_id}.')
                courses[course_id] = f'{subject} {number}'

            if page_number == result['TotalPages']:
                if len(courses) != result['TotalItems']:
                    raise ValueError('Fairleigh Dickinson catalog returned an incomplete course listing.')
                return list(courses.values())
            page_number += 1
