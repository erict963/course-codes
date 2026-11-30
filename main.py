import argparse
import gzip
import json
import os
import shutil
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

with open('course_code_regex.txt', 'r', encoding='utf-8') as f:
    COURSE_CODE_REGEX = f.read().strip()
assert '$' not in COURSE_CODE_REGEX[1:-1], "Regex cannot contain $ as it is used as end marker in trie"

COURSE_CODES_SCRIPT_NAME = 'get_codes.py' # First, implement get_codes.py for a school
COURSE_CODES_SCRIPT_OUTPUT_NAME = 'codes.json' # Next, run get_codes.py to produce this
COURSE_CODES_TRIE_OUTPUT_NAME = 'codes_trie.json' # Finally, run create_trie to produce this
GZIP_TRIE_NAME = COURSE_CODES_TRIE_OUTPUT_NAME + '.gz'
REFRESH_TIMEOUT_SECONDS = 1800

class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_end = False

class Trie:
    END_MARKER = '$'
    
    def __init__(self):
        self.root = TrieNode()

    def insert(self, code):
        node = self.root
        for char in code:
            if char not in node.children:
                node.children[char] = TrieNode()
            node = node.children[char]
        node.is_end = True

    def build(self, codes):
        for code in codes:
            self.insert(code)

    def to_dict(self, node=None):
        if node is None:
            node = self.root
        result = {}
        if node.is_end:
            result[self.END_MARKER] = True
        for char, child in node.children.items():
            result[char] = self.to_dict(child)
        return result

    @staticmethod
    def from_dict(d):
        trie = Trie()
        trie.root = Trie._dict_to_trie(d)
        return trie

    @staticmethod
    def _dict_to_trie(d):
        node = TrieNode()
        if Trie.END_MARKER in d:
            node.is_end = True
        for char, child_dict in d.items():
            if char != Trie.END_MARKER:
                node.children[char] = Trie._dict_to_trie(child_dict)
        return node

    def search(self, node=None, prefix='', results=None):
        if results is None:
            results = []
        if node is None:
            node = self.root
        if node.is_end:
            results.append(prefix)
        for char, child in node.children.items():
            self.search(child, prefix + char, results)
        return results

def list_schools():
    return sorted(
        x for x in os.listdir('.') 
        # skip directories that start with '.' or '_' and common non-school directories
        if os.path.isdir(x) and not x.startswith(('.', '_')) and x not in ('__pycache__', 'env', 'node_modules')
    )


def validate_school_registry():
    entries = json.loads(Path('canvas-urls.json').read_text(encoding='utf-8'))
    if not isinstance(entries, list) or not entries:
        raise ValueError('canvas-urls.json must contain a nonempty array.')

    names = set()
    rows = set()
    origins = {}
    for index, entry in enumerate(entries, start=1):
        location = f'canvas-urls.json entry {index}'
        if not isinstance(entry, dict) or entry.keys() != {'school', 'url'}:
            raise ValueError(f'{location} must have exactly "school" and "url" fields.')
        school, url = entry['school'], entry['url']
        if (
            not isinstance(school, str) or not school or school != ' '.join(school.split())
            or school.startswith(('.', '_')) or '/' in school or '\\' in school
        ):
            raise ValueError(f'{location} must use a valid school folder name without a prefix.')
        if not isinstance(url, str) or not url or url != url.strip():
            raise ValueError(f'{location} must have a nonempty URL or // note.')
        if url.startswith('//'):
            if not url.startswith('// ') or not url[3:].strip():
                raise ValueError(f'{location} must use "// " followed by note text.')
        else:
            parsed = urlsplit(url)
            if (
                not parsed.hostname or url != f'https://{parsed.hostname}'
                or not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)+', parsed.hostname)
            ):
                raise ValueError(f'{location} must use a bare HTTPS Canvas origin.')
        if (school, url) in rows:
            raise ValueError(f'{location} duplicates the {school!r} entry for {url!r}.')
        if not url.startswith('//'):
            if url in origins:
                raise ValueError(f'{location} repeats Canvas origin {url!r} from entry {origins[url]}.')
            origins[url] = index
        rows.add((school, url))
        names.add(school)

    active = list_schools()
    disabled = [
        folder.name for folder in Path('.').glob('_*')
        if folder.is_dir() and any(
            (folder / file).is_file()
            for file in (COURSE_CODES_SCRIPT_NAME, COURSE_CODES_SCRIPT_OUTPUT_NAME, GZIP_TRIE_NAME)
        )
    ]
    for folder in sorted([*active, *disabled]):
        school = folder.removeprefix('_')
        if school not in names:
            raise ValueError(f'School folder {folder!r} must match a school in canvas-urls.json.')
        if folder in disabled and school in active:
            raise ValueError(f'Both {school!r} and {folder!r} exist. Keep one school folder.')
    for school in active:
        for file in (COURSE_CODES_SCRIPT_NAME, COURSE_CODES_SCRIPT_OUTPUT_NAME, GZIP_TRIE_NAME):
            if not (Path(school) / file).is_file():
                raise ValueError(f'Active school {school!r} is missing {file}.')

    exported = json.loads(Path('schools.json').read_text(encoding='utf-8'))
    if exported != active:
        raise ValueError('schools.json differs from the active folders. Run python3 main.py list-schools > schools.json.')
    print(f'Validated {len(active)} active schools, {len(disabled)} disabled schools and {len(names)} Canvas registry schools.')


