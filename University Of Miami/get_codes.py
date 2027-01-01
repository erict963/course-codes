"""University of Miami Bulletin and reviewed UContinue offerings."""
import re
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup

from _common.destiny_catalog import fetch_noncredit
from _common.scraper_http import request

ORIGIN = 'https://bulletin.miami.edu'
NONCOURSES = re.compile(
    r'continuous registration|transfer credits?\b|research in residence|'
    r'placeholder|law semester exchange|graduate business exchange program', re.I,
)

# Profile review: writing/research, exam preparation, clinical training,
# coding exercises, digital portfolios and project-based instruction.
PROFESSIONAL = {
    'PLG 105', 'PLG 306', 'PLG 115', 'PLG 116', 'PLG 606', 'PLG 608',
    'PLG 609', 'PLG 610', 'PLG 612', 'PLG 619', 'PCP 650', 'PMC 500',
    'PMC 550', 'PMC 560', 'PMC 620', 'MBC 300', 'HCA 301', 'HCA 401',
    'AIF 300', 'AIF 400', 'CTT 420', 'CTT 430',
}
# Osher mixes recreational events with courses assigning work outside class.
OSHER = {
    'OSH 911': 'Adobe Photoshop',  # practice files for home
    'OSH 465': 'Spanish Advanced',  # written exercises
    'OSH C05': 'Personal Essay',  # draft feedback
}


def select_course(code, title, description):
    if code in PROFESSIONAL or (code in OSHER and title.startswith(OSHER[code])):
        return code
    return None


def subject_codes(path):
    with requests.Session() as session:
        html = request(session, 'GET', ORIGIN + path).content.decode('utf-8')
    blocks = re.findall(r'courseblocktitle"><strong>(.*?)</strong></p>(.*?)</div>', html, re.S)
    if not blocks or len(blocks) != html.count('class="courseblock"'):
        raise ValueError(f'Unexpected course blocks at {path}')
    codes = []
    for heading, details in blocks:
        if NONCOURSES.search(heading) or 'transfer credit only' in details.lower():
            continue
        match = re.match(r'([A-Z]+)\s+([A-Z0-9]+)\. ', heading)
        if not match:
            raise ValueError(f'Unexpected course heading: {heading}')
        codes.append(f'{match[1]} {match[2]}')
    return codes


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        page = BeautifulSoup(request(session, 'GET', ORIGIN + '/courses-az/').content, 'html.parser')
    # The sidebar also has a stale CST link (404), absent from the course index.
    paths = {a['href'] for a in page.select('#textcontainer a[href^="/courses-az/"][href$="/"]')}
    if not paths:
        raise ValueError('Missing Miami course index')
    with ThreadPoolExecutor(max_workers=5) as pool:
        codes = [code for group in pool.map(subject_codes, sorted(paths)) for code in group]
    codes.extend(fetch_noncredit('https://ucontinue.miami.edu', select_course))
    return codes
