from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request


ORIGIN = "https://howardcc.smartcatalogiq.com"
CURRENT_CATALOG = f"{ORIGIN}/Institutions/Howard-Community-College/json/Current.json"


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        current, = request(session, "GET", CURRENT_CATALOG).json()
        index_url = f"{ORIGIN}/en/{current['Year']}/{current['Catalog']}/courses"
        index = BeautifulSoup(request(session, "GET", index_url).content, "html.parser")
        subjects = index.select("#main li > a[href]")
        if not subjects:
            raise ValueError(f"No catalog subjects found at {index_url}")

        codes = []
        for subject in subjects:
            url = urljoin(index_url, subject["href"])
            page = BeautifulSoup(request(session, "GET", url).content, "html.parser")
            entries = page.select("#main li > a[href] > span")
            if not entries:
                raise ValueError(f"No course entries found at {url}")
            codes.extend(" ".join(entry.stripped_strings) for entry in entries)
    return codes
