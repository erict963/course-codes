import re
from itertools import count, product

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

SCHEDULE_URL = 'https://adminapps.mercer.edu/classroomsched/default.aspx?C=M'
LEVEL_NAMES = {'U': 'Undergraduate', 'G': 'Graduate'}


def form_state(page):
    return {
        field['name']: field.get('value', '')
        for field in page.select('input[type="hidden"][name^="__"]')
    }


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        schedule = BeautifulSoup(request(session, 'GET', SCHEDULE_URL).text, 'html.parser')
        terms = [option['value'] for option in schedule.select('input[name="radTerm"]:not([disabled])')]
        levels = {option['value'] for option in schedule.select('input[name="radLevel"]:not([disabled])')}
        campuses = [
            option['value'] for option in schedule.select('#campusList option[value]:not([disabled])')
            if option['value']
        ]
        if not terms or not LEVEL_NAMES.keys() <= levels or not campuses:
            raise ValueError("Mercer schedule is missing term, level or campus options")

        for term, level, campus in product(terms, LEVEL_NAMES, campuses):
            print(f'Fetching {term} / {level} / {campus}')
            filters = {
                'campusList': campus,
                'radTerm': term,
                'radLevel': level,
                'searchCourse': '',
                'searchCourseCode': '',
                'searchCourseSection': '',
                'instructorList': '',
                'deliveryMethod': '',
                'meetingDaysList': '',
                'pickStartTime': '0:00',
                'pickEndTime': '23:59',
            }
            page = BeautifulSoup(request(session, 'POST', SCHEDULE_URL, data={
                **form_state(schedule), **filters, 'Button1': 'Submit',
            }).text, 'html.parser')
            for page_number in count(1):
                grid = page.select_one('#dgCounts')
                caption = grid.find('caption') if grid else None
                level_name = LEVEL_NAMES[level]
                if caption is None or caption.get_text(strip=True) != f'Showing {level_name} Courses for {term}':
                    raise ValueError(f"Unexpected Mercer course grid for {term} / {level} / {campus}")
                current_page = grid.select_one('td[colspan] table span')
                if current_page and current_page.get_text(strip=True) != str(page_number):
                    raise ValueError(f"Mercer did not return page {page_number} for {term} / {level} / {campus}")
                for cell in grid.select('td[align="left"][nowrap], td[align="left"][style="white-space:nowrap;"]'):
                    code = ' '.join(cell.get_text().replace('.', '').split())
                    codes.append(code.rstrip(','))
                next_page = f'Page${page_number + 1}'
                if not grid.find('a', href=re.compile(rf"'dgCounts','{re.escape(next_page)}'")):
                    break
                page = BeautifulSoup(request(session, 'POST', SCHEDULE_URL, data={
                    **form_state(page), **filters,
                    '__EVENTTARGET': 'dgCounts', '__EVENTARGUMENT': next_page,
                }).text, 'html.parser')
    return codes
