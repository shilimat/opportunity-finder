"""Fast, free matching. Claude is only called for a closer look at one item."""

import re
from collections import Counter
from datetime import date
from functools import lru_cache

from . import eligibility, requirements
from .catalog import COMMON_SKILLS, INTERESTS, LANGUAGES, SKILLS
from .countries import CODES, covers, in_capital, places_in
from .schemas import Check, Match, Need, Opportunity, Preview, Profile

WEIGHT = {"low": 1, "medium": 2, "high": 3}
LEVEL = {"learning": 0.5, "good": 0.9, "expert": 1.0}
STEPS = ["entry", "mid", "senior"]
SHORT_TEXT = 1000
ENOUGH_SKILLS = 3  # fewer than this in common says little, unless one is in the title
UNKNOWN = 0.5  # the listing doesn't say, so it neither helps nor hurts
ANYWHERE = ("worldwide", "anywhere", "global")
# These are also everyday words, so capitals have to match.
CASE_SENSITIVE = {"Go", "Excel", "Swift", "Rust", "Node"}

LANGUAGE = re.compile(rf"(?<!\w)(?:{'|'.join(LANGUAGES)})(?!\w)")

_skill_names = {word.lower(): name for name, others in SKILLS.items() for word in (*others, name)}
_interest_names = {name.lower(): name for name in INTERESTS}


@lru_cache(maxsize=5000)
def _lower(text: str) -> str:
    return text.lower()


def count(text: str, term: str) -> int:
    """Whole-term matches, so 'java' does not match 'javascript' but 'c++' still works."""
    exact = term in CASE_SENSITIVE or len(term) <= 2
    if not exact:
        text, term = _lower(text), term.lower()
    if term not in text:  # much faster than the pattern, and usually true
        return 0
    return len(re.findall(rf"(?<!\w){re.escape(term)}(?!\w)", text))


def contains(text: str, term: str) -> bool:
    return count(text, term) > 0


def known_as(skill: str) -> str:
    """The usual name of a skill, whichever spelling someone typed."""
    return _skill_names.get(skill.lower(), skill)


@lru_cache(maxsize=100_000)
def _skill_in(text: str, name: str) -> bool:
    name = known_as(name)
    return any(contains(text, term) for term in (name, *SKILLS.get(name, [])))


@lru_cache(maxsize=100_000)
def _about(title: str, body: str, name: str) -> bool:
    """Is this what the listing is about? Long job ads mention health, travel or AI in passing."""
    name = _interest_names.get(name.lower(), name)
    terms = (name, *INTERESTS.get(name, []))
    if any(contains(title, term) for term in terms):
        return True
    return sum(count(body, term) for term in terms) >= (1 if len(body) < SHORT_TEXT else 4)


@lru_cache(maxsize=5000)
def skills_in(text: str) -> tuple[str, ...]:
    return tuple(name for name in SKILLS if _skill_in(text, name))


def text_of(o: Opportunity) -> str:
    return f"{o.title}\n{o.description}"


def workplace_of(o: Opportunity) -> str:
    for text in (o.location, text_of(o)):
        for place in ("hybrid", "remote"):
            if contains(text, place):
                return place
    return "onsite" if o.location else ""


def where_is(o: Opportunity, country: str) -> str:
    """Seen from someone's own country. "Abroad" is anywhere on site if they haven't said which."""
    if contains(o.location, "remote") or any(contains(o.location, w) for w in ANYWHERE):
        return "remote"
    if not o.location:
        return ""
    at_home = country in CODES and (covers(places_in(o.location), country) or in_capital(o.location, country))
    return "home" if at_home else "abroad"


def level_of(o: Opportunity) -> str:
    if o.kind == "internship":
        return "entry"
    if o.kind != "job":
        return ""
    for level, words in {
        "senior": ("senior", "lead", "principal", "staff"),
        "entry": ("junior", "entry-level", "entry level", "graduate", "intern", "working student"),
    }.items():
        if any(contains(o.title, w) for w in words):
            return level
    return ""


