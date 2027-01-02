"""Read undergraduate and graduate codes from Prairie View A&M's catalog."""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_URL = "https://catalog.pvamu.edu/universitycourses/"
COURSE_CODE = re.compile(r"[A-Z]+\s+[0-9]{4}[A-Z]?\b")


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        response = request(session, "GET", CATALOG_URL)
        index = BeautifulSoup(response.content, "html.parser")
        paths = dict.fromkeys(
            link["href"]
            for link in index.select('#textcontainer a[href^="/universitycourses/"]')
        )
        if not paths:
            raise ValueError("Prairie View A&M's catalog contains no subject links.")

        for path in paths:
            response = request(session, "GET", urljoin(CATALOG_URL, path))
            page = BeautifulSoup(response.content, "html.parser")
            titles = page.select(".courseblocktitle")
            if not titles:
                # The legacy CRJS subject has an empty page. CRIJ has the current courses.
                if path == "/universitycourses/crjs/" and page.select_one("#textcontainer"):
                    continue
                raise ValueError(f"Prairie View A&M's catalog contains no courses at {path}.")
            for title in titles:
                text = title.get_text(" ", strip=True)
                match = COURSE_CODE.match(text)
                if match is None:
                    raise ValueError(f"Unrecognized Prairie View A&M course at {path}: {text}")
                codes.append(" ".join(match[0].split()))
    return codes
