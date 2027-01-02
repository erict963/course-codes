"""Read all five designations in FIU's active public catalog."""

from _common.coursedog_catalog import fetch_active_courses

CATALOG_ORIGIN = 'https://catalog.fiu.edu'


def fetch_codes() -> list[str]:
    codes = []
    for row in fetch_active_courses(CATALOG_ORIGIN):
        code = row['code']
        subject = row['subjectCode']
        number = row.get('courseNumber')
        # Several published identifiers contain only the subject, including MDE.
        if number and code == subject + number:
            code = f'{subject} {number}'
        codes.append(code)
    return codes
