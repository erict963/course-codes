"""UMD's two catalogs and Testudo, including new subjects and numbered topics."""
import re
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG = 'https://academiccatalog.umd.edu'
SCHEDULE = 'https://app.testudo.umd.edu/soc/'
EMPTY_GRAD = {'edms', 'msai', 'berc', 'enai', 'puaf', 'film', 'bois'}
CODE = re.compile(r'[A-Z]{4}[0-9]{3}[A-Z]?')
# Attendance, ungraded registration clusters, scholar registration and discussion-only groups.
EXCLUDED = {'MUSC099', 'TLPL305A', 'TLPL305B', 'TLPL305M', 'GRAD508', 'INST001'}


def subject_codes(url):
    with requests.Session() as session:
        html = request(session, 'GET', url).text
    if url.startswith(CATALOG):
        titles = re.findall(r'courseblocktitle[^>]*>\s*<strong>([^<]+)', html)
        if len(titles) != html.count('class="courseblock"'):
            raise ValueError(f'Unexpected course heading at {url}')
        codes = [title.split()[0] for title in titles]
        subject = url.rstrip('/').split('/')[-1]
        if (not codes and '/graduate/' in url and subject in EMPTY_GRAD
                and f'class="page-title">{subject.upper()} -' in html
                and '<!--end #textcontainer -->' in html):
            return []
    else:
        codes = re.findall(r'class="course-id">([^<]+)</div>', html)
        # One Testudo listing has a stray backtick after the catalog code.
        codes = ['GEOL110' if code == 'GEOL110`' else code for code in codes]
    if not codes or not all(CODE.fullmatch(code) for code in codes):
        raise ValueError(f'Missing or invalid course IDs at {url}')
    return [code for code in codes if code not in EXCLUDED]


def fetch_codes() -> list[str]:
    urls = set()
    with requests.Session() as session:
        for path in ('/undergraduate/approved-courses/', '/graduate/courses/'):
            html = request(session, 'GET', CATALOG + path).text
            subjects = set(re.findall(fr'href="({path}[^/"]+/)"', html))
            if not subjects:
                raise ValueError(f'Missing subjects at {path}')
            urls.update(CATALOG + subject for subject in subjects)

        page = BeautifulSoup(request(session, 'GET', SCHEDULE).text, 'html.parser')
        terms = [option['value'] for option in page.select('#term-id-input option[value]')]
        if not terms:
            raise ValueError('Missing Testudo terms')
        for term in terms:
            html = request(session, 'GET', SCHEDULE + term).text
            paths = set(re.findall(fr'href="({term}/[A-Z]+)"', html))
            if not paths or len(paths) != html.count('class="prefix-abbrev '):
                raise ValueError(f'Incomplete Testudo subject list for {term}')
            urls.update(SCHEDULE + path for path in paths)

    with ThreadPoolExecutor(max_workers=5) as pool:
        return [code for group in pool.map(subject_codes, sorted(urls)) for code in group]
