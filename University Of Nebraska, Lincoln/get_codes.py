"""Nebraska undergraduate, graduate/professional and law catalogs."""
import re
from concurrent.futures import ThreadPoolExecutor
from html import unescape

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

ORIGIN = 'https://catalog.unl.edu'
HEADING = re.compile(
    r'class="cb_subject_code">([^<]+)</span><span class="cb_course_number">([^<]+)</span>'
)
CROSSLIST = re.compile(r'class="crosslistings nobubble">(.*?)</span>', re.S)

# Standalone assessments, attendance and records tracking work done elsewhere.
EXCLUDED = {
    'ACTS 95', 'BIOS 99', 'BSAD 50A', 'BSAD 60', 'BSAD 70', 'BSAD 71',
    'BSAD 72', 'BSAD 76', 'BSAD 98', 'CRIM 499', 'FINA 97', 'GRBA 98',
    'GRBA 99', 'JOMC 98', 'MUSR 68', 'MUSR 69', 'UHON 99H',
}


def course_codes(path):
    with requests.Session() as session:
        html = request(session, 'GET', ORIGIN + path).content.decode('utf-8')
    headings = HEADING.findall(html)
    if not headings or len(headings) != html.count('class="courseblock"'):
        raise ValueError(f'Unexpected course headings at {path}')
    codes = [f'{subject} {number}' for subject, number in headings]
    # Only the explicit cross-listing field, never prerequisite links.
    for listing in CROSSLIST.findall(html):
        for code in re.findall(r'title="([^"]+)"', listing):
            codes.append(' '.join(unescape(code).split()))
    return codes


def scott_campus_codes():
    # UNL Engineering uses the Omaha numbering system at Scott Campus.
    origin = 'https://catalog.unomaha.edu'
    subjects = {'AREN', 'CHME', 'CIVE', 'CONE', 'CNST', 'ECEN', 'ENGR', 'ENVE', 'MECH'}
    codes = []
    with requests.Session() as session:
        for level in ('undergraduate', 'graduate'):
            index = f'/{level}/coursesaz/'
            page = BeautifulSoup(request(session, 'GET', origin + index).content, 'html.parser')
            links = {}
            for link in page.select(f'a[href^="{index}"]'):
                match = re.search(r'\(([A-Z]+)\)$', link.get_text(strip=True))
                if match and match[1] in subjects:
                    links[match[1]] = link['href']
            if links.keys() != subjects:
                raise ValueError(f'Missing Scott Campus engineering subjects at {index}')
            for subject, path in links.items():
                page = BeautifulSoup(request(session, 'GET', origin + path).content, 'html.parser')
                headings = page.select('.courseblocktitle')
                if not headings:
                    raise ValueError(f'Missing engineering courses at {path}')
                for heading in headings:
                    prefix, number, _ = heading.get_text(strip=True).split(maxsplit=2)
                    if prefix != subject:
                        raise ValueError(f'Unexpected subject in {heading}')
                    codes.append(f'{prefix} {number}')
    return codes


def fetch_codes() -> list[str]:
    paths = {'/law/courses/'}
    with requests.Session() as session:
        for level in ('undergraduate', 'graduate-professional'):
            index = f'/{level}/courses/'
            html = request(session, 'GET', ORIGIN + index).text
            subjects = set(re.findall(fr'href="({index}[^/"]+/)"', html))
            if not subjects:
                raise ValueError(f'No subjects at {index}')
            paths.update(subjects)
    with ThreadPoolExecutor(max_workers=5) as pool:
        codes = [code for group in pool.map(course_codes, sorted(paths)) for code in group]
    return [code for code in codes if code not in EXCLUDED] + scott_campus_codes()
