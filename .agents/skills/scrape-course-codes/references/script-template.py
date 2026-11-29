"""
Shared skeleton for this repo's get_codes.py scrapers.
Copy this into a new school's folder and fill in the marked sections —
don't invent a new header/retry style; keep scripts consistent so they're
easy to skim across schools.
"""
import json
import requests
import os
import re

from bs4 import BeautifulSoup
from time import sleep

def retry(num_retries=3, delay=1, exceptions=(Exception, requests.RequestException, requests.ConnectionError, requests.Timeout)):
    def decorator(func):
        def wrapper(*args, **kwargs):
            for i in range(num_retries):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    print(e)
                    sleep(delay)
                print(f'Retrying attempt {i+2}/{num_retries}')
        return wrapper
    return decorator

s = requests.Session()
s.headers.update({
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
    'Accept-Language': 'en-US,en;q=0.9',
})

# TODO: link(s) to the catalog page(s) you scraped, for future reference, e.g.:
# https://catalog.<school>.edu/courses/

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# TODO: discover the list of subject/department pages (or API query params)
# hrefs = sorted(set(a.get('href') for a in soup.find_all('a', href=re.compile(r'...'))))

ret = []
# TODO: for each subject/page/query, fetch with retry()(s.get)(...), parse
# with BeautifulSoup, and extend `ret` with extracted course code strings.
# Print progress ('Subject i/n: ...') like sibling scripts do.

ret = sorted(list(set(ret)))

with open(os.path.join(SCRIPT_DIR, 'codes.json'), 'w', encoding='utf-8') as f:
    json.dump(ret, f, indent=4, ensure_ascii=False)