def create_school(school_name: str):
    os.makedirs(school_name, exist_ok=True)
    with open(os.path.join(school_name, COURSE_CODES_SCRIPT_NAME), 'w') as f:
        f.write('def fetch_codes() -> list[str]:\n    raise NotImplementedError\n')
    print(f"Created directory and placeholder for {school_name}")


def create_trie(school_name: str):
    path = os.path.join(school_name, COURSE_CODES_SCRIPT_OUTPUT_NAME)
    if not os.path.exists(path):
        print(f"No {COURSE_CODES_SCRIPT_OUTPUT_NAME} found for {school_name}. Please run/implement {COURSE_CODES_SCRIPT_NAME} first.")
        return

    with open(path, 'r', encoding='utf-8') as f:
        codes = json.load(f)

    print(f"Original number of codes: {len(codes)}")

    trie = Trie()
    trie.build(codes)

    trie_dict = trie.to_dict()

    with open(os.path.join(school_name, COURSE_CODES_TRIE_OUTPUT_NAME), 'w', encoding='utf-8') as f:
        json.dump(trie_dict, f)

    with gzip.open(os.path.join(school_name, COURSE_CODES_TRIE_OUTPUT_NAME + '.gz'), 'wt', encoding='utf-8') as f:
        json.dump(trie_dict, f)

    # Compare file sizes
    original_size = os.path.getsize(os.path.join(school_name, COURSE_CODES_SCRIPT_OUTPUT_NAME))
    trie_size = os.path.getsize(os.path.join(school_name, COURSE_CODES_TRIE_OUTPUT_NAME))
    trie_gz_size = os.path.getsize(os.path.join(school_name, 
                                                COURSE_CODES_TRIE_OUTPUT_NAME + '.gz'))

    print(f"\nFile sizes:")
    print(f"Original JSON: {original_size:,} bytes")
    print(f"Trie JSON: {trie_size:,} bytes")
    print(f"Trie JSON (gzipped): {trie_gz_size:,} bytes")
    print(f"\nSpace savings:")
    print(f"Trie vs Original: {(1 - trie_size/original_size)*100:.1f}%")
    print(f"Trie+gzip vs Original: {(1 - trie_gz_size/original_size)*100:.1f}%")
    assert trie_gz_size < original_size, "Gzipped trie is not smaller than original!"

    # Verify reconstruction works
    reconstructed_trie = Trie.from_dict(trie_dict)
    reconstructed = reconstructed_trie.search()
    print(f"\nVerification: {len(reconstructed)} codes reconstructed")
    assert sorted(reconstructed) == sorted(codes), "Reconstructed codes do not match original!"
    # # find which reconstructed codes are not in original
    # from collections import Counter
    # original_counter = Counter(codes)
    # print([x for x in reconstructed if original_counter[x] >1])
    

def validate_trie(school_name: str):
    path = os.path.join(school_name, COURSE_CODES_TRIE_OUTPUT_NAME + '.gz')
    if not os.path.exists(path):
        print(f"No {COURSE_CODES_TRIE_OUTPUT_NAME + '.gz'} found for {school_name}. Please run/implement {COURSE_CODES_SCRIPT_NAME} and create_trie first.")
        return
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        trie_dict = json.load(f)
    trie = Trie.from_dict(trie_dict)
    codes = trie.search()

    # first, ensure that COURSE_CODES_SCRIPT_OUTPUT_NAME is in sync with trie
    output_path = os.path.join(school_name, COURSE_CODES_SCRIPT_OUTPUT_NAME)
    if not os.path.exists(output_path):
        print(f"No {COURSE_CODES_SCRIPT_OUTPUT_NAME} found for {school_name}. Please run/implement {COURSE_CODES_SCRIPT_NAME} first.")
        return
    with open(output_path, 'r', encoding='utf-8') as f:
        codes_json = json.load(f)
    if sorted(codes) != sorted(codes_json):
        from collections import Counter
        codes_counter = Counter(codes)
        codes_json_counter = Counter(codes_json)
        only_in_trie = [code for code in codes if codes_counter[code] > codes_json_counter[code]]
        only_in_json = [code for code in codes_json if codes_json_counter[code] > codes_counter[code]]
        print(f"Codes only in trie ({len(only_in_trie)}):")
        for code in only_in_trie:
            print(f"  {code}")
        print(f"Codes only in JSON ({len(only_in_json)}):")
        for code in only_in_json:
            print(f"  {code}")
        raise ValueError(f"Codes in {COURSE_CODES_SCRIPT_OUTPUT_NAME} do not match codes in trie for {school_name}.")

    # validate course_code regex match
    non_matching = [code for code in codes if not re.fullmatch(COURSE_CODE_REGEX, code)]
    if non_matching:
        print(f"Codes not matching regex {COURSE_CODE_REGEX}:")
        for code in non_matching:
            print(f"  {code}")
        raise ValueError(f"Found {len(non_matching)} codes not matching regex {COURSE_CODE_REGEX}.")
    
    # validate no duplicates
    if len(codes) != len(set(codes)):
        raise ValueError(f"Found duplicates in codes for {school_name}.")
    
    print(f"All {len(codes)} codes match the regex {COURSE_CODE_REGEX}.")
    # print(f"Unique characters in codes for {school_name}: {sorted(set(''.join(codes)))}")
    # print([x for x in codes if '-' in x])


