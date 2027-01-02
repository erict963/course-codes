import re

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request


BASE_URL = 'https://catalog.unc.edu'
COURSES_URL = f'{BASE_URL}/courses/'
SUBJECT_PATTERN = re.compile(r'^/courses/[a-zA-Z]+/$')


def fetch_codes() -> list[str]:
    s = requests.Session()
    s.headers.update({
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
        'Accept-Language': 'en-US,en;q=0.9',
    })

    r = request(s, 'GET', COURSES_URL)
    soup = BeautifulSoup(r.text, 'html.parser')
    hrefs = sorted(set(a.get('href') for a in soup.find_all('a', href=SUBJECT_PATTERN)))

    ret = []
    for i, href in enumerate(hrefs):
        print(f'Subject {i+1}/{len(hrefs)}: {href}')
        r = request(s, 'GET', f'{BASE_URL}{href}')
        soup = BeautifulSoup(r.text, 'html.parser')
        # course code lives in a span like <span class="text detail-code ..."><strong>COMP 50.</strong></span>
        code_spans = soup.find_all('span', class_='detail-code')
        codes = [' '.join(span.get_text().strip().rstrip('.').split()) for span in code_spans]
        ret.extend(codes)

    return ret