def check_degree(o: Opportunity, own: str) -> tuple[Need, Check | None, float] | None:
    """What it asks for, how that compares, and how much of the score is left (0 = weak match)."""
    asks = requirements.degree_for(o)
    if not asks:
        return None
    rank = requirements.DEGREES.index
    name = requirements.NAMES[asks.level]
    short = name.removeprefix("a ")
    text = f"{short[0].upper()}{short[1:]}{' or experience' if asks.flexible else ''}"
    if not own:
        return Need(kind="degree", text=text, ok=None), None, 1
    if asks.study and rank(own) >= rank(asks.study):
        need = Need(kind="degree", text="Undergraduate study" if asks.study == "bachelor" else text, ok=False)
        # A second master's or PhD is sometimes fine, a second bachelor's rarely.
        note = f"Pays for {requirements.NAMES[asks.study]}, and you already have {requirements.NAMES[own]}"
        return need, Check(ok=False, text=note), 0 if asks.study == "bachelor" else 0.85
    if rank(own) >= rank(asks.level):
        return Need(kind="degree", text=text, ok=True), Check(ok=True, text=f"Asks for {name}, which you meet"), 1
    if asks.flexible:
        note = f"Asks for {name}, or experience that makes up for it"
        return Need(kind="degree", text=text, ok=None), Check(ok=False, text=note), 0.9
    note = f"Asks for {name}. You have {requirements.NAMES[own]}"
    return Need(kind="degree", text=text, ok=False), Check(ok=False, text=note), 0


def check_years(o: Opportunity, own: int | None) -> tuple[Need, Check | None, float] | None:
    asks = requirements.years_for(o)
    if asks is None:
        return None
    text = f"{asks}+ year{'s' if asks > 1 else ''} of experience"
    if own is None:
        return Need(kind="years", text=text, ok=None), None, 1
    if own >= asks:
        return Need(kind="years", text=text, ok=True), Check(ok=True, text=f"Asks for {text}, which you meet"), 1
    note = f"Asks for {text}. You have {own or 'none yet'}"
    # Employers often bend by a year or two, not more.
    return Need(kind="years", text=text, ok=False), Check(ok=False, text=note), {1: 0.9, 2: 0.75}.get(asks - own, 0)


def join(words: list[str]) -> str:
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)


def is_excluded(o: Opportunity, profile: Profile, today: date) -> bool:
    if o.deadline and o.deadline < today:
        return True
    # Contests, prizes and programmes sit closest to scholarships and grants.
    kinds = {o.kind} if o.kind != "other" else {"other", "scholarship", "grant"}
    if profile.kinds and not kinds & set(profile.kinds):
        return True
    return any(contains(f"{text_of(o)}\n{o.organization}", word) for word in profile.hidden)


