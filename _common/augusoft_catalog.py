"""Read course numbers from the public Lumens continuing education catalog."""

import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

LISTING = '/connect/ClassListing/ClassListingDisplay'
DETAIL = '/connect/ClassInfo/ClassInformation'


def course_identifier(code, title):
    """Fit a published course number and readable title into the trie format."""
    title = title.replace('–', '-').replace('—', '-').replace('’', "'")
    title = unicodedata.normalize('NFKD', title).encode('ascii', 'ignore').decode().upper()
    title = ' '.join(re.sub(r"[^A-Z0-9& :.,/()+-]", '', title).split())
    limit = 39 - len(code)
    if len(title) > limit:
        prefix, _, _ = title[:limit + 1].rpartition(' ')
        title = (prefix or title[:limit]).rstrip(' -,:.')
    if not title:
        raise ValueError(f'Missing title for continuing education course {code!r}')
    return f'{code} {title}'


def catalog_url(origin, link, marker):
    href = link.get('href', '')
    if marker not in href:
        match = re.search(r"'([^']*" + re.escape(marker) + r"[^']*)'", link.get('onclick', ''))
        if not match:
            raise ValueError(f'Missing catalog URL in {link}')
        href = match[1]
    # Some otherwise absolute vendor links contain an extra slash before connect.
    if href.startswith('//connect/'):
        href = href[1:]
    return urljoin(origin, href)


def catalog_soup(url, **kwargs):
    with requests.Session() as session:
        return BeautifulSoup(request(session, 'GET', url, **kwargs).text, 'html.parser')


def course_links(origin, url):
    page = catalog_soup(url, params={'page_no': 0})
    if not page.select_one('#frm_class_listing input[name="page_no"][value="0"]'):
        raise ValueError(f'Missing full course listing at {url}')
    selector = f'#frm_class_listing a[onclick*="{DETAIL}"], #frm_class_listing a[href*="{DETAIL}"]'
    return [catalog_url(origin, link, DETAIL) for link in page.select(selector)]


def course_record(url):
    page = catalog_soup(url)
    heading = page.select_one('#frm_class_information .page-title h1')
    label = page.find('strong', string=re.compile(r'^Course number\s*:', re.I))
    if not heading or not label:
        raise ValueError(f'Missing course number or title at {url}')
    return str(label.next_sibling).strip().upper(), heading.get_text(' ', strip=True)


def fetch_augusoft_codes(origin, excluded=()):
    index = catalog_soup(urljoin(origin, '/index.cfm?fuseaction=1010'))
    selector = f'a[onclick*="{LISTING}"], a[href*="{LISTING}"]'
    listings = set()
    for link in index.select(selector):
        url = catalog_url(origin, link, LISTING)
        query = parse_qs(urlsplit(url).query)
        category = query.get('int_category_id', ['0'])[0]
        subcategory = query.get('int_sub_category_id', ['0'])[0]
        if subcategory != '0':
            params = urlencode({
                'int_category_id': category,
                'int_sub_category_id': subcategory,
                'int_catalog_id': query.get('int_catalog_id', [''])[0],
            })
            listings.add(f'{urljoin(origin, LISTING)}?{params}')
    if not listings:
        raise ValueError(f'Missing course categories at {origin}')
    with ThreadPoolExecutor(max_workers=5) as pool:
        sections = {}
        for links in pool.map(lambda url: course_links(origin, url), sorted(listings)):
            for url in links:
                section = parse_qs(urlsplit(url).query)['int_class_id'][0]
                sections.setdefault(section, url)
        records = set(pool.map(course_record, sections.values()))
    codes = {course_identifier(code, title) for code, title in records if code not in excluded}
    if not codes:
        raise ValueError(f'Missing course descriptions at {origin}')
    print(f'{origin}: {len(codes)} codes from {len(sections)} sections across {len(listings)} category links')
    return codes
