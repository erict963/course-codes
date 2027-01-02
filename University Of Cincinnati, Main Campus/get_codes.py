"""Cincinnati Catalyst shared catalog and UC Skills profiles."""

import asyncio
import re

from playwright.async_api import async_playwright

from _common.destiny_catalog import fetch_noncredit
from _common.noncredit import titled_code

BROWSE = 'https://classes.catalyst-services.uc.edu/browse/'
SKILLS = 'https://skillsofferings.uc.edu'
ALPHABET = 'a[id^="DERIVED_SSS_BCC_SSR_ALPHANUM_"]'
SUBJECT = '[title="Show/Hide Courses for Subject"] a'
COURSES = 'a[id^="CRSE_NBR"]'
# Standalone examinations, enrollment status and exchange placeholders.
NO_INSTRUCTION = {
    'MECH 9031', 'MED 280999B', 'MED4 26950402', 'MED4 26950403', 'MED4 280999',
    'NPHD 9033', 'NPHD 9034', 'NPHD 9199', 'PLAN 7010', 'PSYC 2050', 'PSYC 4050',
}
EXCLUDE = re.compile(
    r"^(?:(?:Master's|Doctoral|DMA) Candidacy|Comprehensive Exams?(?: for Minor)?)$", re.I,
)


async def click(frame, selector):
    # Catalyst updates the same document after each PeopleSoft form submission.
    state = await frame.locator('#ICStateNum').input_value()
    await frame.locator(selector).first.click()
    await frame.wait_for_function(
        "old => document.querySelector('#ICStateNum')?.value !== old",
        arg=state, timeout=150000,
    )


async def catalog():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel='chrome', headless=True)

        async def open_catalog():
            page = await browser.new_page()
            await page.goto(BROWSE, wait_until='domcontentloaded')
            frame = page.frame_locator('iframe[name="TargetContent"]')
            await frame.locator(ALPHABET).first.wait_for(state='attached')
            return next(f for f in page.frames if 'SSS_BROWSE_CATLG' in f.url)

        initial = await open_catalog()
        # Process the initial A listing before touching the numeric filters.
        choices = await initial.locator(ALPHABET).all_text_contents()
        letters = sorted(choices, key=lambda value: (value.isdigit(), value), reverse=True)
        if 'A' not in letters:
            raise ValueError('No Catalyst subject navigation')
        codes = set()
        totals = []

        async def scan(frame):
            while letters:
                letter = letters.pop()
                active = frame.locator(f'#DERIVED_SSS_BCC_SSR_ALPHANUM_{letter}')
                if await active.get_attribute('class') != 'PSPAGE':
                    await click(frame, f'#DERIVED_SSS_BCC_SSR_ALPHANUM_{letter}')
                subjects = await frame.locator(SUBJECT).count()
                if not subjects:
                    if letter == 'A' or not await frame.get_by_text('There are no courses offered for this selection').count():
                        raise ValueError(f'Unexpected empty result for {letter}')
                    continue
                if not await frame.locator(COURSES).count():
                    await click(frame, 'input[value="Expand All"]')
                rows = await frame.locator(SUBJECT + ',' + COURSES).evaluate_all("""
                    nodes => nodes.map(a => a.id.startsWith('CRSE_NBR')
                        ? [a.textContent.trim(), a.closest('tr').querySelector('a[id^="CRSE_TITLE"]').textContent.trim()]
                        : [a.textContent.split(' - ')[0].trim()])
                """)
                empty = await frame.get_by_text('No active courses offered for this Subject.', exact=True).count()
                populated = 0
                subject = None
                for row in rows:
                    if len(row) == 1:
                        subject, = row
                        first = True
                        continue
                    if not subject:
                        raise ValueError(f'No subject for {row}')
                    if first:
                        populated += 1
                        first = False
                    number, title = row
                    # Parentheses denote future availability in Catalyst.
                    code = f"{subject} {number.strip('()')}"
                    if code in NO_INSTRUCTION or EXCLUDE.fullmatch(title.split('**')[0].strip()):
                        continue
                    if subject == 'MLTI' and 'International Exchange' in title:
                        continue
                    codes.add(code)
                if populated + empty != subjects:
                    raise ValueError(f'Incomplete Catalyst subjects for {letter}: {populated}+{empty}/{subjects}')
                totals.append((subjects, empty, len(rows) - subjects))
                print(f'Catalyst {letter}: {len(rows) - subjects} records', flush=True)

        await asyncio.gather(scan(initial), scan(await open_catalog()), scan(await open_catalog()))
        await browser.close()
        print('Subjects, inactive subjects, records:', tuple(map(sum, zip(*totals))))
        return codes


EVIDENCE = re.compile(
    r'\b(?:quizzes|associated quiz|post.tests?|course test|clinical examinations?|'
    r'hands.on exercises|self.study modules|modules|module 1|case studies|practice exams?|'
    r'final project|capstone project|practice tests?|practical laboratory skills|technical CompTIA A)\b', re.I,
)
SHORT = {
    'CE-20PA1001X': 'Semiconductor Cleanroom and Safety',
    'CE-20PA1002X': 'Semiconductor Chemical Safety',
    'CE-20PA1003X': 'Integrated Circuit Fabrication',
    'CE-20PA1004X': 'Semiconductor Manufacturing',
    'CE-20PA1010X': 'Industrial Process and Automation',
    'CE-20PA1011X': 'Semiconductor Quality Control',
    'CE-20PA1012X': 'Semiconductor Environmental Control',
    'CE-20PA1016X': 'Semiconductor Air Emissions',
    'CE-20PA1019X': 'Microelectronics Interfaces',
    'CE-20PA1025X': 'Radio Frequency Communication',
    'CE-22PA1004X': 'HR Analytics',
    'CE-22PA1027X': 'Microsoft Power Platform Applications',
    'CE-25PA1003X': 'Specialty Pharmacy Targeted Therapies',
    'CE-25PA1004X': 'Patient-Centered Diabetes Care',
    'CE-25PA1006X': 'Pharmacy Safety Best Practices',
    'CE-25PA1007X': 'Population Health for Pharmacists',
    'CE-25PA1009X': 'Schizophrenia Treatment',
    'CE-25PA1012X': 'HIV Pharmacotherapy Updates',
    'CE-25PA1013X': 'Lipoprotein(a) Cardiovascular Risk',
    'CE-25PA1014X': 'Advocacy in Pharmacy',
    'CE-25PA1015X': 'Diabetes Medications Review',
    'CE-25PA1018X': 'Pharmacy-Based Immunization Delivery',
    'CE-28PA1001X': 'Coronal Polishing',
    'CE-28PA1007X': 'Community Dental Health Coordinator',
    'CE-28PA1012X': 'Laser Therapy Certification',
    'CE-88PA1002X': 'Python 2: Working with Data',
}


def skills(code, title, description):
    if re.search(r'information session|assessment$|camp$|summer jazz|audition consulting', title, re.I):
        return None
    if not EVIDENCE.search(description):
        return None
    if code.startswith('CCMPREP-'):
        return code
    short = re.sub(r'^(OASiS \d+: |Bearcats Bootcamp: )', '', title)
    return titled_code(code, SHORT.get(code, short))


def fetch_codes() -> list[str]:
    codes = asyncio.run(catalog())
    return sorted(codes | fetch_noncredit(SKILLS, skills))
