"""Read ATSU course descriptions from the public catalog."""

from _common.acalog_catalog import fetch_course_identifiers


def fetch_codes() -> list[str]:
    return fetch_course_identifiers('https://catalog.atsu.edu/')
