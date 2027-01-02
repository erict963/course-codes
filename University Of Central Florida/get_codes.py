"""UCF undergraduate and graduate Kuali catalogs, addenda and online training."""

import re

import requests

from _common.ed2go_catalog import fetch_ed2go_codes
from _common.scraper_http import request

API = 'https://ucf.kuali.co/api/v1/catalog'
FUNDAMENTALS = 'https://www.ed2go.com/ucf/SearchResults.aspx?Sort=Relevance'
CAREER = 'https://ed2go.ce.ucf.edu/training-programs/?PAGE_SIZE=50'


def academic(session, level):
    home = request(session, 'GET', f'https://www.ucf.edu/catalog/{level}/')
    match = re.search(r'window\.catalogId\s*=\s*"([a-f0-9]+)"', home.text)
    if not match:
        raise ValueError(f'Missing UCF {level} catalog ID')
    catalog = match[1]
    rows = request(session, 'GET', f'{API}/courses/{catalog}', params={'q': ''}).json()
    if not rows:
        raise ValueError(f'Empty UCF {level} catalog')
    titles = {row['__catalogCourseId'].strip(): row['title'] for row in rows}
    for entry in request(session, 'GET', f'{API}/addenda/{catalog}').json():
        if entry['itemType'] != 'courses':
            continue
        code, sep, title = entry['title'].partition(' - ')
        if not sep:
            raise ValueError(f'Unexpected UCF addendum: {entry["title"]}')
        if entry['type'] == 'removed':
            titles.pop(code, None)
        else:
            titles[code] = title

    codes = set()
    for code, title in titles.items():
        # The CS foundation test and music comprehensive exam have no instruction.
        if (code, title) in {('COT3960', 'Foundation Exam'), ('MUS6960', 'Comprehensive Exam')}:
            continue
        match = re.fullmatch(r'([A-Z]+)\s*(\d[\dA-Z.]*)', code.upper())
        if not match:
            raise ValueError(f'Unexpected UCF course number: {code}')
        codes.add(f'{match[1]} {match[2]}')
    print(f'{level}: {len(rows)} records, {len(codes)} codes', flush=True)
    return codes


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        codes = academic(session, 'undergraduate') | academic(session, 'graduate')
    return sorted(codes | fetch_ed2go_codes(FUNDAMENTALS, CAREER))
