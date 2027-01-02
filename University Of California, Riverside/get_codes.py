"""Read Riverside's official catalog headings and professional education listings."""

import re
from io import BytesIO

import requests
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

from _common.scraper_http import request

PDF = 'https://documents.ucr.edu/registrar/UCR_Catalog_2026-2027_Updated_V2.pdf'
FINDER = 'https://extension.ucr.edu/program/finder'
# Exclude bold references in degree requirements. Topic series use a literal (E-Z).
HEADING = re.compile(r'([A-Z]{2,}) (\d[A-Z0-9]{2,4}(?: \(E-Z\))?) (?=[A-Z0-9])')
# At nine column breaks the PDF repeats the initial letter of the subject.
DOUBLED = {'AANTH', 'BBPSC', 'GGEO', 'GGBST', 'HHIST', 'PPBHL', 'PPHIL', 'RRLST', 'SSEAS'}


def academic_codes():
    with requests.Session() as session:
        catalog = PdfReader(BytesIO(request(session, 'GET', PDF).content))
    codes = set()

    def visit(text, _cm, _tm, font, _size):
        if not font or 'Sans-Bold' not in str(font.get('/BaseFont')):
            return
        match = HEADING.match(' '.join(text.split()))
        if match:
            subject, number = match.groups()
            if subject in DOUBLED:
                subject = subject[1:]
            codes.add(f'{subject} {number}')

    for page in catalog.pages:
        page.extract_text(visitor_text=visit)
    if not {'ANTH 001', 'CWLR 200', 'MDCL 231', 'WRIT 302'} <= codes:
        raise ValueError('Incomplete UC Riverside course headings')
    return codes


def extension_codes(page):
    page.goto(FINDER, wait_until='domcontentloaded')
    links = page.locator('a[href^="/course/"]').evaluate_all(
        'links => [...new Set(links.map(link => link.href))]'
    )
    if not links:
        raise ValueError('Empty UCR professional education finder')
    codes = set()
    # Chrome handles the Extension host's certificate chain. Read every detail
    # page, including courses whose next section has not yet been scheduled.
    for offset in range(0, len(links), 5):
        if offset % 100 == 0:
            print(f'Checked {offset} of {len(links)} Extension pages', flush=True)
        batch = links[offset:offset + 5]
        values = page.evaluate("""urls => Promise.all(urls.map(async url => {
            let response;
            for (let attempt = 0; attempt < 4; attempt++) {
                if (attempt) await new Promise(resolve => setTimeout(resolve, 1000 * 2**attempt));
                try {
                    response = await fetch(url);
                    if (response.status !== 429 && response.status < 500) break;
                } catch (error) {
                    if (attempt === 3) throw error;
                }
            }
            if (!response.ok) throw Error(url + ' returned ' + response.status);
            const doc = new DOMParser().parseFromString(await response.text(), 'text/html');
            return doc.querySelector('.metadata .course')?.textContent.trim();
        }))""", batch)
        for url, code in zip(batch, values, strict=True):
            if not code:
                raise ValueError(f'Missing course code at {url}')
            codes.add(code)
    print(f'Extension: {len(codes)} identifiers from {len(links)} pages')
    return codes


def fetch_codes() -> list[str]:
    codes = academic_codes()
    print(f'General catalog: {len(codes)} identifiers', flush=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            codes.update(extension_codes(browser.new_page()))
        finally:
            browser.close()
    return sorted(codes)
