"""Read Case Western Reserve's General Bulletin and professional school listings."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

MEDICINE_URL = 'https://med-ed.case.edu/RegistrarCatalog/'
COURSES_URL = 'https://bulletin.case.edu/course-descriptions/'
SUBJECT_PATH = re.compile(r'/course-descriptions/[^/]+/')
SCHOOL_COURSES_PATH = re.compile(r'/[^/]+/courses/')


def fetch_bulletin_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        index = BeautifulSoup(request(session, 'GET', COURSES_URL).text, 'html.parser')
        subjects = dict.fromkeys(
            link['href'] for link in index.select('#textcontainer a[href]')
            if SUBJECT_PATH.fullmatch(link['href'])
        )
        school_listings = dict.fromkeys(
            link['href'] for link in index.select('a[href]')
            if SCHOOL_COURSES_PATH.fullmatch(link['href'])
        )
        if not subjects or not school_listings:
            raise ValueError(f'Missing course listings at {COURSES_URL}.')

        for path in subjects | school_listings:
            url = urljoin(COURSES_URL, path)
            page = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            titles = page.select('.courseblocktitle')
            if not titles:
                raise ValueError(f'No courses found at {url}.')

            for title in titles:
                label = ' '.join(title.get_text(' ', strip=True).split())
                code, separator, _ = label.partition('. ')
                if not separator:
                    raise ValueError(f'Missing course-code delimiter in {label!r} at {url}.')
                codes.append(code)

    return codes


def fetch_medicine_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        index = BeautifulSoup(request(session, 'GET', MEDICINE_URL).text, 'html.parser')
        years = [option['value'] for option in index.select('#ayear option[value]')]
        categories = [
            link['href'] for link in index.select('.navbar-nav .dropdown-menu a[href*="CourseMain"]')
            if link.get_text(strip=True) == 'All'
        ]
        if not years or not categories:
            raise ValueError(f'Missing academic years or course categories at {MEDICINE_URL}.')

        for year in years:
            year_url = urljoin(MEDICINE_URL, 'Home/saveAcademicyear')
            request(session, 'POST', year_url, data={'ayear': year})
            for category in categories:
                url = urljoin(MEDICINE_URL, category)
                index = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
                if not index.select_one(f'#ayear option[value="{year}"][selected]'):
                    raise ValueError(f'Could not select academic year {year} at {url}.')
                subjects = dict.fromkeys(
                    link['href'] for link in index.select('.table-of-contents a[href*="CourseMain"]')
                )
                if not subjects:
                    raise ValueError(f'No medical subjects found for {year} at {url}.')

                for path in subjects:
                    url = urljoin(MEDICINE_URL, path)
                    page = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
                    titles = page.select('tbody a[href*="CourseDetails"]')
                    if not titles:
                        raise ValueError(f'No medical courses found for {year} at {url}.')
                    for title in titles:
                        label = ' '.join(title.get_text(' ', strip=True).split())
                        code, separator, _ = label.partition(':')
                        if not separator:
                            raise ValueError(f'Missing course-code delimiter in {label!r} at {url}.')
                        codes.append(code)

    return codes


def fetch_codes() -> list[str]:
    return fetch_bulletin_codes() + fetch_medicine_codes()
