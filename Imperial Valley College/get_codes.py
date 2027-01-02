"""Read the published catalog and the college's noncredit course descriptions."""

from io import BytesIO
import re

import requests
from pypdf import PdfReader

from _common.scraper_http import request


ARCHIVE = "https://www.imperial.edu/faculty-and-staff/archives/catalogs/"
CATALOG = f"{ARCHIVE}2026-26-27-ivc-catalog-web.pdf"
DETAILED_CATALOG = f"{ARCHIVE}2026-2027-IVC-Catalog-2026-06-08_165323.pdf"
COURSE_HEADING = re.compile(
    r"(?:^ *| {4,})((?:AU T|[A-Z]+) +[A-Z]?\d{2,4}[A-Z]?) *"
    r"\((\d+(?:\.\d+)?(?:\s*[-–]\s*\d+(?:\.\d+)?)?) +Units?\)",
    re.MULTILINE,
)


def download_pdf(session, url):
    return PdfReader(BytesIO(request(session, "GET", url).content))


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        catalog = download_pdf(session, CATALOG)
        detailed = download_pdf(session, DETAILED_CATALOG)

    # Printed pages 235–257 contain apprenticeship courses. The general
    # course descriptions run from printed pages 258–324.
    codes = [
        " ".join(match[1].split())
        for page in catalog.pages[234:325]
        for match in COURSE_HEADING.finditer(page.extract_text(extraction_mode="layout"))
    ]
    noncredit_codes = [
        " ".join(match[1].split())
        for page in detailed.pages[303:448]
        for match in COURSE_HEADING.finditer(page.extract_text(extraction_mode="layout"))
        if match[2] == "0.0"
    ]
    if not codes or not noncredit_codes:
        raise ValueError("Missing course descriptions in the Imperial Valley College catalogs")
    return codes + noncredit_codes
