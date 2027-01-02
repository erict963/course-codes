"""Read the Saint Joseph's University Academic Catalog in installed Google Chrome."""

from urllib.parse import urljoin

from playwright.sync_api import Error, Page, sync_playwright

from _common.acalog_catalog import fetch_page

COURSES_URL = 'https://academiccatalog.sju.edu/courses/'
SUBJECT_LINK = '#textcontainer a[href^="/courses/"]'
COURSE_TITLE = '#textcontainer .courseblocktitle'

# Lancaster's linked advising worksheets retain these catalog codes for earlier cohorts.
# https://www.sju.edu/lancaster/offices/advising/advising-resources
LANCASTER_COHORT_CODES = {
    ('2025-2026', 'bio'): {'BIO 105'},
    ('2025-2026', 'cas'): {'CAS 225L', 'CAS 229L'},
    ('2025-2026', 'chm'): {'CHM 101', 'CHM 101L'},
    ('2025-2026', 'cvt'): {'CVT 200'},
    ('2025-2026', 'dms'): {'DMS 225L', 'DMS 229L'},
    ('2025-2026', 'nmt'): {'NMT 195'},
    ('2025-2026', 'vas'): {'VAS 113L', 'VAS 235L', 'VAS 236L'},
    ('2024-2025', 'had'): {'HAD 400'},
    ('2024-2025', 'sur'): {'SUR 115', 'SUR 215', 'SUR 225'},
}

# The catalog uses these entries to post transfer credit.
TRANSFER_CREDIT = {'HIS 296', 'HIS 396', 'HIS 496', 'LIN 496', 'LIN 497', 'MGT 696'}


def read_subject(page: Page, url: str) -> set[str]:
    for attempt in range(3):
        try:
            subject = fetch_page(page, url, COURSE_TITLE)
            break
        except Error as error:
            if attempt == 2:
                raise RuntimeError(f'Could not load required catalog page {url}') from error
    prefix = url.rstrip('/').rsplit('/', 1)[-1].upper()
    codes = set()
    for entry in subject.select(COURSE_TITLE):
        heading = entry.get_text(' ', strip=True)
        fields = heading.split(maxsplit=2)
        if len(fields) != 3 or fields[0] != prefix:
            raise ValueError(f'Unexpected course heading at {url}: {heading!r}')
        codes.add(' '.join(fields[:2]))
    return codes


def fetch_codes() -> list[str]:
    codes = set()
    with sync_playwright() as playwright:
        # Direct HTTP returns a browser challenge for the public course index.
        browser = playwright.chromium.launch(channel='chrome', headless=False)
        try:
            page = browser.new_page()
            page.set_default_timeout(12000)
            index = fetch_page(page, COURSES_URL, SUBJECT_LINK)
            subjects = dict.fromkeys(link['href'] for link in index.select(SUBJECT_LINK))
            for path in subjects:
                codes.update(read_subject(page, urljoin(COURSES_URL, path)))

            for (year, subject), cohort_codes in LANCASTER_COHORT_CODES.items():
                url = urljoin(COURSES_URL, f'/archive/{year}/courses/{subject}/')
                missing = cohort_codes - read_subject(page, url)
                if missing:
                    raise ValueError(f'Missing Lancaster cohort codes at {url}: {sorted(missing)}')
                codes.update(cohort_codes)
        finally:
            browser.close()

    return sorted(codes - TRANSFER_CREDIT)
