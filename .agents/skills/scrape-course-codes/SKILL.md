---
name: scrape-course-codes
description: "Add a new school to this course-codes repo by writing its get_codes.py scraper. Use when the user names a school to add/target/scrape next, asks to implement get_codes.py for a school, or asks to extend course_code_regex.txt for codes that fail validation. Covers finding the school's public course catalog, inspecting its HTML/API structure, writing a requests+bs4 scraper matching repo conventions, and validating output with main.py."
---

# Scrape Course Codes for a New School

Adds a new school's course-code scraper to this repo, following the existing
`get_codes.py` conventions so `main.py` can build and validate its trie.

## Procedure

1. **Create the school folder.**

   ```
   source env/bin/activate
   python3 main.py create-school "Exact School Name"
   ```

   This makes `<School Name>/get_codes.py` with a placeholder comment.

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
   - Reuse the `retry()` decorator and `requests.Session` header block exactly
     as other schools do (copy from a sibling `get_codes.py`, don't invent a
     new style).
   - Output is a flat `list[str]` of codes — either bare department+number
     (`"ABE 2012C"`, matches University of Florida) or department+number+title
     (`"01:013:111 BIBLE IN ARAMAIC"`, matches Rutgers) — whichever the source
     naturally gives you. Don't force-add a title if the source doesn't
     already provide one.
   - Sort, `set()`-dedupe, and `json.dump(ret, f, indent=4, ensure_ascii=False)`
     to `codes.json` next to the script (use
     `os.path.dirname(os.path.abspath(__file__))`, not a relative path).
   - Do **not** leave a trailing `import code; code.interact(local=locals())`
     debug breakpoint in the final script — some older scripts in this repo
     have it, but it blocks automated runs.

5. **Run it and validate against the regex** in
   [../../../course_code_regex.txt](../../../course_code_regex.txt)
   (`^[A-Z0-9& :\.]{3,40}$` as of writing):

   ```
   python3 "Exact School Name/get_codes.py"
   python3 -c "
   import json, re
   codes = json.load(open('Exact School Name/codes.json'))
   pattern = open('course_code_regex.txt').read().strip()
   bad = [c for c in codes if not re.match(pattern, c)]
   print(len(codes), 'codes,', len(bad), 'non-matching')
   print(bad[:50])
   print('dupes?', len(codes) != len(set(codes)))
   "
   ```

   If codes legitimately contain characters outside the regex (e.g. a new
   punctuation mark used by titles), propose extending
   `course_code_regex.txt` to the user rather than silently stripping/altering
   real course codes — this file is shared across all schools and the
   `main.py` `$` end-marker constraint still applies (no literal `$` inside).

6. **Build and validate the trie:**

   ```
   python3 main.py create-trie "Exact School Name"
   python3 main.py validate-trie "Exact School Name"
   ```

   `create-trie` asserts the gzipped trie is smaller than `codes.json` and
   that the trie round-trips to the exact same set of codes; `validate-trie`
   re-checks the regex and duplicate-free invariants from the on-disk trie.

7. Report final counts (total codes, any regex failures) to the user and stop
   — don't add the school to `schools.json` or touch `README.md` unless asked.

## Notes

- `requirements.txt` already has `requests` and `beautifulsoup4` (bs4);
  no new dependencies needed for HTML scraping.
- Keep per-request politeness in mind (small `sleep` between requests) if a
  school's catalog has many subjects and no rate-limit headers; none of the
  existing scrapers throttle aggressively, so match that norm rather than
  over-engineering retries/backoff.
- `main.py cleanup` removes stray `__pycache__` dirs if one gets created while
  testing.
