"""Read the current Cal State Long Beach undergraduate and graduate catalog."""

from _common.acalog_catalog import fetch_course_identifiers


def fetch_codes() -> list[str]:
    return fetch_course_identifiers(
        'https://csulb.catalog.acalog.com/',
        index_label='Courses',
    )
