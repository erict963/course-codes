import re
from io import BytesIO
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from _common.scraper_http import request

DIRECTORY_URL = 'https://catalog.nyit.edu/courses/'
ANATOMY_URL = 'https://catalog.nyit.edu/medicine/academics/integrative_anatomy/curriculum/'
VANCOUVER_URL = 'https://vancouver.nyit.edu/academics/program-information/'
NON_INSTRUCTIONAL_CODES = {'ARCH ABRDG', 'BLFA BILLN1', 'BLSP BILLN2', 'NURS RNLC'}
TERM_HEADING = re.compile(r'(Fall|Spring|Summer) [0-9]{4}')
GUIDE_COURSE_ROW = re.compile(r'^[ \t]*([A-Z]{2,5}[ \t]+[0-9]{3}[A-Z]?)[ \t]+\S', re.MULTILINE)


def fetch_codes() -> list[str]:
    def get_page(url):
        return BeautifulSoup(request(session, 'GET', url).text, 'html.parser')

    with requests.Session() as session:
        index = get_page(DIRECTORY_URL)
        subjects = sorted({
            urljoin(DIRECTORY_URL, link['href'])
            for link in index.select('a[href^="/courses/?cs="][href*="&cal="]')
        })
        if not subjects:
            raise ValueError(f'No course subjects found at {DIRECTORY_URL}')

        codes = []
        for url in subjects:
            entries = get_page(url).select('td[nowrap] a.viewCourseInfo[data-course]')
            if not entries:
                raise ValueError(f'No course listings found at {url}')
            codes.extend(' '.join(entry.get_text().split()) for entry in entries)

        anatomy = get_page(ANATOMY_URL)
        anatomy_codes = anatomy.select('a.classcode')
        if not anatomy_codes:
            raise ValueError(f'No integrative anatomy courses found at {ANATOMY_URL}')
        codes.extend(' '.join(entry.get_text().split()) for entry in anatomy_codes)

        vancouver = get_page(VANCOUVER_URL)
        guides = sorted({
            urljoin(VANCOUVER_URL, link['href'])
            for heading in vancouver.select('h2')
            if TERM_HEADING.fullmatch(heading.get_text(strip=True))
            for link in heading.parent.select('ul a[href$=".pdf"]')
        })
        if not guides:
            raise ValueError(f'No Vancouver program guides found at {VANCOUVER_URL}')
        for url in guides:
            response = request(session, 'GET', url)
            pdf = PdfReader(BytesIO(response.content))
            guide_text = '\n'.join(page.extract_text() for page in pdf.pages)
            guide_codes = GUIDE_COURSE_ROW.findall(guide_text)
            if not guide_codes:
                raise ValueError(f'No course rows found in Vancouver program guide {url}')
            codes.extend(' '.join(code.split()) for code in guide_codes)

    return [code for code in codes if code not in NON_INSTRUCTIONAL_CODES]
