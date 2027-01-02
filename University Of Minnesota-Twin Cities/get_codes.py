"""Twin Cities academic catalog and individual UMN professional courses."""
import re

from _common.coursedog_catalog import fetch_active_courses
from _common.destiny_catalog import fetch_noncredit
from _common.noncredit import instructional, titled_code

ORIGIN = 'https://umtc.catalog.prod.coursedog.com'
EXTRA_EVIDENCE = re.compile(
    r'\b(?:required modules|final assessment|case study|score of|knowledge checks?|'
    r'experiential exercises|sample exam|post.test|posttest)\b', re.I,
)


def professional(code, title, description):
    # Exclude Duluth listings and year-specific registrations (including
    # the two annual versions of the tropical medicine review course).
    if code.startswith(('CUED ', 'GMED X001.')) or code in {'GIS X502', 'GIS X503', 'GIS X504'}:
        return None
    if code in {'FGI X2026', 'MNTI X2026R', 'COEP X2027', '4004', 'PSEE X261'}:
        return None
    if not instructional(title, description, extra_evidence=EXTRA_EVIDENCE):
        return None
    return titled_code(code, title) if code.isdigit() else code


def fetch_codes() -> list[str]:
    rows = fetch_active_courses(ORIGIN, use_catalog_filters=True)
    codes = []
    for row in rows:
        title = row['name']
        # FTE, exchange, and active status records register students without
        # defining a course. ME exam classes and MDS project work are courses.
        if title.startswith(('FTE:', 'FTE Doctoral', 'Graduate Exchange', 'Undergraduate Exchange')):
            continue
        if title in {'Graduate Active Status', 'Special Exam', 'National Student Exchange A'}:
            continue
        codes.append(f"{row['subjectCode']} {row['courseNumber']}")
    if not codes:
        raise ValueError('Missing Twin Cities academic catalog')
    codes.extend(fetch_noncredit('https://learning.umn.edu', professional))
    return codes
