"""UCSC academic catalog, Extension enrollment search and public course listings."""

import asyncio
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from playwright.async_api import Error, async_playwright

from _common.noncredit import titled_code
from _common.scraper_http import request

CATALOG = 'https://catalog.ucsc.edu'
TREE = '/Institutions/University-of-California-Santa-Cruz/json/current/General-Catalog.json'
EXTENSION = 'https://www.ucsc-extension.edu'
SEARCH = 'https://course.ucsc-extension.edu/modules/shop/searchOfferings.action'


def academic():
    tree = request(requests, 'GET', CATALOG + TREE).json()
    subjects = next(node['Children'] for node in tree['Children'] if node['Name'] == 'Courses')
    divisions = [d for subject in subjects for d in subject['Children'] if d.get('Children')]
    if not divisions:
        raise ValueError('Missing UCSC course divisions')

    def read(division):
        url = CATALOG + '/en' + division['Path'].lower()
        page = BeautifulSoup(request(requests, 'GET', url).content, 'html.parser')
        found = {' '.join(span.text.split()) for span in page.select('.course-name a span')}
        expected = {c['Name'] for c in division['Children']}
        if not expected <= found:
            raise ValueError(f'Missing UCSC listings at {url}: {expected - found}')
        return found

    with ThreadPoolExecutor(5) as pool:
        return set().union(*pool.map(read, divisions))


def select(code, title, description):
    if re.search(r'completion fee|transcript request|digital badge request|enrollment application', title, re.I):
        return None
    # Academic and post-baccalaureate credit courses.
    if re.match(r'[A-Z]+\.X(?:SC)?\d', code):
        return code
    if code in {'30445', '30446'} and 'formative assessment' in description:
        return titled_code(code, title)
    # Verified partner coursework and postbacc test preparation.
    if code in {'APBS.802', 'APBS.804', 'PBSV.803', 'PBSV.806_A', 'PBSV.806_B',
                'PBSV.806_C', 'PBSV.808_D'}:
        return code
    if re.search(r'webinar|conference|advising|application workshop|summer camp', title, re.I):
        return None
    if '_W' in code:
        if re.search(r'class exercises|graded assignment|practice exam|quizzes|capstone project', description, re.I):
            return code
        return None
    if not re.match(r'(AISV|EMBD|DBDA|PREC|SCSV|SEQA|SRSV|VLSI|PBSV)\.', code):
        return None
    if re.search(
        r'assignments?|quizzes|capstone project|hands.on|practice tests?|exercises?|'
        r'project.based|interactive lectures|case studies|students develop agents|'
        r'produce and revise|build document pipelines|use AI to practice|'
        r'practice additional forms|implementing a project|live.online lectures',
        description, re.I,
    ):
        return code
    return None


def portal():
    selected = set()
    start = 0
    with requests.Session() as session:
        while True:
            data = {'SearchTerm': '', 'startPosition': start, 'pageSize': 500}
            response = request(session, 'POST', SEARCH, data=data)
            rows = ET.fromstring(response.content).findall('./data/Offering')
            if not rows and not start:
                raise ValueError('Empty UCSC Extension search')
            for row in rows:
                description = BeautifulSoup(row.findtext('Description') or '', 'html.parser')
                code = select(row.findtext('OfferingCode'), row.findtext('Name'), ' '.join(description.stripped_strings))
                if code:
                    selected.add(code)
            start += len(rows)
            if len(rows) < data['pageSize']:
                print(f'Extension portal: {start} profiles', flush=True)
                return selected


async def public_listings():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel='chrome', headless=False)

        async def read(url, xml=False):
            for attempt in range(3):
                page = await browser.new_page()
                try:
                    await page.route('**/*', lambda route: route.continue_()
                                     if route.request.resource_type == 'document' else route.abort())
                    response = await page.goto(url, wait_until='domcontentloaded', timeout=45000)
                    if response.status == 200:
                        return await response.body() if xml else BeautifulSoup(await page.content(), 'html.parser')
                except Error:
                    if attempt == 2:
                        raise
                finally:
                    await page.close()
                await asyncio.sleep(2 ** attempt)
            raise ValueError(f'Cannot read {url}')

        sitemap = ET.fromstring(await read(EXTENSION + '/sitemap.xml', xml=True))
        profiles = {loc.text for loc in sitemap.findall('./{*}url/{*}loc')
                    if loc.text.startswith(EXTENSION + '/courses/') and not loc.text.endswith('completion-fee')}
        if not profiles:
            raise ValueError('No Extension profiles in sitemap')
        selected = set()
        listed = set()
        url = EXTENSION + '/courses'
        while url:
            page = await read(url)
            links = page.select('a.course-title[href]')
            if not links:
                raise ValueError(f'No Extension courses at {url}')
            for link in links:
                profile = urljoin(url, link['href'])
                if profile in listed:
                    raise ValueError(f'Repeated Extension profile: {profile}')
                listed.add(profile)
                code = link.find_next(class_='course-code').get_text(strip=True)
                if '.X' in code:
                    selected.add(code)
                    profiles.discard(profile)
            following = page.select_one('a[rel=next][href]')
            url = urljoin(url, following['href']) if following else None
        print(f'Extension: {len(listed)} listed, {len(profiles)} profiles to inspect', flush=True)

        async def worker():
            while profiles:
                url = profiles.pop()
                page = await read(url)
                code = page.select_one('.field--name-field-course-id')
                if not code or not page.main or not page.h1:
                    raise ValueError(f'Missing Extension course details at {url}')
                value = select(code.get_text(strip=True), page.h1.get_text(strip=True),
                               ' '.join(page.main.stripped_strings))
                if value:
                    selected.add(value)

        await asyncio.gather(*(worker() for _ in range(3)))
        await browser.close()
        return selected


def fetch_codes() -> list[str]:
    codes = academic()
    print(f'Academic: {len(codes)}', flush=True)
    return sorted(codes | portal() | asyncio.run(public_listings()))
