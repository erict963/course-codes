"""KU academic catalog and the Jayhawk Global course library."""

import re
from concurrent.futures import ThreadPoolExecutor
from threading import local
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from _common.noncredit import titled_code
from _common.scraper_http import request

INDEX = 'https://catalog.ku.edu/course-search/'
LIBRARY = 'https://www.enrole.com/kupce/jsp/index.jsp'


def academic():
    # An empty criteria list retrieves the full current catalog. Verify the
    # subject filters without results independently before deduplicating.
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        try:
            page = browser.new_page()
            page.goto(INDEX, wait_until='domcontentloaded', timeout=60000)
            selector = page.locator('#crit-subject option')
            selector.nth(1).wait_for(state='attached')
            subjects = set(selector.evaluate_all('items => items.map(x => x.value)')) - {''}

            def search(criteria):
                data = page.evaluate("""async criteria => {
                    const response = await fetch('api/?page=fose&route=search', {
                        method: 'POST',
                        body: encodeURIComponent(JSON.stringify({other: {srcdb: ''}, criteria})),
                        signal: AbortSignal.timeout(45000)
                    });
                    if (!response.ok) throw new Error('KU search HTTP ' + response.status);
                    return response.json();
                }""", criteria)
                if len(data['results']) != data['count']:
                    raise ValueError(f'Incomplete KU search for {criteria}')
                return data['results']

            rows = search([])
            if not rows:
                raise ValueError('Empty KU course search')
            missing = subjects - {row['code'].split()[0] for row in rows}
            for subject in sorted(missing):
                rows.extend(search([{'field': 'subject', 'value': subject}]))
        finally:
            browser.close()
    # MEMT 998 only tracks the semester of the exam. MEMT 898 includes
    # independent preparation, and both AEC enrollment courses teach English.
    codes = {row['code'] for row in rows if row['code'] != 'MEMT 998'}
    print(f'KU: {len(subjects)} subjects, {len(rows)} records, {len(codes)} codes', flush=True)
    return codes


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
            raise ValueError(f'Empty Jayhawk Global navigation at {url}')
        for anchor in navigation:
            target = urljoin(LIBRARY, anchor['href'])
            if target.startswith(LIBRARY + '?categoryId=') and target not in visited:
                pending.add(target)
            if urlsplit(target).path.endswith('/course.jsp'):
                code = parse_qs(urlsplit(target).query)['courseId'][0]
                links[code] = target
    if not links:
        raise ValueError('No Jayhawk Global course links')
    return links


# Course-level evidence from the Jayhawk Global profiles. Keep applied design
# projects and worked exercises, credit-equivalent ASLD and geology coursework,
# and online credentials with assessed modules or required student submissions.
COURSEWORK = {
    'AERO0010', 'AERO0100', 'AERO0201', 'AERO0211', 'AERO0250', 'AERO0471',
    'AERO0570', 'AERO0680', 'AERO0730', 'KUBS1010',
    'ASLD505-NC', 'ASLD524-NC', 'ASLD603-NC', 'ASLD607-NC', 'ASLD608-808-NC',
    'ASLD610-NC', 'ASLD804-NC', 'ASLD805-NC',
    'GEOL556-NC', 'GEOL557-NC', 'GEOL599-NC', 'GEOL751-NC', 'GEOL753-NC',
    'GEOL755-NC', 'GEOL852-NC', 'GEOL853-NC', 'GEOL856-NC',
    'KUMC1010', 'KUMC3010', 'KUMC3020', 'KUMC3030', 'KUMC4010', 'KUMC4030',
    'KUMC4050', 'GNED1050', 'GNED5010', 'EDHS1000', 'EDHS1100',
    'TECH3055', 'TECH3061', 'TECH3065', 'TECH3075', 'TECH3080', 'TECH3095',
    'TECH2060', 'TECH2080', 'TECH2110',
    'GEAX0010', 'GEAX0020', 'GEAX0030', 'GEAX0050', 'GEAX0060', 'GEAX0070',
    'GEAX0080', 'GEAX0090', 'GEAX0100', 'GEAX0110', 'GEAX0120', 'GEAX0180',
    'GEAX0190', 'GEAX0300',
}

# Written investigations, instructor-reviewed work, capstones, online
# lessons and student workbooks. A link to a separate exam does not suffice.
PROFESSIONAL = {
    'COMM', 'BFIE', 'BLEFI', 'PI', 'FTOMNGR', 'FIS-HG', 'MHIKLL', 'PRWLO',
    'INSTDEV', 'EVOCTTT', 'INST1OL1', 'INST2OL1', 'FOWEBPT1', 'LFIICWEB',
    'ISOOL', 'ISOP2', 'IRRO', 'FRIO', 'FF101HB', 'FF201HB', 'HM101HB',
    'HM201HB', 'DO301HB', 'DO302HB', 'DO303HB',
}
ASSESSED = re.compile(
    r'\b(?:multiple.choice exam|online exam|course exam|written assignments?|'
    r'graded written assessment|comprehensive exam|online quizzes|final written exam|'
    r'homework|problem sets?|module quizzes|capstone project)\b', re.I,
)


# Keep the topic and course part when a literal truncation would lose them.
SHORT_TITLES = {
    'ELERMMIP': 'Missing and Murdered Indigenous People',
    'ISOOL': 'Incident Safety Officer - Online Part 1',
    'LFIICWEB': 'Live Fire Instructor - Online Part 1',
    'MHIKLL': 'Kansas Mental Health Laws and Liabilities',
    'MJECJSC': 'Juvenile Exposure to Criminal Justice',
    'MSRDP': 'Resilience Skills in Daily Policing',
    'PI': 'Post Academy Training - Patrol Investigations',
    'PRWLO': 'Practical Report Writing for Line Officers',
    'RRHTKOG': 'Recognizing and Responding to Trafficking',
    'TPCPMAC': 'Third Party Consent and Authority',
    'VCBSDPDS': 'Consent, Body Search and Property Damage',
}


def eligible(code, title, description):
    if code.startswith('CERT') or re.search(
        r'donation|conference|registration fee|certification test|webinar|refresher seminar',
        title, re.I,
    ):
        return None
    if code in COURSEWORK:
        return code
    if code in PROFESSIONAL or ASSESSED.search(description):
        if re.fullmatch(r'[A-Z]{3,5}\d{4}', code):
            return code
        return titled_code(code, SHORT_TITLES.get(code, title))
    return None


def jayhawk():
    with requests.Session() as session:
        links = course_links(session)
    workers = local()

    def read(item):
        if not hasattr(workers, 'session'):
            workers.session = requests.Session()
        code, url = item
        page = BeautifulSoup(request(workers.session, 'GET', url).content, 'html.parser')
        heading = page.select_one('h1.subHeader')
        body = page.select_one('div.courses')
        if not heading or not body:
            raise ValueError(f'Incomplete Jayhawk Global profile: {url}')
        title = heading.get_text(' ', strip=True).removeprefix('Course detail: ').strip()
        return eligible(code, title, ' '.join(body.stripped_strings))

    with ThreadPoolExecutor(4) as pool:
        codes = set(filter(None, pool.map(read, links.items())))
    print(f'Jayhawk Global: {len(links)} profiles and {len(codes)} codes', flush=True)
    return codes


def fetch_codes() -> list[str]:
    return sorted(academic() | jayhawk())
