"""Read East Carolina's public university, dental, and medical course listings."""

import re
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from _common.acalog_catalog import fetch_catalog, fetch_page

CATALOG_URL = 'https://catalog.ecu.edu/index.php?catoid='
CATALOG_IDS = (35, 36)
COASTAL_URL = 'https://coastal.ecu.edu/coastalstudies/semester-experience-at-the-coast/'
DENTAL_URL = 'https://dental.ecu.edu/ecu-sodm-course-map-with-hours/'
MEDICAL_URL = 'https://medicine.ecu.edu/studentaffairs/m4-course-availability/'
DENTAL_COURSE = re.compile(r'(\d{4})\s+[–-]\s+([^()]+?)(?:\s*\(|\s+\d+\s+hours?\b)')
MEDICAL_COURSE = re.compile(r'^([A-Z]{3,6})-(\d{4})(?:-|\.)')


def fetch_codes() -> list[str]:
    codes = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome')
        try:
            page = browser.new_page()
            for catalog_id in CATALOG_IDS:
                codes.extend(fetch_catalog(
                    page,
                    f'{CATALOG_URL}{catalog_id}',
                    'Courses',
                    'td.width a[href*="preview_course_nopop.php"]',
                ))

            # The catalog uses these four patterns to describe applied music
            # enrollments by credit and instrument. Each has its own numeric code.
            for credits in range(1, 5):
                placeholder = f'MUSC 6_ _{credits}'
                if placeholder in codes:
                    if not any(re.fullmatch(rf'MUSC 6\d{{2}}{credits}', code) for code in codes):
                        raise ValueError(f'No instrument-specific courses found for {placeholder}.')
                    codes.remove(placeholder)

            coastal = fetch_page(page, COASTAL_URL, 'main .row .col-3')
            coastal_codes = [
                cell.get_text(' ', strip=True)
                for cell in coastal.select('main .row > .col-3:first-child')
                if re.fullmatch(r'[A-Z]{2,6} \d{4}', cell.get_text(' ', strip=True))
            ]
            if not coastal_codes:
                raise ValueError('No Outer Banks Campus course identifiers found.')
            codes.extend(coastal_codes)

            dental = fetch_page(page, DENTAL_URL, 'main li')
            dental_codes = []
            for item in dental.select('main li'):
                label = item.get_text(' ', strip=True)
                if not label[:1].isdigit():
                    continue
                course = DENTAL_COURSE.match(label)
                if course is None:
                    raise ValueError(f'Unrecognized dental course listing: {label!r}.')
                number, title = course.groups()
                if number == '8310' and title == 'Foundational Biological Sciences III':
                    # The school's course-description PDF uses the numeral 3.
                    title = 'Foundational Biological Sciences 3'
                dental_codes.append(f'{number} {title.upper()}')
            if not dental_codes:
                raise ValueError('No dental course identifiers found.')
            codes.extend(dental_codes)

            medical = fetch_page(page, MEDICAL_URL, 'main a[href$=".pdf"]')
            medical_codes = []
            for link in medical.select('main a[href$=".pdf"]'):
                filename = PurePosixPath(urlsplit(link['href']).path).name
                course = MEDICAL_COURSE.match(filename)
                if course:
                    medical_codes.append(f'{course[1]} {course[2]}')
            if not medical_codes:
                raise ValueError('No medical elective identifiers found.')
            codes.extend(medical_codes)
        finally:
            browser.close()
    return codes
