"""Read the university course index and the law school's course supplement."""

from io import BytesIO
import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from _common.scraper_http import request

CATALOG_URL = 'https://catalog.gmu.edu/courses/'
LAW_CATALOG_URL = 'https://www.law.gmu.edu/academics/catalog/'
LAW_SCHEDULE_URL = 'https://www.law.gmu.edu/academics/schedule/'
LAW_COURSE_HEADING = re.compile(r'^LAW\s+(\d{3}[A-Z]?)(?:-\w+)?\s*:', re.I | re.M)
KOREA_LAW_COURSE = re.compile(r'^\d{5}\s+(?:C/L with \d{5}\s+)?(\d{3}[A-Z]?)\s+\w+', re.M)


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        response = request(session, 'GET', CATALOG_URL)
        catalog = BeautifulSoup(response.text, 'html.parser')
        subjects = catalog.select('#textcontainer a[href^="/courses/"]')
        if not subjects:
            raise ValueError(f'No subjects found at {CATALOG_URL}.')

        for subject in subjects:
            url = urljoin(CATALOG_URL, subject['href'])
            response = request(session, 'GET', url)
            page = BeautifulSoup(response.text, 'html.parser')
            headings = page.select('#coursescontainer .courseblocktitle .cb_code')
            if not headings:
                raise ValueError(f'No course codes found at {url}.')
            codes.extend(' '.join(heading.get_text(strip=True).removesuffix(':').split())
                         for heading in headings)

        # The Korea LLM schedules contain course numbers absent from the central catalog.
        for index_url, link_label, number_pattern in (
            (LAW_CATALOG_URL, 'New JD Course Offerings', LAW_COURSE_HEADING),
            (LAW_SCHEDULE_URL, 'LLM Flex Mason Korea Course Schedule', KOREA_LAW_COURSE),
        ):
            response = request(session, 'GET', index_url)
            index = BeautifulSoup(response.text, 'html.parser')
            supplements = [
                link['href'] for link in index.select('a[href]')
                if link.get_text(' ', strip=True).startswith(link_label)
            ]
            if not supplements:
                raise ValueError(f'No {link_label} link found at {index_url}.')

            for path in supplements:
                url = urljoin(index_url, path)
                response = request(session, 'GET', url)
                pdf = PdfReader(BytesIO(response.content))
                numbers = [
                    number for page in pdf.pages
                    for number in number_pattern.findall(page.extract_text())
                ]
                if not numbers:
                    raise ValueError(f'No law course codes found at {url}.')
                codes.extend(f'LAW {number.upper()}' for number in numbers)

    return codes