def score(o: Opportunity, profile: Profile, today: date | None = None) -> Match:
    text = text_of(o)
    parts: list[tuple[int, float]] = []  # (weight, 0..1)
    checks: list[Check] = []
    why: list[str] = []
    missing: list[str] = []
    is_work = o.kind in ("job", "internship")
    off_topic = False  # shares at most one skill, mentioned in passing

    if profile.skills:
        have = [s for s in profile.skills if _skill_in(text, s.name)]
        owned = {known_as(s.name).lower() for s in profile.skills}
        # Scholarships and contests rarely ask for skills, so only work can lack one.
        if is_work:
            missing = [name for name in skills_in(text) if name.lower() not in owned]
        wanted = len(have) + len(missing)
        in_title = any(_skill_in(o.title, s.name) for s in have)
        if not in_title:
            wanted = max(wanted, ENOUGH_SKILLS)
        off_topic = is_work and not in_title and len(have) < min(2, len(profile.skills))
        value = sum(LEVEL[s.level] for s in have) / wanted if have or is_work else UNKNOWN
        parts.append((WEIGHT[profile.weights.skills], value))
        if have:
            names = join([s.name for s in have])
            why.append(f"Uses your {names}")
            checks.append(Check(ok=True, text=f"Uses your {names}"))

    if profile.interests:
        liked = [i for i in profile.interests if _about(o.title, o.description, i)]
        parts.append((WEIGHT[profile.weights.interests], 1.0 if liked else UNKNOWN))
        if liked:
            why.append(f"Fits your interest in {join(liked)}")
            checks.append(Check(ok=True, text=f"Fits your interest in {join(liked)}"))

    speaks = {s.name.lower() for s in profile.skills}
    needs = [n for n in dict.fromkeys(LANGUAGE.findall(o.title)) if n.lower() not in speaks] if is_work else []
    if needs:
        checks.append(Check(ok=False, text=f"Needs fluent {join(needs)}"))
        missing = needs + missing

    access = eligibility.check(o, profile.country, profile.cities)
    if access:
        checks.append(Check(ok=access.status == "yes", text=access.note))

    if profile.workplaces or profile.cities:
        place = workplace_of(o)
        anywhere = place == "remote" or any(contains(o.location, w) for w in ANYWHERE)
        if not place:
            value = UNKNOWN
        else:
            place_ok = not profile.workplaces or anywhere or place in profile.workplaces
            if place == "remote" and profile.workplaces:
                place_ok = "remote" in profile.workplaces
            city_ok = not profile.cities or anywhere or any(
                contains(o.location, c) for c in profile.cities
            )
            value = 1.0 if place_ok and city_ok else 0.0
            where = o.location or place.capitalize()
            limited = re.fullmatch(r"Remote \((.+)\)", o.location)
            open_to = limited and not any(contains(o.location, w) for w in ANYWHERE)
            if access and place == "remote":
                pass  # already covered, and more precisely
            elif value and open_to and not any(contains(o.location, c) for c in profile.cities):
                # Remote, but tied to a country the user hasn't listed.
                value = UNKNOWN if profile.cities else value
                checks.append(Check(ok=False, text=f"Remote, but only from {limited[1]}"))
            elif value and access and access.status == "no":
                pass  # it can't both work for them and turn them away
            elif value:
                checks.append(Check(ok=True, text=f"{where} works for you"))
            else:
                checks.append(Check(ok=False, text=f"{where} isn't where you want to work"))
        parts.append((WEIGHT[profile.weights.location], value))

    total = sum(w for w, _ in parts)
    result = sum(w * v for w, v in parts) / total if total else 0.0

    asked: list[Need] = []
    too_low = False
    years = check_years(o, profile.years)
    for found in (check_degree(o, profile.degree), years):
        if found:
            need, check, left = found
            asked.append(need)
            checks += [check] if check else []
            result *= left or 1
            too_low = too_low or not left

    level = level_of(o)
    if profile.years is not None and level and not years:  # the title is only a rough guide
        gap = STEPS.index(level) - (0 if profile.years < 2 else 1 if profile.years < 5 else 2)
        if gap:
            result *= 0.85 if abs(gap) == 1 else 0.6
            names = {"entry": "beginners", "senior": "senior people"}
            checks.append(Check(ok=False, text=f"Aimed at {names[level]}"))
        else:
            checks.append(Check(ok=True, text="Right for your experience"))

    # With nothing in common, "we can't tell" must not add up to a good match.
    if off_topic or needs or too_low or ((profile.skills or profile.interests) and not why):
        result = min(result, 0.35)

    if access:
        result = min(result, 0.3) if access.status == "no" else result * (1 if access.status == "yes" else 0.9)

    points = round(100 * result)
    fit = None if not parts else "strong" if points >= 70 else "good" if points >= 40 else "weak"
    if access and access.status == "no":
        fit = "weak"
    return Match(
        opportunity=o,
        access=access.status if access else None,
        fit=fit,
        score=points,
        why=". ".join(why),
        checks=checks,
        missing=missing,
        needs=asked,
        where=where_is(o, profile.country),
        years=requirements.years_for(o),
        excluded=is_excluded(o, profile, today or date.today()),
    )


def rank(opportunities: list[Opportunity], profile: Profile) -> list[Match]:
    return sorted((score(o, profile) for o in opportunities), key=lambda m: -m.score)


def suggest_skills(matches: list[Match], profile: Profile, limit: int = 6) -> list[str]:
    """Skills the listings ask for, favouring ones that appear next to skills you have."""
    owned = {known_as(s.name).lower() for s in profile.skills}
    counts: Counter[str] = Counter()
    for m in matches:
        found = skills_in(text_of(m.opportunity))
        related = any(name.lower() in owned for name in found)
        for name in found:
            counts[name] += 3 if related else 1
    ordered = [name for name, _ in counts.most_common()] + COMMON_SKILLS
    return [n for n in dict.fromkeys(ordered) if n.lower() not in owned][:limit]


def preview(opportunities: list[Opportunity], profile: Profile) -> Preview:
    shown = [
        m for m in rank(opportunities, profile) if not m.excluded and m.opportunity.stage == "new"
    ]
    fits = Counter(m.fit for m in shown)
    return Preview(
        strong=fits["strong"],
        good=fits["good"],
        weak=fits["weak"],
        top=shown[0] if shown and shown[0].fit else None,
        suggested_skills=suggest_skills(shown, profile),
    )
