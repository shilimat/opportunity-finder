"""Can someone from this country take this opportunity? Reads what the listing itself says."""

import re
from functools import lru_cache
from typing import Literal, NamedTuple

from .countries import CAPITALS, covers, in_capital, names, people_in, places_in
from .schemas import Opportunity

# Companies whose own pages say they don't take people from a country, whatever their ads say.
# Checked by hand on 2026-12-28.
CLOSED = {
    "Ethiopia": {
        "micro1": "micro1 says it can't hire people who live in Ethiopia",
        "mindrift": "Mindrift has paused new sign-ups from Ethiopia",
        "toloka": "Toloka has paused new sign-ups from Ethiopia",
        "mercor": "Mercor says it can't hire or pay people in Ethiopia",
        "outlier": "Ethiopia isn't on Outlier's list of countries",
    },
}

LISTED_FOR = "Listed for: "
NOT_STATED = "Not stated"
COUNTRY_LIST = "Eligible countries: "
# Rules that institutions.py writes, one per line, for employers that say exactly whom they recruit.
ANY_COUNTRY = "Recruits from any country"
OWN_VISA = "Recruits from any country, without help with visas"
NATIONALS = "Recruits nationals of: "
LOCAL = "Recruits locally in: "
NOT_NATIONALS = "Doesn't recruit nationals of: "
PERHAPS_NOT_NATIONALS = "May not recruit nationals of: "
ASK = "Recruitment rule not stated"

ANYONE = re.compile(
    r"from (?:anywhere|(?:all )?around|across|all over|all parts of) (?:in )?the (?:world|globe)|no geographic(?:al)? restriction"
    r"|(?:any|all) (?:country|countries|nationality|nationalities)|open to everyone|open worldwide"
    r"|international (?:students|applicants|candidates|researchers|scholars)"
    r"|(?:applicants|candidates|students|people|innovators|thinkers|contractors|freelancers)\b[^.]{0,30}\b(?:worldwide|globally)",
    re.IGNORECASE,
)
# A sentence about who may apply, as opposed to one that happens to name a country.
RULE = re.compile(
    r"\bcitizens?\b|\bcitizenship\b|\bnationals\b|\bnational of\b|\bnationality\b|\bresidents?\b|\breside\b"
    r"|\bpassport|\b(?:right|eligible|authori[sz]ed|authori[sz]ation|permit(?:ted)?) to (?:live and )?work\b"
    r"|\bmust (?:currently )?(?:be |live )(?:\w+ )?(?:based |located |living )?in\b|\b(?:based|located|living|working) in\b"
    r"|\b(?:students|applicants|candidates|professionals|people|individuals|women|youth|graduates|leaders|teams) (?:from|in)\b"
    r"|\bmember states?\b|\beligible countr|\bopen to\b",
    re.IGNORECASE,
)
STRICT = re.compile(
    r"\bmust\b|\bonly\b|\bneed to\b|\brequired\b|\bright to\b|authori[sz]|eligible to|citizen|\bmember states?\b"
    r"|\b(?:students|applicants|candidates|professionals|people|individuals|women|youth|graduates|leaders) (?:[\w ]{0,25} )?from\b",
    re.IGNORECASE,
)
# Where applicants have to live, said without "must" or "only": "currently residing in the UK", "- Based in Paris".
_LIVES = r"(?:residing|resident|living|based|located) in\b"
LIVES = re.compile(
    r"\bcurrently (?:residing|living) in\b"
    r"|\b(?:candidates|applicants|people|professionals|individuals|speakers|contractors|freelancers)"
    rf" (?:who are |who're )?(?:currently )?{_LIVES}"
    rf"|^[^\w\s]+\s*(?:currently )?{_LIVES}|^(?:currently )?{_LIVES}[^.]{{0,40}}\.?$",
    re.IGNORECASE,
)
# Such a sentence is no rule when it is about pay, a wish, or who is left out.
NO_RULE = re.compile(
    r"\bsalary|\bpay\b|\bcompensation|\brange\b|[$€£]|\bprefer|\bideal|\bif you\b|\bnotice\b|\bunable\b|\bcannot\b|n't\b"
    r"|\banywhere\b|\bworldwide\b|\bglobal",
    re.IGNORECASE,
)
NEGATED = re.compile(r"(?:\bnot\b|\bnon-|\boutside\b|\bexcept|\bexclud|\bother than\b|\boptional)[^.;]{0,30}$", re.IGNORECASE)
NO_VISA = re.compile(
    r"(?:\bnot?\b|n't\b|unable|cannot|without)[^.\n]{0,50}(?:visa|sponsor|relocation)"
    r"|(?:visa|sponsorship)[^.\n]{0,40}\b(?:not|isn't|aren't) (?:available|offered|provided|possible)",
    re.IGNORECASE,
)
VISA = re.compile(
    r"visa (?:sponsorship|support|assistance)|sponsor (?:your |a |work )*visa|relocation (?:support|package|assistance)"
    r"|(?:help|support|assist)\w* (?:you )?(?:to |with )?(?:relocat|your relocation)",
    re.IGNORECASE,
)


