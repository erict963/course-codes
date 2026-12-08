"""Read CSU's General Catalog and its professional veterinary curriculum map."""

from io import BytesIO
import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from _common.scraper_http import request

COURSES_URL = 'https://catalog.colostate.edu/general-catalog/courses-az/'
SUBJECT_PATH = re.compile(r'/general-catalog/courses-az/[^/]+/')
DVM_CURRICULUM_URL = 'https://vetmedbiosci.colostate.edu/dvm/wp-content/uploads/sites/6/2019/06/dvm-curriculum.pdf'
DVM_COURSE = re.compile(r'\bVM[ \t]*(\d{3}(?:[ \t]?[A-Z])?)\b')


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        index = BeautifulSoup(request(session, 'GET', COURSES_URL).text, 'html.parser')
        subjects = dict.fromkeys(
            link['href'] for link in index.select('#textcontainer a[href]')
            if SUBJECT_PATH.fullmatch(link['href'])
        )
        if not subjects:
            raise ValueError(f'No course subjects found at {COURSES_URL}.')

        for path in subjects:
            url = urljoin(COURSES_URL, path)
            catalog = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            titles = catalog.select('.courseblocktitle strong')
            content = catalog.select_one('#textcontainer')
            if not titles and (
                content is None or 'no approved courses yet' not in content.get_text(' ', strip=True)
            ):
                raise ValueError(f'No courses found at {url}.')
            for title in titles:
                parts = re.split(r'\s{2,}', title.get_text(strip=True), maxsplit=1)
                if len(parts) != 2:
                    raise ValueError(f'Missing course-code delimiter in {title.get_text()!r} at {url}.')
                codes.append(' '.join(parts[0].split()))

        # CSU registers and transcribes the Fairbanks 2+2 program under VM codes.
        response = request(session, 'GET', DVM_CURRICULUM_URL)
        pages = PdfReader(BytesIO(response.content)).pages
        dvm_codes = [
            f'VM {"".join(number.split())}'
            for page in pages
            for number in DVM_COURSE.findall(page.extract_text(extraction_mode='layout'))
        ]
        if not dvm_codes:
            raise ValueError(f'No veterinary medicine courses found at {DVM_CURRICULUM_URL}.')
        codes.extend(dvm_codes)

    return codes
