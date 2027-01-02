"""Read both district-wide TCC catalogs, each with its published search filters."""

from _common.coursedog_catalog import fetch_active_courses


def fetch_codes() -> list[str]:
    academic = fetch_active_courses('https://catalog.tccd.edu', use_catalog_filters=True)
    continuing = fetch_active_courses('https://ce.catalog.tccd.edu', use_catalog_filters=True)
    # The three FAA examiner appointments are assessments only.
    codes = [r['code'] for r in academic if r['code'] not in {'AERM 2171', 'AERM 2172', 'AERM 2173'}]
    # Some CE identifiers are reused for different offerings, so filter by title.
    codes.extend(
        r['code'] for r in continuing
        if r['name'] not in {'Physical Ability Test', 'Firefighter Skills Assessment'}
    )
    return codes
