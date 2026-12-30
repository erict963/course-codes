"""Read ed2go Fundamentals and Career Training catalogs."""

import json
import re

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from _common.augusoft_catalog import course_identifier


def ed2go_identifier(code, title):
    identifier = course_identifier(code.upper(), title)
    # Truncation can leave fragments such as "(VOUCHER" or "(EXAM COST".
    shortened = re.sub(r'\s*\([^()]*$', '', identifier)
    return shortened if ' ' in shortened else identifier


def ed2go_page(page, url):
    response = page.goto(url, wait_until='domcontentloaded', timeout=90000)
    if response.status != 200:
        raise ValueError(f'Ed2go catalog returned HTTP {response.status} at {url}')
    return BeautifulSoup(page.content(), 'html.parser')


def fundamentals_codes(page, fundamentals_url):
    index = ed2go_page(page, fundamentals_url)
    showing = index.select_one('.pag-text')
    match = re.fullmatch(r'Showing \d+ / (\d+)', showing.get_text(' ', strip=True)) if showing else None
    if not match:
        raise ValueError('Missing ed2go Fundamentals listing size')
    total = int(match[1])
    catalog = ed2go_page(page, f'{fundamentals_url}&MaxResultCount={total}')
    for script in catalog.select('script[type="application/ld+json"]'):
        data = json.loads(script.string)
        for item in data.get('@graph', []):
            if item.get('@type') != 'ItemList':
                continue
            records = [entry['item'] for entry in item['itemListElement']]
            if len(records) != total:
                raise ValueError(f'Ed2go Fundamentals returned {len(records)} of {total} courses')
            return {ed2go_identifier(course['courseCode'], course['name']) for course in records}
    raise ValueError('Missing ed2go Fundamentals course records')


def career_codes(page, career_url):
    listing = ed2go_page(page, career_url)
    pagination = listing.select_one('.ed-pagination-num')
    pages = re.fullmatch(r'Page 1 of (\d+)', pagination.get_text(' ', strip=True)) if pagination else None
    total = re.search(r'Total Results:\s*(\d+)', listing.get_text(' ', strip=True))
    if not pages or not total:
        raise ValueError('Missing ed2go Career Training pagination')
    records = {}
    for number in range(1, int(pages[1]) + 1):
        if number > 1:
            listing = ed2go_page(page, f'{career_url}&PAGE_NUMBER={number}')
        for link in listing.select('a.catalog-product-link[onclick]'):
            payload = link['onclick'].partition('publishAnalyticsEvent(')[2]
            data, _ = json.JSONDecoder().raw_decode(payload)
            product, = data['ecommerce']['click']['products']
            records[link['href']] = ed2go_identifier(product['id'], product['name'])
    if len(records) != int(total[1]):
        raise ValueError(f'Ed2go Career Training returned {len(records)} of {total[1]} courses')
    return set(records.values())


def fetch_ed2go_codes(fundamentals_url, career_url, *, headless=True):
    """Pass None for a catalog the school does not offer."""
    if not fundamentals_url and not career_url:
        raise ValueError('Expected an ed2go catalog URL')
    with sync_playwright() as playwright:
        # Only set headless=False with explicit permission to display a browser.
        browser = playwright.chromium.launch(channel='chrome', headless=headless)
        page = browser.new_page()
        page.route(
            '**/*', lambda route: route.continue_()
            if route.request.resource_type == 'document' else route.abort(),
        )
        try:
            fundamentals = fundamentals_codes(page, fundamentals_url) if fundamentals_url else set()
            career = career_codes(page, career_url) if career_url else set()
        finally:
            browser.close()
    print(f'Ed2go: {len(fundamentals)} Fundamentals codes and {len(career)} Career Training codes')
    return fundamentals | career
