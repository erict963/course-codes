"""Read Purdue's academic catalog and public Purdue Online course listings."""

from collections import deque
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_catalog
from _common.augusoft_catalog import course_identifier
from _common.scraper_http import request

CATALOG = 'https://catalog.purdue.edu/'
ONLINE = 'https://www.eventreg.purdue.edu/ec2k/Heading.aspx'
BASIC_CATALOG = urljoin(ONLINE, 'basicCatalog.aspx')
# Materials purchases, certificate fees, credit-reporting forms, and assessment-only retakes.
NON_INSTRUCTIONAL = {
    '1390 233-00', '1390 234-00', '1447 172-00', '1575 440-00',
    '1598 172-00', 'POL 411-00', 'POL 516-00', 'POL 724-00',
}


def basic_catalog(session):
    page = BeautifulSoup(request(session, 'GET', BASIC_CATALOG).text, 'html.parser')
    records = {}
    for link in page.select('a[id*="_lvListCs_"][id$="_lbAddToCart"]'):
        title, _, _, area, number, subtitle, _ = [
            cell.get_text(' ', strip=True) for cell in link.find_parent('tr').find_all('td')
        ]
        records[f'{area} {number}-{subtitle}'] = title
    if not records:
        raise ValueError('Purdue Online Basic Catalog returned no courses')
    print(f'Purdue Online Basic Catalog: {len(records)} published codes')
    return records


def online_codes():
    pending = deque([ONLINE])
    visited = set()
    cards_by_code = {}
    with requests.Session() as session:
        while pending:
            url = pending.popleft()
            if url in visited:
                continue
            visited.add(url)
            page = BeautifulSoup(request(session, 'GET', url).text, 'html.parser')
            cards = page.select('a.ec2k-heading-list[href]')
            if not cards and page.select_one('.flexbox-container') is None:
                raise ValueError(f'No Purdue Online catalog entries at {url}')
            for card in cards:
                target = urljoin(url, card['href'])
                path = urlsplit(target).path.lower()
                if path.endswith('/heading.aspx'):
                    pending.append(target)
                elif path.endswith('/courselisting.aspx'):
                    fields = parse_qs(urlsplit(target).query)
                    area, = fields['course_area']
                    number, = fields['course_number']
                    subtitle, = fields['course_subtitle']
                    title = card.select_one('.text-container').get_text(' ', strip=True)
                    cards_by_code[f'{area} {number}-{subtitle}'] = title
                elif not path.endswith('/productlisting.aspx'):
                    raise ValueError(f'Unexpected Purdue Online catalog link at {url}: {target}')
        records = basic_catalog(session)
    if not cards_by_code:
        raise ValueError('Purdue Online categorized catalog returned no courses')
    print(f'Purdue Online categorized catalog: {len(cards_by_code)} codes across {len(visited)} pages')
    records.update(cards_by_code)
    if '1335 798-00' in records:
        records['1335 798-00'] = 'Sterile Compounding'
    return {
        course_identifier(code, title)
        for code, title in records.items()
        if code not in NON_INSTRUCTIONAL and not title.upper().startswith('CREDIT BY EXAM')
    }


def fetch_codes() -> list[str]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        page = browser.new_page()
        academic = fetch_catalog(page, CATALOG, 'Courses', 'td.width a[href*="preview_course_nopop.php"]')
        browser.close()
    print(f'Purdue academic catalog: {len(academic)} codes')
    return sorted(set(academic) | online_codes())
