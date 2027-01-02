import re

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request


def fetch_codes() -> list[str]:
    s = requests.Session()
    s.headers.update({
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
        'Accept-Language': 'en-US,en;q=0.9',
    })

    r = request(s, 'GET', 'https://catalog.tamu.edu/undergraduate/course-descriptions/')
    soup = BeautifulSoup(r.text, 'html.parser')
    hrefs = [a.get('href') for a in soup.find_all('a', href=re.compile(r'^/undergraduate/course-descriptions/[a-z]+/'))]
    hrefs = sorted(list(set(hrefs)))

    ret = []
    for i, href in enumerate(hrefs):
        print(f'Processing {i+1}/{len(hrefs)}: {href}')
        r = request(s, 'GET', f'https://catalog.tamu.edu{href}')
        soup = BeautifulSoup(r.text, 'html.parser')
        course_blocks = soup.find_all('h2', class_='courseblocktitle')
        codes = [' '.join(block.text.strip().replace('\xa0', ' ').split()[:2]) for block in course_blocks]
        ret.extend(codes)

    ret = [re.sub(r'/[A-Z]+$', '', code) for code in ret]

    return ret
