"""Read the university-wide Arizona catalog with its published course filters."""

from _common.coursedog_catalog import fetch_active_courses


def fetch_codes() -> list[str]:
    rows = fetch_active_courses('https://catalog.arizona.edu', use_catalog_filters=True)
    codes = []
    for row in rows:
        subject, number = row['subjectCode'], row['courseNumber']
        if not subject or not number or row['code'] != subject + number:
            raise ValueError(f"Unexpected Arizona course identifier: {row['code']!r}")
        codes.append(f'{subject} {number}')
    return codes
