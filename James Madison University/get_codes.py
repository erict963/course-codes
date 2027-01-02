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

    r = request(s, 'GET', 'https://catalog.jmu.edu/courses/')
    soup = BeautifulSoup(r.text, 'html.parser')
    hrefs = [a.get('href') for a in soup.find_all('a', href=re.compile(r'^/courses/[a-z]+/'))]
    hrefs = sorted(list(set(hrefs)))

    ret = []
    for i, href in enumerate(hrefs):
        print(f'Processing {i+1}/{len(hrefs)}: {href}')
        r = request(s, 'GET', f'https://catalog.jmu.edu{href}')
        soup = BeautifulSoup(r.text, 'html.parser')
        course_blocks = soup.find_all('div', class_='courseblock')
        codes = [block.get('data-coursecode') for block in course_blocks]
        ret.extend(codes)

    return ret
