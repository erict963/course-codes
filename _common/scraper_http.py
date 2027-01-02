from time import sleep

import requests


def request(session, method, url, **kwargs):
    """Fetch a catalog page with a bounded retry for transient failures."""
    for attempt in range(3):
        try:
            response = session.request(method, url, timeout=30, **kwargs)
            response.raise_for_status()
            return response
        except requests.HTTPError as error:
            if error.response.status_code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except (requests.ConnectionError, requests.Timeout):
            if attempt == 2:
                raise
        sleep(2 ** attempt)
