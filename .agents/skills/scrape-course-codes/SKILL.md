---
name: scrape-course-codes
description: "Add a new school to this course-codes repo by writing its get_codes.py scraper. Use when the user names a school to add/target/scrape next, asks to implement get_codes.py for a school, or asks to extend course_code_regex.txt for codes that fail validation. Covers finding the school's public course catalog, inspecting its HTML/API structure, writing a requests+bs4 scraper matching repo conventions, and validating output with main.py."
---

# Scrape Course Codes for a New School

Adds a new school's course-code scraper to this repo, following the existing
`get_codes.py` conventions so `main.py` can build and validate its trie.

## Course selection

Apply these rules to new and updated scrapers before formatting codes. Prioritize courses likely to generate electronic study materials, especially exams, homework and worked solutions. Judge likelihood from public course descriptions and syllabi. No public download is required. Distinguish inferred availability from verified materials.

- Include undergraduate, graduate and professional degree courses. Include medical electives and clinical rotations with academic assessment.
- For continuing education and noncredit offerings, look for evidence such as online quizzes, graded assignments, problem sets, feedback on exercises, practice exams, answer keys or structured digital coursework. Reading lists, discussion, attendance and a delivery platform alone are weak signals. Evaluate individual offerings in mixed catalogs, including third-party listings.
- Exclude recreational workshops, summer camps, one-off seminars, corporate training without evidence of coursework, and other activities unlikely to produce study materials. A topic list, contact hours or a registration ID alone is insufficient evidence for these offerings.
- Exclude administrative records, billing, transfer or license credit, graduation or cohort registration, and standalone assessments such as placement, proficiency or certification exams. Keep qualifying courses that prepare students for exams.
- Check official descriptions, schedules or curricula when uncertain. Zero credits and unusual codes alone do not decide eligibility. Filter by the specific offering when codes are reused. Record significant borderline decisions and sources in the checkpoint.

For current and future schools, the user approves `<CODE> <SHORT TITLE>` for eligible courses with stable opaque identifiers, e.g. `0531 PRINCIPLES OF MARKET RESEARCH`. Preserve leading zeros and shorten only the title to fit the repository regex. Keep standard subject and number codes unchanged. Exclude transient registration, year or section numbers when no stable course identifier is published. Never infer a course code by stripping section text without independent evidence.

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

2. **Open the public course catalog in Chrome and inspect its network traffic.**
   Find the catalog through the school's site. Open Chrome DevTools → **Network**
   before reloading the page and enable **Preserve log**. Use the catalog as a
   student would. Open a subject, change a term or level when offered, and
   advance a page. Check **Fetch/XHR** for data requests and **Doc** for
   server-rendered pages and form submissions.
   For schools with multiple locations, check the school's official campus list
   and compare it with the catalog's scope. If the school publishes separate
   campus catalogs, include each campus catalog and any supplements that update
   course offerings. Verify coverage for each campus before deduplicating codes.

3. **Verify the source and response before writing code.** Find a known course
   code in the Network request's **Response**. Inspect **Headers** and **Payload**
   for the URL, method, query parameters or form fields, and how pagination
   works. For HTML, inspect the rendered course row in **Elements** and look for
   a stable attribute such as `data-coursecode`. See
   [platform examples](./references/platforms.md) for common structures.
   Reproduce the minimum public request with Python `requests` and compare the
   returned codes and pagination with Chrome. If direct HTTP returns a challenge,
   an empty body, or a different payload, check for a public API or official
   catalog download and verify its coverage against the browser. Record the
   difference if a source only works in Chrome. Prefer `requests` whenever it
   returns the complete catalog. Use Python Playwright for sources that require
   browser execution and lack an equivalent public HTTP source. Verify a live
   refresh and document any browser installation steps.

   If direct HTTP or headless Chrome returns HTTP 403 for a public catalog,
   retry the same URL in a fresh, headed session with installed Google Chrome
   (`playwright.chromium.launch(channel='chrome', headless=False)`). Check the
   catalog index and follow its download link in that session. LA Valley's
   index and PDF worked this way. Put the verified browser flow in the school's
   `get_codes.py` and test it through `main.py refresh`. If headed Chrome also
   fails, check official alternate sources and verify their coverage before
   marking catalog access blocked.

4. **Write `get_codes.py`** using the shared template in
   [./references/script-template.py](./references/script-template.py):
   - Expose `fetch_codes() -> list[str]` and perform network requests inside
     that function. Use the shared `_common.scraper_http.request()` helper for direct
     HTTP requests.
   - Return course identifiers in the school's established format. Refresh
     handles sorting, deduplication, and artifact generation.
   - Apply [course selection](#course-selection) before requesting identifier review.
     Preserve standard codes. Apply the standing approval above to eligible opaque codes.
     Request review before changing the regex for an unsupported official identifier.
     Excluded offerings do not block onboarding.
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