def validate_all():
    schools = list_schools()
    for school in schools:
        print(f"Validating trie for {school}...")
        validate_trie(school)
    print("All tries validated successfully.")


def refresh_school(school_name: str):
    school = Path(school_name)
    if school.name != school_name or school_name in ('.', '..'):
        raise ValueError("Provide a school directory name.")
    script = school / COURSE_CODES_SCRIPT_NAME
    if not script.is_file():
        raise FileNotFoundError(script)

    # Isolate each fetch so a timeout cannot interrupt artifact publication.
    with TemporaryDirectory(prefix='.refresh-', dir=school) as temporary_dir:
        staging = Path(temporary_dir)
        json_path = staging / COURSE_CODES_SCRIPT_OUTPUT_NAME
        subprocess.run(
            [
                sys.executable, '-u', '-c',
                "import json, runpy, sys\n"
                "fetch_codes = runpy.run_path(sys.argv[1])['fetch_codes']\n"
                "codes = fetch_codes()\n"
                "if not isinstance(codes, list):\n"
                "    raise TypeError('fetch_codes() must return a list')\n"
                "with open(sys.argv[2], 'w', encoding='utf-8') as output:\n"
                "    json.dump(codes, output)\n",
                str(script.resolve()), str(json_path.resolve()),
            ],
            stdin=subprocess.DEVNULL,
            timeout=REFRESH_TIMEOUT_SECONDS,
            check=True,
        )

        raw_codes = json.loads(json_path.read_text(encoding='utf-8'))
        if not isinstance(raw_codes, list) or not raw_codes:
            raise ValueError("fetch_codes() must return a nonempty list of course codes.")
        invalid = [
            code for code in raw_codes
            if not isinstance(code, str) or not re.fullmatch(COURSE_CODE_REGEX, code)
        ]
        if invalid:
            raise ValueError(f"{len(invalid)} invalid course codes, first examples: {invalid[:5]!r}")
        codes = sorted(set(raw_codes))
        json_path.write_text(json.dumps(codes, indent=4, ensure_ascii=False) + '\n', encoding='utf-8')

        trie = Trie()
        trie.build(codes)
        trie_json = json.dumps(trie.to_dict(), separators=(',', ':')).encode('utf-8')
        trie_path = staging / GZIP_TRIE_NAME
        with trie_path.open('wb') as output:
            with gzip.GzipFile(filename='', fileobj=output, mode='wb', mtime=0) as compressed:
                compressed.write(trie_json)
        with gzip.open(trie_path, 'rt', encoding='utf-8') as compressed:
            reconstructed = Trie.from_dict(json.load(compressed)).search()
        if sorted(reconstructed) != codes:
            raise ValueError("Generated trie does not match the course codes.")

        changed = publish_refresh(school, staging, (json_path, trie_path))
        status = 'updated' if changed else 'unchanged'
        print(f"{school_name}: {status} ({len(codes)} codes)", flush=True)
        return changed


def publish_refresh(school: Path, staging: Path, artifacts: tuple):
    pending = []
    for artifact in artifacts:
        destination = school / artifact.name
        backup = None
        if destination.exists():
            if destination.read_bytes() == artifact.read_bytes():
                continue
            backup = staging / (artifact.name + '.previous')
            shutil.copyfile(destination, backup)
        pending.append((artifact, destination, backup))

    published = []
    try:
        for artifact, destination, backup in pending:
            artifact.replace(destination)
            published.append((destination, backup))
    except OSError:
        for destination, backup in reversed(published):
            if backup is None:
                destination.unlink()
            else:
                backup.replace(destination)
        raise
    return bool(pending)


