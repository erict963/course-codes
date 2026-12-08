"""Read the Mines undergraduate and graduate course index and current addendum."""

from io import BytesIO
import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from _common.scraper_http import request

CATALOG_URL = 'https://catalog.mines.edu/'
MECHANICAL_PROGRAM = 'undergraduate/academics/degrees/bsinmechanicalengineering/'
SUBJECT_PATH = re.compile(r'/coursesaz/[^/]+/')
COURSE_CODE = re.compile(r'([A-Z]+)\s*([0-9][A-Z0-9]*(?:/[0-9][A-Z0-9]*)*)')
ADDENDUM_SECTION = re.compile(r'^([A-Za-z ]+):\s*$')
ADDENDUM_COURSE = re.compile(r'^([A-Z]+\s*[0-9][A-Z0-9/]*):\s+\S')


def format_codes(identifier: str) -> list[str]:
    if identifier == 'BIOLADD':
        return ['BIOLADD SPECIAL TOPICS']
    match = COURSE_CODE.fullmatch(identifier)
    if not match:
        raise ValueError(f'Unexpected Mines course identifier {identifier!r}.')
    subject, numbers = match.groups()
    return [f'{subject} {number}' for number in numbers.split('/')]


def apply_addendum(session: requests.Session, edition: str, codes: set[str]) -> None:
    url = urljoin(CATALOG_URL, 'catalogaddendum/')
    soup = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
    if soup.select_one('#textcontainer') is None:
        raise ValueError(f'No catalog addendum content found at {url}.')
    for link in soup.select('#textcontainer a[href]'):
        if ' '.join(link.stripped_strings).strip().upper() == f'{edition} CATALOG ADDENDUM':
            break
    else:
        return

    pdf_url = urljoin(url, link['href'])
    response = request(session, 'GET', pdf_url, headers={'User-Agent': 'course-codes/1.0', 'Accept': 'application/pdf'})
    pages = PdfReader(BytesIO(response.content)).pages
    section = ''
    found_codes = False
    for page in pages:
        for text in page.extract_text().splitlines():
            line = text.strip()
            heading = ADDENDUM_SECTION.fullmatch(line)
            if heading:
                section = heading[1]
            course = ADDENDUM_COURSE.match(line)
            if course and section in {'New Courses', 'Course Changes', 'Course Deactivations'}:
                found_codes = True
                identifiers = format_codes(course[1])
                if section == 'Course Deactivations':
                    codes.difference_update(identifiers)
                else:
                    codes.update(identifiers)
    if not found_codes:
        raise ValueError(f'No course entries found in the Mines catalog addendum at {pdf_url}.')


def fetch_codes() -> list[str]:
    codes = set()
    with requests.Session() as session:
        index_url = urljoin(CATALOG_URL, 'coursesaz/')
        index = BeautifulSoup(request(session, 'GET', index_url).text, 'html.parser')
        edition = index.select_one('#edition-alt span')
        subjects = dict.fromkeys(
            link['href'] for link in index.select('#textcontainer a[href]')
            if SUBJECT_PATH.fullmatch(link['href'])
        )
        if edition is None or not subjects:
            raise ValueError(f'No catalog edition or course subjects found at {index_url}.')

        for path in subjects:
            url = urljoin(index_url, path)
            catalog = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            titles = catalog.select('.courseblocktitle')
            if not titles:
                raise ValueError(f'No courses found at {url}.')
            for title in titles:
                identifier, separator, _ = title.get_text(' ', strip=True).partition('.')
                if not separator:
                    raise ValueError(f'Missing course-code delimiter in {title.get_text()!r} at {url}.')
                codes.update(format_codes(' '.join(identifier.split())))

        # The mechanical engineering curriculum serves the Guam program and
        # lists some additive manufacturing electives outside the A-Z index.
        program_url = urljoin(CATALOG_URL, MECHANICAL_PROGRAM)
        program = BeautifulSoup(request(session, 'GET', program_url).text, 'html.parser')
        program_codes = {
            link.get_text(' ', strip=True) for link in program.select('a[href^="/search/?P="]')
            if link.get_text(' ', strip=True).startswith(('AMFG', 'MEGN'))
        }
        if not program_codes:
            raise ValueError(f'No mechanical or additive manufacturing courses found at {program_url}.')
        for identifier in program_codes:
            codes.update(format_codes(identifier))

        apply_addendum(session, edition.get_text(strip=True), codes)

    return sorted(codes)
