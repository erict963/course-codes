"""UGA Bulletin and Public Service and Outreach course catalogs."""

import re
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from threading import local
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.destiny_catalog import fetch_noncredit
from _common.noncredit import titled_code
from _common.scraper_http import request

INDEX = 'https://bulletin.uga.edu/Course/_ViewAllCourses'
OUTREACH = 'https://outreachregistration.uga.edu'


def bulletin():
    workers = local()

    def read(number):
        if not hasattr(workers, 'session'):
            workers.session = requests.Session()
        response = request(workers.session, 'POST', INDEX, data={'page': number})
        soup = BeautifulSoup(response.content, 'html.parser')
        header = ' '.join(soup.get_text(' ', strip=True).split())
        match = re.match(r'(\d+) results found Page (\d+)\b', header)
        if not match or int(match[2]) != number:
            raise ValueError(f'Unexpected UGA results on page {number}: {header[:100]}')
        rows = []
        for row in soup.select('.course-card'):
            link = row.select_one('a.crn')
            title = row.select_one('.large.mw')
            rows.append((link['href'], ' '.join(link.text.split()), ' '.join(title.text.split())))
        return int(match[1]), rows

    expected, courses = read(1)
    pages = ceil(expected / len(courses))
    print(f'UGA Bulletin: {expected} records on {pages} pages', flush=True)
    with ThreadPoolExecutor(4) as pool:
        for n, (count, rows) in enumerate(pool.map(read, range(2, pages + 1)), 2):
            if count != expected or not rows:
                raise ValueError(f'Inconsistent UGA results at page {n}')
            courses.extend(rows)
            if n % 100 == 0:
                print(f'Read {n}/{pages} pages', flush=True)
    if len(courses) != expected:
        raise ValueError(f'Expected {expected} UGA courses, received {len(courses)}')
    return courses


def academic(rows):
    codes = set()
    seen = set()
    for url, label, title in rows:
        if url in seen:
            raise ValueError(f'Repeated Bulletin record at {url}')
        seen.add(url)
        # SOWK 8428 and GENE 7100 include directed study in preparation for
        # the examination. They are courses, not standalone assessment fees.
        if not re.fullmatch(r'[A-Z]+(?:\([A-Z]+\))* \d+[A-Z]*(?:[/-]\d+[A-Z]*)*', label):
            raise ValueError(f'Unexpected Bulletin listing: {label} {title}')
        subjects, numbers = label.split()
        for subject in re.findall('[A-Z]+', subjects):
            for number in re.split('[/-]', numbers):
                codes.add(f'{subject} {number}')
    return codes


def law():
    url = 'https://www.law.uga.edu/course-offerings'
    seen = set()
    codes = set()
    with requests.Session() as session:
        while url:
            if url in seen:
                raise ValueError(f'Repeated law school page: {url}')
            seen.add(url)
            page = BeautifulSoup(request(session, 'GET', url).content, 'html.parser')
            links = page.select('main a[href*="/courses/"]')
            if not links:
                raise ValueError(f'Missing law courses at {url}')
            for link in links:
                label = link.find_parent('li').find('span', recursive=False).text.strip()
                numbers = re.findall(r'\d{4}[A-Z]*', label)
                if not numbers or not label.startswith('JURI '):
                    raise ValueError(f'Unexpected law course: {label}')
                codes.update(f'JURI {number}' for number in numbers)
            following = page.select_one('a[title="Go to next page"]')
            url = urljoin(url, following['href']) if following else None
    return codes


def medicine():
    url = 'https://medicine.uga.edu/education/curriculum/pre-clerkship-curriculum/'
    page = BeautifulSoup(request(requests, 'GET', url).content, 'html.parser')
    codes = set(re.findall(r'\bMEDI \d{4}[A-Z]*\b', page.get_text(' ', strip=True)))
    if not codes:
        raise ValueError('Missing UGA pre-clerkship curriculum')
    return codes


