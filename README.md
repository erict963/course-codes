## Setup

```
python3 -m venv env
source env/bin/activate
pip install -r requirements.txt
```

## Development

Steps to add a new school:

0. Create a new folder with the exact name of the school (e.g., `New School Name`).

   ```
   python3 main.py create-school "New School Name"
   ```

1. Implement `fetch_codes() -> list[str]` in the school's `get_codes.py`. Put network requests inside the function and raise an error if the scrape fails. The shared refresh command writes the artifacts.

2. Fetch and validate the codes, then generate both artifacts.

   ```
   python3 main.py refresh "New School Name"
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

Coverage comes from the scraper. For term-based sources, the intended coverage
is every offered term option for both undergraduate and graduate courses, with
terms discovered from the source each run. UCLA uses the Registrar’s current course
descriptions across course levels.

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