def refresh_schools(schools):
    updated = unchanged = failed = 0
    for school in schools:
        print(f"Refreshing {school}...", flush=True)
        try:
            changed = refresh_school(school)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            if isinstance(error, subprocess.TimeoutExpired):
                error = f"Scraper timed out after {error.timeout} seconds."
            elif isinstance(error, subprocess.CalledProcessError):
                error = f"Scraper exited with status {error.returncode}."
            print(f"{school}: refresh failed: {error}", file=sys.stderr, flush=True)
            failed += 1
        else:
            if changed:
                updated += 1
            else:
                unchanged += 1
    print(f"Refresh summary: {updated} updated, {unchanged} unchanged, {failed} failed.")
    return int(failed > 0)


def diff_codes(base: str):
    revision = subprocess.check_output(
        ['git', 'rev-parse', '--verify', '--end-of-options', f'{base}^{{tree}}'],
        text=True,
    ).strip()
    tracked = subprocess.check_output(
        ['git', 'ls-tree', '-r', '-z', '--name-only', revision],
        text=True,
    ).split('\0')
    baseline_paths = {
        Path(path) for path in tracked
        if path.count('/') == 1 and path.endswith('/' + COURSE_CODES_SCRIPT_OUTPUT_NAME)
    }
    current_paths = set(Path('.').glob(f'*/{COURSE_CODES_SCRIPT_OUTPUT_NAME}'))
    rows = []
    for path in baseline_paths | current_paths:
        before = set(json.loads(subprocess.check_output(
            ['git', 'show', f'{revision}:{path.as_posix()}'],
        ))) if path in baseline_paths else set()
        after = set(json.loads(path.read_text(encoding='utf-8'))) if path in current_paths else set()
        rows.append((path.parent.name, len(before), len(after), len(after - before), len(before - after)))

    print('| School | Previous | Refreshed | Added | Removed |')
    print('|---|---:|---:|---:|---:|')
    for school, previous, refreshed, added, removed in sorted(
        rows, key=lambda row: (-(row[3] + row[4]), row[0].casefold()),
    ):
        label = school.lstrip('_').replace('|', r'\|')
        print(f'| {label} | {previous:,} | {refreshed:,} | {added:,} | {removed:,} |')


# python main.py list-schools 
# python main.py create-school "New School"
# python main.py create-trie "New School"

def main():
    parser = argparse.ArgumentParser(description="Manage course codes.")
    subparsers = parser.add_subparsers(dest='command')

    subparsers.add_parser('list-schools', help='List all schools with course code data.')
    subparsers.add_parser('validate-schools', help='Validate the Canvas registry and generated school list.')

    create_school_parser = subparsers.add_parser('create-school', help='Create a new school.')
    create_school_parser.add_argument('school_name', type=str, help='Name of the school to create.')

    create_trie_parser = subparsers.add_parser('create-trie', help='Create trie for a school.')
    create_trie_parser.add_argument('school_name', type=str, help='Name of the school to create trie for.')

    validate_trie_parser = subparsers.add_parser('validate-trie', help='Validate trie for a school.')
    validate_trie_parser.add_argument('school_name', type=str, help='Name of the school to validate trie for.')

    subparsers.add_parser('validate-all', help='Validate tries for all schools.')
    refresh_parser = subparsers.add_parser('refresh', help='Fetch and rebuild artifacts for one school.')
    refresh_parser.add_argument('school_name')
    subparsers.add_parser('refresh-all', help='Refresh all discovered school scrapers.')
    diff_parser = subparsers.add_parser('diff-codes', help='Print a Markdown table of course-code changes.')
    diff_parser.add_argument('--base', default='HEAD', help='Compare working-tree snapshots with this Git ref.')

    args = parser.parse_args()
    if args.command == 'create-school':
        create_school(args.school_name)
    elif args.command == 'create-trie':
        create_trie(args.school_name)
    elif args.command == 'validate-trie':
        validate_trie(args.school_name)
    elif args.command == 'list-schools':
        schools = list_schools()
        print(json.dumps(schools, indent=2))
    elif args.command == 'validate-schools':
        try:
            validate_school_registry()
        except (OSError, ValueError) as error:
            print(f'School registry validation failed: {error}', file=sys.stderr)
            return 1
    elif args.command == 'validate-all':
        validate_all()
    elif args.command == 'refresh':
        return refresh_schools([args.school_name])
    elif args.command == 'refresh-all':
        return refresh_schools([
            school for school in list_schools()
            if (Path(school) / COURSE_CODES_SCRIPT_NAME).is_file()
        ])
    elif args.command == 'diff-codes':
        try:
            diff_codes(args.base)
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            print(f'Could not compare course codes: {error}', file=sys.stderr)
            return 1
    else:
        parser.print_help()
                        
if __name__ == '__main__':
    sys.exit(main())
