"""Browse Ann Arbor's public Wolverine Access catalog by initial."""
import re
from string import ascii_uppercase

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

URL = 'https://csprod.dsc.umich.edu/services/coursecatalog'
LETTER = 'DERIVED_SSS_BCC_SSR_ALPHANUM_'
SUBJECT = 'Show/Hide Courses for Subject'


def submit(session, page, action, **fields):
    form = page.select_one('form[name="win0"]')
    data = {field['name']: field.get('value', '') for field in form.select('input[type=hidden][name]')}
    # Ask PeopleSoft for a complete document, including the next form state.
    data.update(ICAJAX='0', ICAction=action, **fields)
    response = request(session, 'POST', form['action'], data=data)
    return BeautifulSoup(response.content, 'html.parser')


def eligible(subject, number, title):
    if title in {'Departmental', 'Preliminary Exam', 'Residency Interviews', 'NIH BRP Placeholder'}:
        return False
    if subject == 'LAW' and number.endswith('X') and re.search('Deg R|First Year:|Non Law', title, re.I):
        return False
    if subject == 'MATH' and title.startswith('Trnsfr '):
        return False
    return not (subject == 'FRENCH' and title.endswith(' Transfer'))


def read_courses(page, initial):
    # Some subjects have no active courses. Read the headings and rows in
    # document order because the generated course tables are nested.
    codes = []
    subject = number = None
    for link in page.find_all('a', attrs={'name': True}):
        name = link['name']
        text = link.get_text('', strip=True)
        if link.parent.get('title') == SUBJECT:
            subject = text.partition(' - ')[0]
            if not subject.startswith(initial):
                raise ValueError(f'Unexpected subject for {initial}: {text}')
        elif name.startswith('CRSE_NBR$'):
            if not subject or number:
                raise ValueError(f'Unexpected course number: {text}')
            number = text
        elif name.startswith('CRSE_TITLE$'):
            if not number:
                raise ValueError(f'Missing course number for {text}')
            if eligible(subject, number, text):
                codes.append(f'{subject} {number}')
            number = None
    if number or not codes:
        raise ValueError(f'Incomplete catalog for {initial}')
    return codes


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        home = BeautifulSoup(request(session, 'GET', URL).content, 'html.parser')
        frame = home.select_one('#ptifrmtgtframe')['src']
        page = BeautifulSoup(request(session, 'GET', frame).content, 'html.parser')
        browse = page.find('label', string='Browse Course Catalog')
        choice = page.find(id=browse['for'])
        page = submit(session, page, 'M_SR_DERIVED2_SSR_PB_CLASS_SRCH', **{choice['name']: choice['value']})
        for initial in ascii_uppercase:
            if initial != 'A':
                page = submit(session, page, LETTER + initial)
            active = page.find(id=LETTER + initial)
            if not active or 'PSPAGE' not in active.get('class', []):
                raise ValueError(f'Failed to select {initial}')
            subjects = page.find_all('span', title=SUBJECT)
            if not subjects and initial in 'XZ':
                continue
            button = page.select_one('input[value="Expand All"]')
            page = submit(session, page, button['id'])
            if not subjects or len(page.find_all('span', title=SUBJECT)) != len(subjects):
                raise ValueError(f'Missing subjects for {initial}')
            codes.extend(read_courses(page, initial))
    return codes
