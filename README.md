## Setup

```
python3 -m venv env
source env/bin/activate
pip install -r requirements.txt
```

## Development

`canvas-urls.json` is the manually maintained school and Canvas registry.
Each row has a `school` and `url`. Use a bare HTTPS Canvas origin, with no
trailing slash. Schools can have multiple origins. For a school without a
verified Canvas origin, use a `// ` note in the `url` field. A registry entry
can exist before its scraper is ready.

`schools.json` is generated from active folders. CI checks that it matches
the folders, every school folder matches a registry name, and active schools
have valid course-code artifacts. Prefix a folder with `_` to exclude it
from `schools.json`. Keep its Canvas entry under the unprefixed school name.
The disabled folder can retain its `codes.json` and gzipped trie. Regenerate
`schools.json` whenever active folders change.

### Add a school

1. Find the school in `canvas-urls.json` or add its entry manually. Use its
   exact registry name for the folder.

   ```
   python3 main.py create-school "New School Name"
   ```

2. Open the public catalog in Chrome and inspect DevTools → **Network** while
   loading listings, changing filters, and advancing pages. Verify the data
   source before implementing `fetch_codes() -> list[str]` in the school's
   `get_codes.py`. Put network requests inside the function and raise an error
   if the scrape fails. The shared refresh command writes the artifacts.
   See the [scraper skill](.agents/skills/scrape-course-codes/SKILL.md) for the
   source discovery workflow.

3. Refresh the school, regenerate the active-school list, and run the checks.

   ```sh
   python3 main.py refresh "New School Name"
   python3 main.py list-schools > schools.json
   python3 main.py validate-schools
   python3 main.py validate-trie "New School Name"
   ```

   Include both artifacts, the scraper, and the updated registry files in
   the same PR.

### Canvas feed migration

After this registry is published on `main`, point the Canvas consumers at
[the course-codes Canvas feed](https://raw.githubusercontent.com/erict963/course-codes/refs/heads/main/canvas-urls.json).
The feed uses the existing array of `{school, url}` records. Retire the
standalone Canvas repository after the desktop importer, EduSaver backend,
and EduSaver support link have switched.

**TODO:** Support the many-to-many relationship between schools and Canvas
origins. A Canvas origin can serve multiple schools, and a school can use
multiple Canvas origins. Consider one record per unique origin with a
`schools` array, and coordinate the feed change with existing consumers.

```json
[
  { "url": "https://canvas.pitt.edu", "schools": ["University Of Pittsburgh"] },
  {
    "url": "https://pittprofessional.instructure.com",
    "schools": ["University Of Pittsburgh"],
    "label": "Pitt Professional"
  },
  {
    "url": "https://lrccd.instructure.com",
    "schools": ["Sacramento City College", "Cosumnes River College", "American River College"]
  }
]
```

## Refresh existing schools

```sh
python3 main.py refresh "School Name"
python3 main.py refresh-all
```

Run these commands from the repository root. Each scraper runs in a subprocess
with no interactive input and a 30-minute timeout. Refresh requires a
nonempty list of valid codes, sorts and deduplicates it, and verifies the
compressed trie before replacing the checked-in artifacts. Repeat runs with
identical results leave the generated files untouched.

`refresh-all` uses the school-directory discovery rules from `list-schools`
and runs each directory containing a scraper. It continues after a school's
failure and exits with a nonzero status if any school failed. Underscore-prefixed
directories are excluded from the batch. Refresh Mercer explicitly with
`python3 main.py refresh "_Mercer University"`.

Scrapers prefer `requests` when direct HTTP returns the complete catalog.
Use Python Playwright when the catalog requires browser execution and has
no equivalent public HTTP source.

Some schools use Python Playwright. After installing
`requirements.txt`, run `python3 -m playwright install chromium --no-shell`
once to install the browser.

Coverage comes from the scraper. For term-based sources, the intended coverage
is every offered term option for both undergraduate and graduate courses, with
terms discovered from the source each run. UCLA uses the Registrar’s current course
descriptions across course levels.
For schools with multiple campuses, verify that the source covers every campus
listed by the school. Where catalogs are published separately, combine all campus
catalogs and course catalog supplements into the school's code list.

## Helpers

### Course-code changes for a pull request

```sh
python3 main.py diff-codes --base origin/main
```

The command prints a Markdown table comparing the working tree’s course-code
sets with the given Git ref. It sorts schools by total additions and removals.
Omit `--base` to compare with `HEAD`, such as after a local refresh.

### List Schools

```
python3 main.py list-schools
```