class Access(NamedTuple):
    status: Literal["yes", "no", "unknown"]
    note: str


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"\n|(?<=[.!?;]) ", text) if s.strip()]


def extract(text: str) -> str:
    """The parts of a post that say who can apply."""
    lines, kept, listing = sentences(text), [], 0
    for line in lines:
        places = places_in(line)
        if listing and places and len(line) < 80:
            kept.append(COUNTRY_LIST + line)
            continue
        listing = max(listing - 1, 0)
        if re.search(r"(?:following|participating|eligible|listed)[\w ]* countries", line, re.IGNORECASE):
            listing = 4  # the names usually follow, one per line
        if len(line) < 500 and (ANYONE.search(line) or ((RULE.search(line) or LIVES.search(line)) and (places or people_in(line)))):
            kept.append(line)
    return "\n".join(dict.fromkeys(kept))[:4000]


def _named(places, limit: int = 3) -> str:
    more = len(places) - limit
    return ", ".join(places[:limit]) + (f" and {more} more" if more > 0 else "")


def _from_text(title: str, text: str, country: str, strict: bool) -> Access | None:
    aimed_at = people_in(title)
    if aimed_at:
        if covers(aimed_at, country):
            return Access("yes", f"For applicants from {_named(aimed_at)}")
        return Access("no", f"Only for applicants from {_named(aimed_at)}")

    listed = [p for line in text.splitlines() if line.startswith(COUNTRY_LIST) for p in places_in(line)]
    if len(listed) > 2:  # an explicit list settles it
        if covers(listed, country):
            return Access("yes", f"{country} is on its list of countries")
        return Access("no", f"{country} isn't on its list: {_named(listed)}")

    anyone, others, hosts = False, [], []
    for line in sentences(text):
        if line.startswith(LISTED_FOR):
            continue
        welcomes_all = ANYONE.search(line) is not None
        anyone = anyone or welcomes_all
        lives = LIVES.search(line) is not None and not NO_RULE.search(line)
        firm = lives or STRICT.search(line) is not None
        if not (lives or RULE.search(line)) or (strict and not firm):
            continue
        named = [p for p in (*places_in(line), *people_in(line)) if not _negated(line, p)]
        if covers(named, country):
            return Access("yes", f"Open to applicants from {_named([p for p in named if covers([p], country)])}")
        if not welcomes_all and (firm or people_in(line)):
            others += named
        else:
            hosts += named  # may just be where it takes place
    others = list(dict.fromkeys(others))
    if others and anyone:
        return Access("unknown", f"Mentions {_named(others)}, so check the rules")
    if others:
        return Access("no", f"Only for applicants from {_named(others)}")
    if anyone:
        return Access("yes", "Open to applicants from any country")
    return Access("unknown", f"Mentions {_named(list(dict.fromkeys(hosts)))}, so check the rules") if hosts else None


