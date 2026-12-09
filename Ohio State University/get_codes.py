from itertools import product

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request


def fetch_codes() -> list[str]:
    s = requests.Session()
    s.headers.update({
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
        'Accept-Language': 'en-US,en;q=0.9',
    })

    r = request(s, 'GET', 'https://courses.erppub.osu.edu/psc/ps/EMPLOYEE/PUB/c/COMMUNITY_ACCESS.OSR_CAT_SRCH.GBL')
    soup = BeautifulSoup(r.text, 'html.parser')
    courses = soup.find('div', {'id': 'win0divOSR_CAT_SRCH_WK_DESCR'}).find_all('option')
    courses = [c.get('value') for c in courses if c.get('value')]
    campuses = soup.find('div', {'id': 'win0divOSR_CAT_SRCH_WK_CAMPUS'}).find_all('option')
    campuses = [c.get('value') for c in campuses if c.get('value')]

    inputs = soup.find_all('input', {'type': 'hidden'})
    payload = {i.get('name'): i.get('value') for i in inputs}

    ret = []
    for i, (course, campus) in enumerate(product(courses, campuses)):
        print(f'Processing {i+1}/{len(courses)*len(campuses)}: {course} @ {campus}')
        r = request(s, 'POST', 'https://courses.erppub.osu.edu/psc/ps/EMPLOYEE/PUB/c/COMMUNITY_ACCESS.OSR_CAT_SRCH.GBL', data={
            **payload,
            'OSR_CAT_SRCH_WK_DESCR': course,
            'OSR_CAT_SRCH_WK_CAMPUS': campus,
            'OSR_CAT_SRCH_WK_INSTITUTION': 'OSUSI',
            'ICAction': 'OSR_CAT_SRCH_WK_BUTTON1',
        })

        soup = BeautifulSoup(r.text, 'html.parser')
        spans = soup.find_all('span', class_='PSQRYTITLE')
        spans = [s.text for s in spans if s.text != 'Catalog Search Results' and s.text != 'Search Criteria']
        print(f'Found {len(spans)} matches for course {course}')
        ret.extend(spans)

    return [title.split(' - ')[0] for title in ret]
