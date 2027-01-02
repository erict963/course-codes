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

    ret = []
    for level in ['undergraduate', 'graduate']:
        r = request(s, 'GET', f'https://bulletins.psu.edu/university-course-descriptions/{level}/')
        soup = BeautifulSoup(r.text, 'html.parser')
        links = soup.find_all('a', href=re.compile(r'^/university-course-descriptions'))

        urls = [
            f'https://bulletins.psu.edu{link["href"]}' for link in links
            if link['href'].startswith(f'/university-course-descriptions/{level}/') and 'pdf' not in link['href']
        ]

        urls = sorted(set(urls))
        if not urls:
            raise ValueError(f"No subject pages found for {level}")

        for i, url in enumerate(urls):
            print(f'**** Processing URL {i+1}/{len(urls)}: {url} ***')
            r = request(s, 'GET', url)
            soup = BeautifulSoup(r.text, 'html.parser')
            codes = soup.find_all('div', class_='course_code')
            codes = [code.text.replace('\n', ' ').strip() for code in codes]
            ret.extend(codes)

    ret = [re.sub(r'[-_]', '', x) for x in ret] # sub dashes and underscores with nothing

    return ret