def _negated(line: str, place: str) -> bool:
    at = line.find(place)
    return at > 0 and NEGATED.search(line[:at]) is not None


def _listed_for(text: str, country: str) -> Access | None:
    """Some sites tag each post with continents. Tagged with nearly all of them, it says little."""
    for line in text.splitlines():
        if line.startswith(LISTED_FOR):
            places = places_in(line)
            if len(places) > 3:
                return None
            if covers(places, country):
                return Access("yes", f"Listed for {_named([p for p in places if covers([p], country)])}")
            return Access("no", f"Listed for {_named(places)} only")
    return None


def _recruits(location: str, text: str, country: str, cities: tuple[str, ...]) -> Access | None:
    """Follows a rule from institutions.py, if there is one."""
    first, _, second = text.partition("\n")
    if first.startswith(NATIONALS):
        where = first.removeprefix(NATIONALS)
        if covers(places_in(where), country):
            return Access("yes", f"For nationals of {where}")
        return Access("no", f"Only for nationals of {where}")
    if first.startswith(LOCAL):
        where = first.removeprefix(LOCAL)
        if covers(places_in(where), country) or any(names(location, city) for city in cities):
            return Access("yes", f"Recruits locally in {where}")
        return Access("no", f"Only for people who can already work in {where}")
    if first == ASK:
        if covers(places_in(location), country):
            return Access("yes", f"Based in {location}")
        return Access("unknown", f"Doesn't say if applicants from {country} are accepted")
    if first == OWN_VISA:
        return Access("yes", "Open to any country, but you arrange your own visa and travel")
    if first != ANY_COUNTRY:
        return None
    if second.startswith(NOT_NATIONALS) and covers(places_in(second), country):
        return Access("no", f"Not open to nationals of {country}, where it's based")
    if second.startswith(PERHAPS_NOT_NATIONALS) and covers(places_in(second), country):
        return Access("unknown", f"It's in {country}, and may not take {country}'s own nationals")
    return Access("yes", "Open to applicants from any country")


@lru_cache(maxsize=20_000)
def _check(title: str, kind: str, location: str, text: str, country: str, cities: tuple[str, ...]) -> Access:
    rule = _recruits(location, text, country, cities)
    if rule:
        return rule
    unknown = Access("unknown", f"Doesn't say if applicants from {country} are accepted")
    if kind not in ("job", "internship") or not location:
        return _from_text(title, text, country, strict=False) or _listed_for(text, country) or unknown

    places = places_in(location)
    here = covers(places, country) or in_capital(location, country)
    remote = "remote" in location.lower()
    if remote:
        # Country lists come from the site itself, so they beat anything in the text.
        if here:
            return Access("yes", f"Remote, and open to {country}")
        if places:
            return Access("no", f"Remote, but only from {_named(places)}")
        rule = _from_text("", text, country, strict=True)
        if rule and rule.status != "yes":
            return rule
        if re.search("anywhere|worldwide|global", location, re.IGNORECASE):
            return Access("yes", "Remote from anywhere")
        return rule or unknown
    if here or any(names(location, city) for city in cities):
        return Access("yes", f"Based in {location}")
    if NO_VISA.search(text):
        return Access("no", f"In {location}, without visa support")
    if VISA.search(text):
        return Access("yes", f"In {location}, and offers visa or relocation help")
    return Access("no", f"In {location}, and doesn't mention visa support")


def check(o: Opportunity, country: str, cities: list[str]) -> Access | None:
    if country not in CAPITALS:
        return None
    closed = CLOSED.get(country, {}).get(o.organization.strip().lower())
    if closed:
        return Access("no", closed)
    text = o.eligibility if o.eligibility and o.eligibility != NOT_STATED else o.description
    return _check(o.title, o.kind, o.location, text, country, tuple(cities))
