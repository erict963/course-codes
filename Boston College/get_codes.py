import requests

from _common.scraper_http import request

CATALOG_API = 'https://bcweb.bc.edu/aem/'


def fetch_payload(session, filename):
    url = f'{CATALOG_API}{filename}.json'
    response = request(session, 'GET', url).json()
    if response.get('code') != 200 or not response.get('payload'):
        raise ValueError(f'Expected a nonempty catalog payload from {url}')
    return response['payload']


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        terms = fetch_payload(session, 'terms').values()
        for term in terms:
            season = term[4:].lower()
            courses = fetch_payload(session, f'courses{season}')
            if any(course['term'] != term for course in courses):
                raise ValueError(f'Catalog feed for {season} does not match {term}')
            # The rendered course ID includes the section suffix.
            codes.extend(f"{course['dept_code']} {course['crs_number']}" for course in courses)
    return codes
