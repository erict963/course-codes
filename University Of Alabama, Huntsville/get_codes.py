"""Read UAH's current Kuali catalog and individual Enrole course profiles."""

import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from _common.noncredit import instructional, titled_code
from _common.scraper_http import request

CATALOG = 'https://uah.kualibuild.com/api/v1/catalog'
LIBRARY = 'https://www.enrole.com/uah/jsp/index.jsp'
PRACTICE = re.compile(
    r'guided labs|interactive labs|digital course materials|practice using STL containers|'
    r'hands-on (?:cases|experience creating invoices)|coding projects|'
    r'activities and lecture|recorded lectures|practice exams?', re.I,
)


# Preserve the distinguishing topic when the full title exceeds the trie limit.
SHORT_TITLES = {
    'Cultivating Connection: Exploring Mindful Communication Techniques': 'Mindful Communication Techniques',
    'Emotional Intelligence: Cultivating Holistic Development and Leadership from Within': 'Emotional Intelligence and Leadership',
    'Emotional Intelligence: Cultivating Mindful Communication Techniques': 'Mindful Communication Techniques',
    'Earned Value Management Analysis and Reporting': 'Earned Value Analysis and Reporting',
    'Federal Acquisition Concepts and Contract Types': 'Federal Acquisition and Contract Types',
    'MS Office Excel 365 Formulas and Functions': 'Excel 365 Formulas and Functions',
    'Project Scope, Cost, and Schedule Management': 'Project Scope, Cost and Scheduling',
    'Project Team Management and Tactical Leadership': 'Project Teams and Tactical Leadership',
    'Simulating Aircraft Motion in Six Degrees of Freedom': 'Aircraft Motion Simulation',
    'Systems Modeling Language (SysML) for Government Engineers': 'SysML for Government Engineers',
    'Systems Thinking: Problem-Solving Tools and Techniques': 'Systems Thinking: Problem Solving',
    'Simulation Verification, Validation, and Accreditation': 'Simulation Verification and Validation',
}


def academic_codes(session):
    catalog_id = request(session, 'GET', CATALOG + '/public/catalogs/current').json()['_id']
    courses = request(session, 'GET', f'{CATALOG}/courses/{catalog_id}', params={'q': ''}).json()
    if not courses:
        raise ValueError('Missing UAH courses')
    codes = {row['__catalogCourseId'] for row in courses}
    for entry in request(session, 'GET', f'{CATALOG}/addenda/{catalog_id}').json():
        if entry['itemType'] == 'courses' and entry['type'] in ('new', 'addenda'):
            codes.add(entry['title'].split(' - ', 1)[0].strip())
    formatted = set()
    for code in codes:
        match = re.fullmatch(r'([A-Z]+)\s*(\d+[A-Z]*)', code)
        if not match:
            raise ValueError(f'Unexpected UAH academic code {code!r}')
        formatted.add(' '.join(match.groups()))
    return formatted


def course_links(session):
    pending = {LIBRARY}
    visited = set()
    links = {}
    while pending:
        url = pending.pop()
        visited.add(url)
        page = BeautifulSoup(request(session, 'GET', url).content, 'html.parser')
        navigation = page.select('a[href*="categoryId="], a[href*="courseId="]')
        if not navigation:
            raise ValueError(f'Empty OPCE navigation at {url}')
        for anchor in navigation:
            target = urljoin(LIBRARY, anchor['href'])
            if target.startswith(LIBRARY + '?categoryId=') and target not in visited:
                pending.add(target)
            if urlsplit(target).path.endswith('/course.jsp'):
                code = parse_qs(urlsplit(target).query)['courseId'][0]
                links[code] = target
    if not links:
        raise ValueError('No OPCE course links')
    return links


def professional_code(item):
    code, url = item
    with requests.Session() as session:
        page = BeautifulSoup(request(session, 'GET', url).content, 'html.parser')
    heading = page.select_one('h1.subHeader')
    body = page.select_one('div.courses')
    if not heading or not body:
        raise ValueError(f'Missing OPCE course details at {url}')
    title = heading.get_text(' ', strip=True)
    description = ' '.join(body.stripped_strings)
    # Topic lists, CEUs and corporate session availability alone do not qualify.
    if instructional(title, description, extra_evidence=PRACTICE):
        return titled_code(code, SHORT_TITLES.get(title, title))
    return None


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        codes = academic_codes(session)
        links = course_links(session)
    with ThreadPoolExecutor(max_workers=4) as pool:
        selected = set(filter(None, pool.map(professional_code, links.items())))
    print(f'{len(codes)} academic codes, {len(selected)} of {len(links)} OPCE courses')
    return sorted(codes | selected)