CENTER = 'https://www.georgiacenter.uga.edu/wp-json/wp/v2/professional_course'


def center():
    # The Center API publishes UGA identifiers and course descriptions even
    # where the catalog's registration links point to an external provider.
    courses = {}
    with requests.Session() as session:
        number = 1
        while True:
            response = request(session, 'GET', CENTER, params={
                'per_page': 25, 'page': number, '_fields': 'link,title,acf,content,excerpt',
            })
            rows = response.json()
            if not rows:
                raise ValueError(f'Empty Georgia Center page {number}')
            for row in rows:
                code = row['acf']['course_code']
                if not code or code in courses:
                    raise ValueError(f'Missing or repeated Georgia Center code at {row["link"]}')
                title = BeautifulSoup(row['title']['rendered'], 'html.parser').get_text(' ', strip=True)
                page = BeautifulSoup(row['content']['rendered'], 'html.parser')
                text = ' '.join(page.get_text(' ', strip=True).split()).partition('Related courses')[0]
                courses[code] = title, text
            if number == int(response.headers['X-WP-TotalPages']):
                if len(courses) != int(response.headers['X-WP-Total']):
                    raise ValueError('Incomplete Georgia Center catalog')
                return courses
            number += 1


def outreach():
    courses = center()

    def collect(code, title, description):
        extra = courses.get(code, ('', ''))[1]
        courses[code] = title, description + ' ' + extra

    fetch_noncredit(OUTREACH, collect)
    return select(courses)


# These Georgia Center offerings are the 24-hour ed2go Fundamentals courses
# linked by UGA. Use the university's course codes, not enrollment section IDs.
FUNDAMENTALS = {
    '0360', '0363', '0364', '0373', '0374', '0375', '0378', '0379', '0380', '0381',
    '0382', '0383', '0391', '0422', '0423', '0432', '0436', '0437', '0439', '0440',
    '0442', '0444', '0455', '0469', '0663', '0664', '0666', '0667', '0673', '0683',
    '0694', '0703', '0714', '0735', '0888', '1038', '1403', '1640', '2278', '2279',
}


def select(courses):
    result = set()
    for code, (title, description) in courses.items():
        if re.search(r'workshop|camp\b|webinar|conference|symposium|study guide|registration|'
                     r'2027 Municipal|2027 Magistrate|summer institute', title, re.I):
            continue
        if re.search(r'\b(?:graded (?:parts|components|assignments)|quizzes|homework|assignments?|'
                     r'practice (?:exams?|questions|tests?)|final exam|exam prep|interactive exercises|'
                     r'capstone project|online modules and tests|self-paced learning exercises|'
                     r'written assessments|partes calificadas|hands-on lessons|self-assessments|at-home exercises)\b',
                     title + ' ' + description, re.I) or code in FUNDAMENTALS or code in {
            # Directed finance project, test preparation and applied lesson sequences.
            '0071', '0075', '0314', '0319', '0353', '0472', '0478', '0865', '0866',
            '0963', '0967', '1280', '1338', '1350', '1351', '1370', '1403', '2204',
            '2435', '0554', '0567', '0568', '0578', '0783', '0811', '0613', '0603', '1230', '1629', '1630',
            # Career training curricula and certification preparation.
            '0549', '0552', '0634', '1193', '1389',
        }:
            title = re.sub(r'[™®]|\s*\(Vouchers? Included\)', '', title, flags=re.I)
            value = titled_code(code, title)
            result.add(re.sub(r'\s+\([^()]*$', '', value))
    return result


def fetch_codes() -> list[str]:
    codes = academic(bulletin())
    print(f'Bulletin: {len(codes)} codes', flush=True)
    codes.update(law())
    codes.update(medicine())
    print(f'With professional degree supplements: {len(codes)} codes', flush=True)
    extra = outreach()
    print(f'Outreach and Georgia Center: {len(extra)} codes', flush=True)
    return sorted(codes | extra)
