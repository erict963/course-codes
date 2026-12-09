import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_URL = 'https://bulletin.auburn.edu/coursesofinstruction/'
COURSE_CODE = re.compile(r'^([A-Z]+\s+[0-9A-Z]+)\s+')


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        page = BeautifulSoup(request(session, 'GET', CATALOG_URL).text, 'html.parser')
        links = page.select('a.sitemaplink[href^="/coursesofinstruction/"]')
        if not links:
            raise ValueError(f'No subject links found at {CATALOG_URL}')
        for link in links:
            url = urljoin(CATALOG_URL, link['href'])
            subject = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            blocks = subject.select('#courseinventorycontainer .courseblock')
            if not blocks:
                raise ValueError(f'No course listings found at {url}')
            for block in blocks:
                title = block.select_one('strong')
                heading = title.get_text(' ', strip=True) if title else block.get_text(' ', strip=True)
                match = COURSE_CODE.match(heading)
                if not match:
                    raise ValueError(f'Unrecognized course heading at {url}: {heading}')
                codes.append(' '.join(match[1].split()))
    return codes
