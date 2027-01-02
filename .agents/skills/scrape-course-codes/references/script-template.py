"""Copy this template into a school's directory and implement its parser."""

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request

CATALOG_URL = 'https://catalog.example.edu/courses/'


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        page = BeautifulSoup(request(session, 'GET', CATALOG_URL).text, 'html.parser')
        # Discover and fetch all required pages, then return the extracted codes.
        raise NotImplementedError(f'Implement the parser for {page.title}')
