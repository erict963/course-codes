"""Read the Michigan Tech registrar's undergraduate and graduate catalogs."""

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_URLS = (
    'https://www.banweb.mtu.edu/pls/owa/stu_ctg_utils.p_online_all_courses_ug',
    'https://www.banweb.mtu.edu/pls/owa/stu_ctg_utils.p_online_all_courses_gr',
)


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        for url in CATALOG_URLS:
            page = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            headings = page.select('#content_body h4')
            if not headings:
                raise ValueError(f'No course titles found at {url}.')
            for heading in headings:
                title = heading.get_text(' ', strip=True)
                code, separator, _ = title.partition(' - ')
                if not separator or not code:
                    raise ValueError(f'Missing course code in {title!r} at {url}.')
                codes.append(' '.join(code.split()))

    return codes
