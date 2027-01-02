"""Read all publicly listed terms from ASU's course catalog search."""

import requests

from _common.scraper_http import request

SEARCH_URL = 'https://eadvs-cscc-catalog-api.apps.asu.edu/catalog-microservices/api/v1/search'


def fetch_codes() -> list[str]:
    codes = set()
    with requests.Session() as session:
        # ASU's public catalog sends this value for signed-out searches.
        session.headers['Authorization'] = 'Bearer null'
        options = request(session, 'GET', f'{SEARCH_URL}/terms').json()
        terms = dict.fromkeys(
            entry['value']
            for group in ('currentTerm', 'fullList', 'futureList')
            for entry in options[group]
        )
        if not terms:
            raise ValueError('ASU did not list any course catalog terms.')

        for term in terms:
            courses = request(
                session, 'GET', f'{SEARCH_URL}/courses',
                params={'refine': 'Y', 'campusOrOnlineSelection': 'A', 'term': term},
            ).json()
            if not isinstance(courses, list) or not courses:
                raise ValueError(f'No ASU course catalog rows for term {term}.')
            for course in courses:
                subject = course['SUBJECT'].strip()
                number = course['CATALOGNBR'].strip()
                if not subject or not number:
                    raise ValueError(f'Incomplete ASU course identifier for term {term}.')
                codes.add(f'{subject} {number}')

    return sorted(codes)
