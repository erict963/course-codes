# Known Catalog Platforms

Patterns observed across this repo's existing `get_codes.py` scripts, so you
don't have to re-derive selectors for a platform that's already been solved.

## Courseleaf / Acalog (most common)

URL shape: `https://catalog.<school>.edu/courses/` lists subjects (either as
an A-Z index of `<a href="/courses/<prefix>/">`, or an undergrad/grad split
like UF's `/UGRD/courses/` and `gradcatalog.<school>.edu/graduate/courses-az/`).
Each subject page lists every course for that prefix as static HTML — no JS
rendering needed.

Course code extraction, in order of preference:

1. **`data-coursecode` attribute** on the course block div (cleanest — no text
   parsing). Seen at James Madison University:
   ```python
   course_blocks = soup.find_all('div', class_='courseblock')
   codes = [block.get('data-coursecode') for block in course_blocks]
   ```
2. **Title paragraph/span text**, first two whitespace-separated tokens
   (dept + number). Seen at University of Florida (`p.courseblocktitle`) and
   University of North Carolina, Chapel Hill (`span.detail-code`, text ends
   in a trailing `.` that must be stripped):
   ```python
   code_spans = soup.find_all('span', class_='detail-code')
   codes = [' '.join(span.get_text().strip().rstrip('.').split()) for span in code_spans]
   ```

The exact class names (`courseblocktitle` vs `detail-code` vs `course_code`)
vary by Courseleaf theme/version — always confirm with a raw-HTML fetch (see
SKILL.md step 3) rather than assuming one of these.

Penn State (`bulletins.psu.edu`) is a different but similar static-bulletin
style: subject links discovered via
`soup.find_all('a', href=re.compile(r'^/university-course-descriptions'))`,
codes extracted from `div.course_code`.

## PeopleSoft Campus Solutions (Ohio State)

No simple link list — it's a stateful search form. Pattern:
1. GET the search page, scrape `<option>` values for course/campus dropdowns
   and all `<input type="hidden">` fields (contains CSRF-like state tokens).
2. POST the same hidden-field payload plus your search params
   (`OSR_CAT_SRCH_WK_DESCR`, `OSR_CAT_SRCH_WK_CAMPUS`, etc.) for every
   `(course, campus)` combination via `itertools.product`.
3. Parse `span.PSQRYTITLE` out of each response, filtering out the two
   fixed header labels (`'Catalog Search Results'`, `'Search Criteria'`).

This is slow (one request per course-prefix × campus combination) — expect a
long-running script with frequent progress prints.

## Undocumented JSON APIs (Rutgers)

Some schools' public class-search page is itself a thin client over a JSON
API (open devtools Network tab equivalent: check for an API call returning
`application/json` when the search page loads). Rutgers'
`https://classes.rutgers.edu/soc/api/courses.json?year=&term=&campus=` is an
example — prefer this over scraping rendered HTML when found, since it's
faster and less brittle. Rutgers reads the current term and term-picker slots
from its schedule page. It queries each offered term and campus, and the
course feed includes both undergraduate and graduate records.

## Choosing campuses/semesters/terms to query

For term-based sources, discover every offered term from the source at
refresh time and include both undergraduate and graduate courses. Query
each relevant campus when the source requires a campus selection. Mercer
reads the term and campus options from its schedule form and submits each
combination for both levels. Ohio State's catalog search uses subject and
campus filters.

For catalogs with no term selector, use the current catalog or
course-description feed. UCLA uses the Registrar's public course-description
feed across course levels.
