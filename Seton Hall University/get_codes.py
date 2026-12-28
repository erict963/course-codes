"""Search Seton Hall’s undergraduate, graduate and law catalog in installed Chrome."""

from playwright.sync_api import sync_playwright

CATALOG_URL = 'https://catalogue.shu.edu/course-search/'
SEARCH_URL = 'api/?page=fose&route=search'


def fetch_codes() -> list[str]:
    # Direct HTTP gets a browser challenge, including for the public search API.
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            page = browser.new_page()
            page.goto(CATALOG_URL, wait_until='domcontentloaded')
            page.locator('#crit-subject option[value]:not([value=""])').first.wait_for(
                state='attached'
            )
            catalog = page.evaluate(
                """async (url) => {
                    const query = {other: {srcdb: ''}, criteria: []};
                    const response = await fetch(url, {
                        method: 'POST',
                        body: encodeURIComponent(JSON.stringify(query)),
                        signal: AbortSignal.timeout(30000),
                    });
                    if (!response.ok) {
                        throw new Error(`Seton Hall catalog search returned HTTP ${response.status}`);
                    }
                    return response.json();
                }""",
                SEARCH_URL,
            )
        finally:
            browser.close()

    courses = catalog.get('results')
    if not courses or len(courses) != catalog.get('count'):
        raise ValueError(f'Incomplete results from {CATALOG_URL}')

    # RGCN entries activate registration or record study elsewhere. RGCN 8000
    # explicitly requires ongoing research with a mentor.
    codes = []
    for course in courses:
        code = course['code']
        if code.startswith('RGCN ') and code != 'RGCN 8000':
            continue
        if code == 'CHEM 8701':  # Matriculation exam
            continue
        codes.append(code)
    return codes
