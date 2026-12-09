"""Read Adelphi bulletin courses in the university's hyphenated format."""

import re

from _common.acalog_catalog import fetch_course_identifiers

# The bulletin sometimes omits or mistypes parentheses around the department ID.
COURSE_IDENTIFIER = re.compile(r'([A-Z0-9&.]+) \(?[A-Z0-9]+[()]? ([A-Z0-9.-]+)')


def fetch_codes() -> list[str]:
    codes = []
    for identifier in fetch_course_identifiers('https://catalog.adelphi.edu/'):
        match = COURSE_IDENTIFIER.fullmatch(identifier)
        if match is None:
            raise ValueError(f'Unexpected Adelphi bulletin identifier: {identifier!r}.')
        department, number = match.groups()
        codes.append(f'{department}-{number}')
    return codes
