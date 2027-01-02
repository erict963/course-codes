"""Read Cal Poly Pomona's current undergraduate and graduate catalog."""

from _common.acalog_catalog import fetch_course_identifiers


def fetch_codes() -> list[str]:
    return fetch_course_identifiers(
        'https://catalog.cpp.edu/',
        index_label='Index of Courses',
        course_link='a[href*="preview_course_nopop.php"][onclick^="showCourse("]',
    )
