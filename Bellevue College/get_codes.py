"""Read Bellevue College's current academic catalog."""

from _common.acalog_catalog import fetch_course_identifiers


def fetch_codes() -> list[str]:
    # Inline descriptions can link to other courses. Read the listing links only.
    identifiers = fetch_course_identifiers(
        'https://catalog.bellevuecollege.edu/',
        index_label='Courses',
        course_link='a[href*="preview_course_nopop.php"][onclick^="showCourse("]',
    )
    # The catalog uses a trailing asterisk to mark performance classes.
    return [identifier.removesuffix('*').rstrip() for identifier in identifiers]
