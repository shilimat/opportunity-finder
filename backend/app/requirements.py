"""Reads which degree and how many years of experience a listing asks for.

Only firm requirements count. "Preferred" and "a plus" are skipped, and when the wording is unclear
nothing is reported, because hiding a good listing is worse than missing a requirement.
"""

import re
from functools import lru_cache
from typing import NamedTuple

from .schemas import Opportunity

DEGREES = ["school", "diploma", "bachelor", "master", "phd"]  # lowest first
NAMES = {
    "school": "a high school diploma",
    "diploma": "a college diploma",
    "bachelor": "a bachelor's degree",
    "master": "a master's degree",
    "phd": "a PhD",
}


class Degree(NamedTuple):
    level: str
    flexible: bool = False  # experience can replace it
    study: str = ""  # the highest level a scholarship pays for


# Highest first: "graduate degree" must not also count as a plain degree.
_LEVELS = [
    ("phd", re.compile(r"\bph\.?\s?d\b\.?|\bdoctora(?:l|te)\b|\bpromotion in\b", re.I)),
    ("master", re.compile(
        r"(?<!scrum )\bmaster['’]s\b|(?<!scrum )\bmasters?\s+(?:degree|in|of|or)\b|\bmaster(?:abschluss|studium)\b"
        r"|\bM\.?Sc\b\.?|\bMBA\b|\bM\.?S\.?(?=\s*(?:/|degree|or Ph))|\bMA degree"
        r"|\b(?:advanced|graduate|postgraduate|post-graduate)\s+(?:university\s+)?degree\b", re.I)),
    ("bachelor", re.compile(
        r"\bbachelor(?:['’]?s)?\b|\bB\.?Sc\b\.?|\bB\.?[SA]\.?(?=\s*(?:/|degree|or M))|\bundergraduate degree\b"
        r"|\b(?:university|college|academic|first(?: level)?|relevant|technical|engineering|law|four-year|4-year)\s+"
        r"degree\b|\bdegree\s+(?:in|or|level|required|from)\b|\ba degree\b(?! of)"
        r"|\b(?:abgeschlossenes\s+|ein\s+)(?:\w+-)?studium\b|\b(?:fach)?hochschulabschluss\b", re.I)),
    ("diploma", re.compile(r"\b(?:college|associate|technical|vocational)(?:['’]?s)?\s+(?:diploma|degree)\b", re.I)),
    ("school", re.compile(r"\bhigh[- ]school\b|\bsecondary school\b|\bGED\b", re.I)),
]
# Quick test, since most sentences mention no degree at all.
_MAYBE = re.compile(r"degree|bachelor|master|doctor|diploma|school|studium|abschluss|promotion|ph\.?\s?d|sc\b|mba|ged\b|\b[bm]\.?[sa]\b", re.I)
_SOFT = re.compile(
    r"\b(?:prefer\w*|plus|bonus|nice[- ]to[- ]have|advantage\w*|asset|desir\w+|ideal(?:ly)?|beneficial|welcome"
    r"|helpful|optional|not (?:required|necessary|needed)|no (?:\w+ )?degree|don['’]t need|von vorteil|idealerweise|wünschenswert|kein muss)\b", re.I)
_INSTEAD = re.compile(
    r"\bequivalent\b|\bcomparable\b|\bor (?:\w+ ){0,4}(?:experience|training|background)\b|\bexperience in lieu\b"
    r"|\bvergleichbar\w*|\boder (?:eine )?(?:\w+ ){0,3}ausbildung\b|\bpublished work\b", re.I)
_STUDYING = re.compile(r"\bpursu\w+|\benrol\w*|\bobtaining\b|\bstudents?\b|\bstudying\b|\binternships?\b|\bcandidates? for\b|\btowards?\b|\bteam of\b", re.I)
_NONE = re.compile(r"\bwith or without a degree\b|\bdegree (?:is )?not (?:required|necessary|needed)\b", re.I)
_HOLD = re.compile(r"\bhold\w*|\bhave (?:completed|obtained|earned|an?)\b|\bcompleted\b|\brequired\b|\bmust\b|\bdiploma\b", re.I)
_STUDY = [
    ("phd", re.compile(r"\bph\.?d\b|\bdoctoral\b|\bdoctorate\b", re.I)),
    ("master", re.compile(r"\bmaster(?:['’]?s)?\b|\bM\.?Sc\b|\bMBA\b|\bpost-?graduate\b|\bgraduate scholarships?\b", re.I)),
    ("bachelor", re.compile(r"\bundergrad\w*|\bbachelor(?:['’]?s)?\b|\bUGRAD\b", re.I)),
]

_WORDS = dict(zip("one two three four five six seven eight nine ten twelve fifteen".split(),
                  [*range(1, 11), 12, 15], strict=True))
_NUMBER = rf"(?:\d{{1,2}}|{'|'.join(_WORDS)})"
_YEARS = re.compile(
    rf"(?<![\w.,-])(?P<n>{_NUMBER})(?:\s*\(\d+\))?\s*(?P<plus>\+)?"
    rf"(?:\s*(?:-|–|to|bis|or)\s*{_NUMBER}\s*\+?)?[\s-]*(?:or more\s+)?(?:years?|yrs|jahren?)\b", re.I)
