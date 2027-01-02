"""Read SDSU's academic courses and the Global Campus enrichment catalog."""

import re
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_catalog
from _common.ed2go_catalog import fetch_ed2go_codes
from _common.scraper_http import request

COURSE_LINK = 'td.width a[href*="preview_course_nopop.php"]'
FUNDAMENTALS = 'https://www.ed2go.com/cessdsu/SearchResults.aspx?Sort=Relevance'
CAREER = 'https://careertraining.sdsu.edu/training-programs/?PAGE_SIZE=50'
PROGRAMS = 'https://globalcampus.sdsu.edu/program-sitemap.xml'
OFFERING = 'https://cesqadmit.sdsu.edu/modules/shop/offeringOverview.action'


def global_campus_codes(academic):
    # The noncredit course numbers on program pages carry a leading zero.
    codes = set()
    offerings = set()
    with requests.Session() as session:
        sitemap = ElementTree.fromstring(request(session, 'GET', PROGRAMS).content)
        for location in sitemap.findall('./{*}url/{*}loc'):
            url = location.text
            if '%area-of-study%' in url:
                continue
            page = BeautifulSoup(request(session, 'GET', url).content, 'html.parser')
            for link in page.select('a[href*="OfferingID="]'):
                match = re.search(r'OfferingID=(\d+)', link['href'])
                if match:
                    offerings.add(match[1])
            text = ' '.join(page.get_text(' ').split())
            for subject, number in re.findall(r'\b([A-Z]{2,8}) ?(0[0-9]{3}[A-Z]?)\b', text):
                codes.add(f'{subject} {number}')
        # Osher and several certificate programs show codes only on registration pages.
        if not offerings:
            raise ValueError('Missing Global Campus registration links')
        for offering in sorted(offerings):
            response = request(session, 'POST', OFFERING, data={'OfferingID': offering})
            entry = ElementTree.fromstring(response.content).find('./data/Offering')
            if entry is None or not entry.findtext('OfferingCode'):
                raise ValueError(f'Missing Global Campus offering {offering}')
            title = entry.findtext('Name', '').lower()
            if 'membership' in title or title == '30-day extension':
                continue
            code = ' '.join(entry.findtext('OfferingCode').split())
            # Registration pads academic course numbers, e.g. MIL S 0096.
            unpadded = re.sub(r' 0+(?=[1-9])', ' ', code)
            codes.add(unpadded if unpadded in academic else code)
    if not codes:
        raise ValueError('Missing Global Campus program courses')
    return codes


def fetch_codes() -> list[str]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            academic = fetch_catalog(browser.new_page(), 'https://catalog.sdsu.edu/',
                                     course_link=COURSE_LINK)
        finally:
            browser.close()
    programs = global_campus_codes(set(academic))
    print(f'Academic: {len(academic)}, Global Campus: {len(programs)}')
    return sorted(set(academic) | programs | fetch_ed2go_codes(FUNDAMENTALS, CAREER))
