"""Read undergraduate and graduate course codes from ACU's Banner catalog."""

from concurrent.futures import ThreadPoolExecutor
from functools import partial
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_URL = 'https://banner.acu.edu:4445/pls/ssbprod/bwckctlg.p_disp_cat_term_date'
SUBJECTS_PER_REQUEST = 24


def fetch_term(term_url: str, term: str) -> set[str]:
    codes = set()
    with requests.Session() as session:
        search = request(session, 'POST', term_url, data={'cat_term_in': term})
        form = BeautifulSoup(search.text, 'html.parser').select_one(
            'form[action$="p_display_courses"]'
        )
        if form is None:
            raise ValueError(f'No ACU course search form for term {term}.')
        subjects = [
            option['value']
            for option in form.select('select[name=sel_subj] option[value]')
            if option['value']
        ]
        if not subjects:
            raise ValueError(f'No ACU subjects for term {term}.')

        defaults = [
            (field['name'], field.get('value', ''))
            for field in form.select('input[name]')
            if field['name'] != 'call_proc_in'
        ]
        url = urljoin(search.url, form['action'])
        for start in range(0, len(subjects), SUBJECTS_PER_REQUEST):
            batch = subjects[start:start + SUBJECTS_PER_REQUEST]
            data = defaults + [('sel_subj', subject) for subject in batch]
            results = request(session, 'POST', url, data=data)
            soup = BeautifulSoup(results.text, 'html.parser')
            links = soup.select('td.nttitle a[href*="p_disp_course_detail?"]')
            if not links:
                raise ValueError(f'No ACU catalog results for term {term}, subjects {batch}.')
            for link in links:
                query = parse_qs(urlsplit(link['href']).query)
                codes.add(f"{query['subj_code_in'][0]} {query['crse_numb_in'][0]}")

    return codes


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        page = request(session, 'GET', CATALOG_URL)
    catalog = BeautifulSoup(page.text, 'html.parser')
    term_form = catalog.select_one('form[action$="p_disp_cat_term_date"]')
    if term_form is None:
        raise ValueError('No term selection form found in the ACU catalog.')
    terms = [
        option['value']
        for option in term_form.select('select[name=cat_term_in] option[value]')
        if option['value'].isdigit()
    ]
    if not terms:
        raise ValueError('No terms found in the ACU catalog.')

    term_url = urljoin(page.url, term_form['action'])
    codes = set()
    with ThreadPoolExecutor(max_workers=4) as workers:
        for term_codes in workers.map(partial(fetch_term, term_url), terms):
            codes.update(term_codes)
    return sorted(codes)
