import re
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request


def fetch_codes() -> list[str]:
    s = requests.Session()
    s.headers.update({
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
        'Accept-Language': 'en-US,en;q=0.9',
    })

    links = [
        {
            'name': 'Graduate Courses',
            'url': 'https://gradcatalog.ufl.edu/graduate/courses-az/',
            'course_pattern': r'^/graduate/courses-az/[a-zA-Z]+'
        },
        {
            'name': 'Undergraduate Courses',
            'url': 'https://catalog.ufl.edu/UGRD/courses/',
            'course_pattern': r'^/UGRD/courses/[a-zA-Z]+'
        },
    ]

    ret = []
    for link in links:
        r = request(s, 'GET', link['url'])
        soup = BeautifulSoup(r.text, 'html.parser')
        hrefs = [a.get('href') for a in soup.find_all('a', href=re.compile(link['course_pattern']))]
        hrefs = sorted(list(set(hrefs)))
        for i, href in enumerate(hrefs):
            print(f'{link["name"]} {i+1}/{len(hrefs)}: {href}')
            base = urlparse(link['url']).scheme + '://' + urlparse(link['url']).netloc
            r = request(s, 'GET', f'{base}{href}')
            soup = BeautifulSoup(r.text, 'html.parser')
            course_blocks = soup.find_all('p', class_='courseblocktitle')
            codes = [' '.join(block.text.strip().replace('\xa0', ' ').split()[:2]) for block in course_blocks]
            ret.extend(codes)

    return ret
