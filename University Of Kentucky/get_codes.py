"""Read both UK catalogs plus all public myUK term and subject combinations."""

import asyncio
import re
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from threading import local
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from playwright.async_api import Error, async_playwright

from _common.scraper_http import request

CATALOGS = (
    'https://catalogs.uky.edu/content.php?catoid=22&navoid=1330',
    'https://catalogs.uky.edu/content.php?catoid=21&navoid=1265',
)
UK = 'https://myuk.uky.edu/zapps/CourseCatalog/'
LINK = 'a[href*="preview_course_nopop.php"]'
ROW = re.compile(r'<h4 class="pull-left"[^>]*>(.*?)</h4><h5[^>]*>(.*?)</h5>')


def eligible(code, title):
    # Fee, appointment and attendance records, plus high school language waivers.
    if code in {
        'MURR 9999', 'PADU 9999', 'MC 800', 'CHS 099', 'PD 099', 'MUS 001',
        'ASL 094', 'FR 094', 'JPN 092',
    }:
        return False
    if code.startswith('EAP ') and title.lower().startswith('education abroad'):
        return False
    # Keep dissertation research, capstone, and qualifying exam preparation.
    return not re.match(r"Res Cred |Residen(?:ce|cy|t(?:['’]s)?) Credit ", title, re.I)


async def read_page(page, url):
    await page.goto(url, wait_until='domcontentloaded', timeout=90000)
    await page.locator(LINK).first.wait_for(state='attached', timeout=30000)
    result = BeautifulSoup(await page.content(), 'html.parser')
    if not result.select_one(LINK):
        raise ValueError(f'Missing Kentucky course table at {url}')
    return result


def listings(page):
    for link in page.select(LINK):
        row = ' '.join(link.text.split())
        code, delimiter, title = row.partition(' - ')
        if not delimiter:
            raise ValueError(f'Unexpected Kentucky listing: {row}')
        if eligible(code, title):
            yield code


async def bulletins():
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel='chrome', headless=False)
        context = await browser.new_context()
        await context.route('**/*', lambda route: route.abort() if route.request.resource_type in
                            ('image', 'font', 'media', 'stylesheet') else route.continue_())
        codes = set()
        pending = []
        seen = set()
        for url in CATALOGS:
            page = await context.new_page()
            first = await read_page(page, url)
            seen.add(first.select_one(LINK)['href'])
            codes.update(listings(first))
            last = max(first.select('a[aria-label^="Page "]'), key=lambda a: int(a.text))
            count = int(last.text)
            template = urljoin(url, last['href'])
            key = f'cpage%5D={count}'
            if key not in template:
                raise ValueError(f'Unexpected pagination at {url}')
            for number in range(2, count + 1):
                pending.append(template.replace(key, f'cpage%5D={number}'))
            await page.close()
            print(f'{url}: {count} pages', flush=True)

        async def worker():
            page = await context.new_page()
            while pending:
                url = pending.pop()
                for attempt in range(3):
                    try:
                        result = await read_page(page, url)
                        break
                    except Error:
                        if attempt == 2:
                            raise
                        await page.close()
                        page = await context.new_page()
                first_link = result.select_one(LINK)['href']
                if first_link in seen:
                    raise ValueError(f'Repeated Kentucky catalog page at {url}')
                seen.add(first_link)
                codes.update(listings(result))

        await asyncio.gather(*(worker() for _ in range(4)))
        await browser.close()
        return codes


def searches():
    with requests.Session() as session:
        session.headers['Accept-Language'] = 'en-US'
        home = request(session, 'GET', UK + 'Load/Catalog/')
        terms = BeautifulSoup(home.content, 'html.parser').select('a[href*="/Offering/"]')
        if not terms:
            raise ValueError('No myUK terms')
        for term in terms:
            year, period = term['href'].split('/')[-2:]
            response = request(session, 'GET', urljoin(UK, term['href']))
            page = BeautifulSoup(response.content, 'html.parser')
            prefixes = [a['value'] for a in page.select('#CoursePrefix option[value]') if a['value']]
            if not prefixes:
                raise ValueError(f'No myUK subjects in {year}/{period}')
            for prefix in prefixes:
                yield {'Year': year, 'Period': period, 'CoursePrefix': prefix}


def schedules():
    workers = local()

    def search(query):
        if not hasattr(workers, 'session'):
            workers.session = requests.Session()
        response = request(workers.session, 'POST', UK + 'Offering', data=query)
        # The result is an escaped HTML fragment inside a jQuery .html() call.
        text = response.text.replace(r'\/', '/').replace(r'\"', '"')
        rows = ROW.findall(text)
        if not rows and 'Oops, no search results found' not in text:
            raise ValueError(f'Unexpected myUK results for {query}')
        found = set()
        for raw, title in rows:
            prefix = query['CoursePrefix']
            number = unescape(raw).removeprefix(prefix).strip()
            if not unescape(raw).startswith(prefix) or not number:
                raise ValueError(f'Unexpected myUK identifier {raw} for {query}')
            code = f'{prefix} {number}'
            if eligible(code, unescape(re.sub('<[^>]+>', '', title))):
                found.add(code)
        return found

    queries = list(searches())
    with ThreadPoolExecutor(4) as pool:
        results = set().union(*pool.map(search, queries))
    print(f'myUK: {len(queries)} subject searches, {len(results)} codes')
    return results


def fetch_codes() -> list[str]:
    codes = asyncio.run(bulletins())
    print(f'Catalogs: {len(codes)} codes', flush=True)
    return sorted(codes | schedules())
