---
name: scrape-course-codes
description: "Add a new school to this course-codes repo by writing its get_codes.py scraper. Use when the user names a school to add/target/scrape next, asks to implement get_codes.py for a school, or asks to extend course_code_regex.txt for codes that fail validation. Covers finding the school's public course catalog, inspecting its HTML/API structure, writing a requests+bs4 scraper matching repo conventions, and validating output with main.py."
---

# Scrape Course Codes for a New School

Adds a new school's course-code scraper to this repo, following the existing
`get_codes.py` conventions so `main.py` can build and validate its trie.

## Procedure

1. **Find the school in `canvas-urls.json` and create its folder.** This
   registry is edited manually. If the school is missing, add a
   `{"school": "...", "url": "..."}` row with its bare HTTPS Canvas origin.
   Use a `// ` note when no Canvas origin is verified. Match the registry
   name exactly in the folder.

   ```
   source env/bin/activate
   python3 main.py create-school "Exact School Name"
   ```

   This makes `<School Name>/get_codes.py` with a placeholder `fetch_codes()` function.

2. **Find the public course catalog.** Prefer a source that lists _every_
   course code without auth/JS rendering. Search `site:<school>.edu course
catalog` or `catalog.<school>.edu`. Common platforms (see
   [./references/platforms.md](./references/platforms.md) for selectors):
   - **Courseleaf/Acalog** (`catalog.<school>.edu/courses/...`) — most common,
     static HTML, one page per subject prefix.
   - **PeopleSoft Campus Solutions** — search form posts, needs hidden-field
     payload replay (see Ohio State example).
   - **Custom bulletin sites** — bespoke HTML, needs ad-hoc class/selector.
   - If an undocumented JSON API exists (e.g. a public class-search endpoint
     like Rutgers' `classes.rutgers.edu/soc/api/courses.json`), prefer it over
     HTML scraping — it's more stable and faster.

3. **Inspect the HTML/API structure before writing code.** Don't guess
   selectors. Fetch one representative page/response and print raw HTML or
   JSON around a known course code to find the exact tag/class/attribute to
   target. A `run_in_terminal` one-off Python snippet (not `fetch_webpage`,
   which strips classes) is the fastest way to confirm this:

   ```python
   import requests
   from bs4 import BeautifulSoup
   s = requests.Session()
   s.headers.update({'User-Agent': 'Mozilla/5.0 ...'})  # see template below
   r = s.get('https://catalog.<school>.edu/courses/<subject>/')
   idx = r.text.find('<KNOWN COURSE CODE>')
   print(r.text[max(0, idx-600):idx+600])
   ```

   Look for a `data-coursecode` attribute first (cleanest, e.g. James Madison
   University) before falling back to parsing visible text out of a title
   span/paragraph (e.g. University of Florida, UNC Chapel Hill).

4. **Write `get_codes.py`** using the shared template in
   [./references/script-template.py](./references/script-template.py):
   - Expose `fetch_codes() -> list[str]` and perform network requests inside
     that function. Use the shared `scraper_http.request()` helper.
   - Return course identifiers in the school's established format. Refresh
     handles sorting, deduplication, and artifact generation.
   - For term-based sources, discover every offered term option on
     each run and include both undergraduate and graduate courses. Raise an
     error when a required page, term, or level cannot be fetched.

5. **Refresh and validate the school.**

   ```sh
   python3 main.py refresh "Exact School Name"
   python3 main.py list-schools > schools.json
   python3 main.py validate-schools
   python3 main.py validate-trie "Exact School Name"
   ```

   If legitimate codes fail validation, report examples and propose a targeted
   update to [course_code_regex.txt](../../../course_code_regex.txt). The trie
   reserves the literal `$` for its end marker.

6. Include the scraper, both artifacts, the generated `schools.json`, and
   any manual Canvas registry changes in the same PR. Report the source,
   coverage, and final code count.

## Notes

- `requirements.txt` already has `requests` and `beautifulsoup4` (bs4);
  no new dependencies needed for HTML scraping.
- Keep per-request politeness in mind (small `sleep` between requests) if a
  school's catalog has many subjects and no rate-limit headers; none of the
  existing scrapers throttle aggressively, so match that norm rather than
  over-engineering retries/backoff.
