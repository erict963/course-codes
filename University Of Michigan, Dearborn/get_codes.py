"""UM-Dearborn undergraduate and graduate Courses A-Z."""
import re
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG = 'https://catalog.umd.umich.edu'
HEADING = re.compile(r'([A-Z]+)\s+([0-9]+[A-Z]*)\s+')


def subject_codes(path):
    with requests.Session() as session:
        page = BeautifulSoup(request(session, 'GET', CATALOG + path).content, 'html.parser')
    blocks = page.select('.courseblock')
    if not blocks:
        raise ValueError(f'No courses at {path}')
    codes = []
    for block in blocks:
        heading = block.select_one('.courseblocktitle').get_text(strip=True)
        match = HEADING.match(heading)
        if not match:
            raise ValueError(f'Unexpected heading at {path}: {heading}')
        code = f'{match[1]} {match[2]}'
        if code == 'BA 305' and 'College to Career Coaching' in heading:
            continue
        # CIS and ISE 798 require a presentation. ECE and ME grade attendance.
        if code in {'ECE 798', 'ME 798'} and 'at least two research seminars' in block.get_text():
            continue
        codes.append(code)
    return codes


def fetch_codes() -> list[str]:
    paths = set()
    with requests.Session() as session:
        index = request(session, 'GET', CATALOG + '/').text
        for level in ('undergraduate', 'graduate'):
            subjects = set(re.findall(fr'href="(/{level}/coursesaz/[^/"]+/)"', index))
            if not subjects:
                raise ValueError(f'Missing {level} subject index')
            paths.update(subjects)
    with ThreadPoolExecutor(max_workers=5) as pool:
        return [code for group in pool.map(subject_codes, sorted(paths)) for code in group]
