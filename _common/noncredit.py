"""Select instructional offerings using evidence in each public course profile."""

import re
import unicodedata

# A schedule or subject list alone is not evidence of assigned work.
INSTRUCTION = re.compile(
    r"\b(?:assignments?|homework|coursework|quizzes|quiz|problem sets?|case studies|"
    r"worksheets?|study guides?|lecture notes|handouts?|practice (?:questions|tests?|exams?)|"
    r"(?:classroom|practical|hands.on|interactive|class|training|practice|group|lab|"
    r"role.play(?:ing)?|writing|simulation|programming) exercises?|"
    r"hands.on (?:clinical training|participation|coding projects?|design exercises?)|"
    r"(?:completion of exercises|exercises will reinforce|activities and lecture|actual [A-Z]+ questions)|"
    r"(?:written|final|midterm|comprehensive) exam(?:ination)?s?|"
    r"(?:weekly|recorded|online|video|classroom|interactive|live) lectures?|"
    r"lectures|(?:course|learning|training|online|interactive) modules?|"
    r"(?:capstone|final|class|course) projects?|(?:practice|computer|hands.on) labs?|"
    r"(?:required|assigned|weekly) readings?|exam (?:prep|preparation) course)\b",
    re.I,
)
EXCLUDED = re.compile(
    r"\b(?:summer camps?|day camps?|summer youth|summer enrichment|summer academy|"
    r"webinar|one.day workshop|one.time seminar|information(?:al)? session|orientation|cancelled|canceled|"
    r"registration fee|membership fee|conference|symposium|field trip|"
    r"placement test|placement exam|recreational|lunch (?:and|&) learn)\b|"
    r"\b(?:examination|exam|test)(?: only)?$",
    re.I,
)
NEGATED = re.compile(
    r"\b(?:no|without|not required to complete|does not include)\b[^.;:]{0,55}$", re.I,
)


def instructional(title, description, *, extra_evidence=None):
    if EXCLUDED.search(title):
        return False
    # Faculty biographies can mention lectures taught elsewhere.
    description = re.split(r'\b(?:instructor bio|speaker bio|about the (?:instructor|speaker))',
                           description, maxsplit=1, flags=re.I)[0]
    if re.search(r'\b(?:campers|workshop has been cancel+ed|one.time seminar)\b', description, re.I):
        return False
    patterns = (INSTRUCTION, extra_evidence) if extra_evidence else (INSTRUCTION,)
    for pattern in patterns:
        for evidence in pattern.finditer(description):
            before = description[:evidence.start()]
            after = description[evidence.end():]
            if NEGATED.search(before) or re.match(r' (?:are |is )?not required', after, re.I):
                continue
            return True
    return False


def titled_code(code, title):
    """Keep whole words when shortening an opaque identifier to the trie limit."""
    text = unicodedata.normalize('NFKD', title.replace('–', '-').replace('’', "'"))
    text = text.encode('ascii', 'ignore').decode().upper()
    text = ' '.join(re.sub(r"[^A-Z0-9& :.,/()_+-]", ' ', text.replace("'", '')).split())
    result = f'{code} {text}'
    if len(result) > 50:
        result = result[:51].rsplit(' ', 1)[0].rstrip(' :.,/-')
    if not result.startswith(code + ' ') or not result.strip().removeprefix(code).strip():
        raise ValueError(f'Cannot format {code!r} with title {title!r}')
    return result