_WORKED = re.compile(r"experience|erfahrung|\bexpertise\b", re.I)
_AT_LEAST = re.compile(r"(?:at least|minimum(?: of)?|min\.?|mindestens)$", re.I)
_MORE_THAN = re.compile(r"(?:over|more than)$", re.I)
_YOU = re.compile(r"\byou\b", re.I)
_ABOUT_THEM = re.compile(r"\b(?:we|our|its|company|spent|(?:over|within|in) the (?:past|last)|founded|retained)\b", re.I)
_ABOUT_YOU = re.compile(r"\b(?:looking for|seeking|you|your|require\w*|need|candidates?|must)\b", re.I)
_ROLE = re.compile(r"^\s+(?:in|as|with)\b", re.I)  # "3-5 years in sales"
_NOT_WORK = re.compile(r"^\W*(?:old|vintage|of age|in a row|ago|history|contract|warranty|with the possibility|of (?:successful )?collaboration)\b", re.I)


@lru_cache(maxsize=5000)
def _clauses(text: str) -> tuple[str, ...]:
    text = re.sub(r"\b(Ph|M|B)\.\s?(D|Sc|S|A)\b\.?", r"\1\2", text)
    # An aside such as "(PhD preferred)" says nothing about the rest.
    text = re.sub(r"\([^()\n]*\)", lambda m: " " if _SOFT.search(m[0]) else m[0], text)
    return tuple(c for c in re.split(r"\n|;|•|(?<=[a-z\d)])[.!?](?=\s|$)", text) if c.strip())


def _lowest(clause: str) -> str:
    found = []
    for level, pattern in _LEVELS:
        if pattern.search(clause):
            found.append(level)
            # Take "degree" along, or "master's degree in" would also count as "degree in".
            clause = re.sub(rf"(?:{pattern.pattern})(?:\s*(?:level\s+)?degree)?", " ", clause, flags=re.I)
    return min(found, key=DEGREES.index) if found else ""


def _degree_in(clause: str) -> Degree | None:
    if not _MAYBE.search(clause) or not _lowest(clause) or _STUDYING.search(clause):
        return None
    if _SOFT.search(clause):
        # "Bachelor's degree, master's preferred" still asks for the first one.
        parts = clause.split(",")
        soft = [p for p in parts if _SOFT.search(p)]
        if any(not _lowest(p) for p in soft):
            return None
        clause = ",".join(p for p in parts if p not in soft)
    level = _lowest(clause)
    return Degree(level, bool(_INSTEAD.search(clause))) if level else None


@lru_cache(maxsize=5000)
def _degree(kind: str, title: str, description: str) -> Degree | None:
    is_work = kind in ("job", "internship")
    if not is_work:
        # Entry is one step below what it pays for.
        levels = [level for level, pattern in _STUDY if pattern.search(title)]
        if levels:
            lowest, *_, highest = sorted([*levels, *levels], key=DEGREES.index)
            return Degree({"phd": "master", "master": "bachelor", "bachelor": "school"}[lowest], study=highest)
    if _NONE.search(description):
        return None
    found = [d for c in _clauses(description) if (is_work or _HOLD.search(c)) and (d := _degree_in(c))]
    if not found:
        return None
    lowest = min(found, key=lambda d: DEGREES.index(d.level))
    return Degree(lowest.level, any(d.flexible for d in found if d.level == lowest.level))


NEARBY = 300  # characters around a number that can say what it means


def _is_minimum(before: str) -> bool:
    """Do the words before a number make it a minimum? One pattern for all of this took seconds on odd texts."""
    end = before.rstrip()[-20:]
    return bool(_AT_LEAST.search(end) or (_MORE_THAN.search(end) and _YOU.search(before)))


@lru_cache(maxsize=5000)
def _years(description: str) -> int | None:
    found = []
    for clause in _clauses(description):
        here = []
        for m in _YEARS.finditer(clause):
            before, after = clause[max(0, m.start() - NEARBY) : m.start()], clause[m.end() : m.end() + NEARBY]
            part = before.rsplit(",", 1)[-1] + m[0] + after.split(",", 1)[0]
            firm = m["plus"] or _is_minimum(before) or (not before.strip(" -*·") and _ROLE.match(after))
            wish = _SOFT.search(part) or re.search(r"experience preferred\W*$", clause, re.I)
            about_them = _ABOUT_THEM.search(before) and not _ABOUT_YOU.search(before)
            if (_WORKED.search(clause) or firm) and not (wish or about_them or _NOT_WORK.match(after)):
                here.append(_WORDS.get(m["n"].lower()) or int(m["n"]))
        if here:
            # "5 years, or 3 with a master's" against "5 years, including 3 as a lead"
            found.append(min(here) if _lowest(clause) else max(here))
    found = [n for n in found if 0 < n <= 20]
    return max(found) if found else None


def degree_for(o: Opportunity) -> Degree | None:
    return _degree(o.kind, o.title, o.description)


def years_for(o: Opportunity) -> int | None:
    return _years(o.description) if o.kind in ("job", "internship") else None
