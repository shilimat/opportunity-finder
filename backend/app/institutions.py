"""Reads the job sites of the United Nations and the African Union.

Both say plainly who they recruit, so each listing gets a rule that eligibility.py understands.
"""

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from xml.etree import ElementTree

import httpx
from bs4 import BeautifulSoup

from .countries import places_in
from .eligibility import ANY_COUNTRY, ASK, LOCAL, NATIONALS, NOT_NATIONALS, OWN_VISA, PERHAPS_NOT_NATIONALS
from .schemas import OpportunityIn
from .scraping import AFRICAN_UNION, MAX_DESCRIPTION, UNITED_NATIONS, Fetched, _get, _item, _plain, _rules, find_deadline
from .web import SourceError

FRESH_FOR = 3600  # seconds. Everyone gets the same listings, so one reading serves all accounts.
AT_ONCE = 4  # pages, to stay polite
UN_API = "https://careers.un.org/api/public/opening"
UN_PAGE = 100
UN_MAX_PAGES = 15
AU_SITEMAP = "https://jobs.au.int/sitemap.xml"
AU_MAX_JOBS = 100

# The same in every UN job, and long enough to push out the parts that matter.
BOILERPLATE = {"No Fee", "Assessment", "United Nations Considerations", "Special Notice"}
STAFF_ONLY = re.compile(r"internal candidates only|internally for|staff only", re.IGNORECASE)
LOCAL_POST = re.compile(r"\b(?:is a|subject to) local recruitment\b", re.IGNORECASE)
FROM_HOME = re.compile(r"\b(?:home|remote)", re.IGNORECASE)
ONE_COUNTRY = re.compile(r"\b(?:national|local|nacional|locale?)\b", re.IGNORECASE)
SMALL_WORDS = {"and", "of", "for", "the", "in", "to", "with", "de", "del", "y", "et"}
# Stations that the UN's own list has no country for.
OTHER_STATIONS = {
    "099A": ("Goma", "Democratic Republic of the Congo"),
    "1430": ("Suva", "Fiji"),
    "0490": ("Thimphu", "Bhutan"),
    "2580": ("Tripoli", "Libya"),
    "2859": ("Mexico", "Mexico"),
    "4569": ("United States", "United States"),
    "7050": ("Gaza", "Palestine"),
    "7051": ("West Bank", "Palestine"),
    "R002": ("Sidon", "Lebanon"),
    "R010": ("Jordan Field Office", "Jordan"),
    "R018": ("Amman", "Jordan"),
    "R024": ("Syria Field Office", "Syria"),
    "UA07": ("Dnipro", "Ukraine"),
}
_read_before: dict[str, tuple[float, Fetched]] = {}


def read(client: httpx.Client, url: str) -> Fetched:
    when, found = _read_before.get(url, (0.0, None))
    if found is None or time.monotonic() - when > FRESH_FOR:
        try:
            found = {UNITED_NATIONS: _united_nations, AFRICAN_UNION: _african_union}[url](client)
        except (ValueError, KeyError, TypeError, AttributeError, ElementTree.ParseError) as e:
            raise SourceError("The site changed its format.") from e
        if not found.items:
            raise SourceError("No opportunities found on that page.")
        _read_before[url] = (time.monotonic(), found)
    return found


# United Nations


def _united_nations(client: httpx.Client) -> Fetched:
    rules = _rules(client, UN_API)

    def page(number: int) -> dict:
        # By job number: many share a date, and sorting by date skips some of them.
        order = {"page": number, "itemPerPage": UN_PAGE, "sortBy": "jobId", "sortDirection": -1}
        query = {"filterConfig": {}, "pagination": order}
        return _get(client, f"{UN_API}/jo/list/filteredV2/en", rules, query).json()["data"]

    first = page(0)
    pages = min(-(-first["count"] // UN_PAGE), UN_MAX_PAGES)
    with ThreadPoolExecutor(AT_ONCE) as pool:
        stations = pool.submit(lambda: _stations(_get(client, f"{UN_API}/jo-filter/list/v2/en", rules).content))
        jobs = [job for data in (first, *pool.map(page, range(1, pages))) for job in data["list"]]
        return Fetched("UN Careers", "feed", [i for i in (un_job(j, stations.result()) for j in jobs) if i])


def _stations(content: bytes) -> dict[str, tuple[str, str]]:
    """Code of each duty station -> its city and country."""
    found = dict(OTHER_STATIONS)
    for place in json.loads(content)["data"]["jl"]["values"]:
        country = {"Occupied Territories": "Palestine"}.get(place["countryName"], place["countryName"])
        if country not in ("ALL", "-"):  # a list of leftovers that repeats the others
            for station in place["inspiraDutyStations"]:
                found[station["code"]] = (place["name"], country)
    return found


def un_job(job: dict, stations: dict[str, tuple[str, str]]) -> OpportunityIn | None:
    if STAFF_ONLY.search(job["postingTitle"]):
        return None
    page = BeautifulSoup(job["jobDescription"], "html.parser")
    everything, parts, work_location = page.get_text(" "), [f"Level: {job['jobLevel']}"], ""
    last: list[str] = []
    for part in page.select(".jobPostingItem"):
        heading, content = part.select_one(".jobPostingItemTitle"), part.select_one(".jobPostingItemContent")
        name = heading.get_text(strip=True) if heading else ""
        if name == "Work Location" and content:
            work_location = content.get_text(" ", strip=True)
        if content and name not in BOILERPLATE:
            section = f"{name}\n{_plain(str(content))}"
            (last if name == "Competencies" else parts).append(section)  # the least telling, if it gets too long

    places = [stations.get(s["code"], (s["description"].title(), "")) for s in job["dutyStation"]]
    countries = list(dict.fromkeys(country for _, country in places if country))
    location = "; ".join(dict.fromkeys(", ".join(filter(None, dict.fromkeys(place))) for place in places))
    group, title = job["categoryCode"], _readable(job["postingTitle"])
    from_home = group == "CON" and FROM_HOME.search(work_location) is not None
    if group == "CON" and places_in(work_location):  # the station is only the office that hires
        countries, location = [], work_location
    if from_home:
        location = f"Remote ({', '.join(places_in(work_location))})" if places_in(work_location) else "Remote"
    return _item(
        title=title,
        organization=(job.get("dept") or {}).get("name") or "United Nations",
        kind="internship" if group == "INT" else "job",
        location=location[:200],
        description="\n".join(parts + last)[:MAX_DESCRIPTION],
        # Midnight in New York, given in UTC.
        deadline=(datetime.fromisoformat(job["endDate"]) - timedelta(hours=5)).date(),
        eligibility=_un_rule(group, title, everything, location, countries),
        pay="Unpaid" if group == "INT" and "not financially remunerated" in everything else "",
        url=f"https://careers.un.org/jobSearchDescription/{job['jobId']}?language=en",
        source="UN Careers",
    )


def _un_rule(group: str, title: str, text: str, location: str, countries: list[str]) -> str:
    where = ", ".join(countries)
    if group == "NPO" and where:
        return NATIONALS + where
    if (group == "GS" or LOCAL_POST.search(text)) and where:
        return LOCAL + where
    if group == "FS" and where:
        return f"{ANY_COUNTRY}\n{NOT_NATIONALS}{where}"
    if group == "PD":
        # This sentence is in the notice of every post in the field, and also in some at headquarters.
        field = where and "cannot be of the nationality of the country" in text
        return f"{ANY_COUNTRY}\n{PERHAPS_NOT_NATIONALS}{where}" if field else ANY_COUNTRY
    if group == "INT":
        return OWN_VISA
    if group == "CON" and location == "Remote" and not ONE_COUNTRY.search(title):
        return ANY_COUNTRY
    return ASK


def _readable(title: str) -> str:
    """Many titles come in capitals. Short words may be abbreviations, so they stay as they are."""
    title = " ".join(title.split())
    letters = [c for c in title if c.isalpha()]
    if sum(c.isupper() for c in letters) < 0.6 * len(letters):
        return title

    def lower(found: re.Match) -> str:
        word = found[0]
        if not word.isupper():
            return word
        if word.lower() in SMALL_WORDS:
            return word.lower()
        return word.capitalize() if len(word) > 4 else word

    return re.sub(r"[^\W\d_]+", lower, title)


# African Union


def _african_union(client: httpx.Client) -> Fetched:
    rules = _rules(client, AFRICAN_UNION)
    sitemap = ElementTree.fromstring(_get(client, AU_SITEMAP, rules).content)
    links = [e.text.strip() for e in sitemap.iter() if e.tag.endswith("}loc") and e.text and "/job/" in e.text]
    problems = []

    def job(link: str) -> OpportunityIn | None:
        try:
            return au_job(_get(client, link, rules).text, link)
        except (httpx.HTTPError, SourceError) as e:  # it may have closed a moment ago
            problems.append(e)
            return None

    with ThreadPoolExecutor(AT_ONCE) as pool:
        items = [i for i in pool.map(job, links[:AU_MAX_JOBS]) if i]
    if not items and problems:
        raise problems[0]
    return Fetched("African Union", "feed", items)


def au_job(html: str, link: str) -> OpportunityIn | None:
    page = BeautifulSoup(html, "html.parser")
    title, body = page.select_one("[itemprop=title]"), page.select_one("[itemprop=description]")
    # Every job is there twice, in English and in French.
    if not title or not body or not page.html.get("lang", "en").startswith("en"):
        return None
    name, text = " ".join(title.get_text().split()), _plain(str(body))
    is_internship = "internship" in name.lower()
    location = _field(text, "Location|Duty Station")
    grade = _field(text, "Job Grade|Grade")
    deadline = find_deadline(body.get_text(" "))  # near the end, which the description may not reach
    if deadline and deadline < date.today() - timedelta(days=60):
        deadline = None  # still open, so the page has the wrong year
    if grade.upper().startswith("GS") and places_in(location):
        rule = LOCAL + ", ".join(places_in(location))
    else:
        rule = NATIONALS + "African Union countries"
    return _item(
        title=name,
        organization="African Union",
        kind="internship" if is_internship else "job",
        location=location or ("Addis Ababa, Ethiopia" if "/Addis-Ababa-" in link else ""),
        description=text,
        deadline=deadline,
        eligibility=rule,
        url=link,
        source="African Union",
    )


def _field(text: str, name: str) -> str:
    found = re.search(rf"^(?:{name})\s*:\s*(.{{1,80}})$", text, re.IGNORECASE | re.MULTILINE)
    return found[1].strip() if found else ""
