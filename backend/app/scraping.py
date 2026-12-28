"""Reads listings from a link: feeds and known sites directly, other pages through Claude."""

import ipaddress
import json
import logging
import re
import socket
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from html import unescape
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree

import httpx
from bs4 import BeautifulSoup
from pydantic import ValidationError

from . import ai
from .countries import CODES
from .eligibility import LISTED_FOR, NOT_STATED, extract
from .matching import contains
from .schemas import Kind, OpportunityIn, Source

USER_AGENT = "opportunity-finder/0.1"
MAX_BYTES = 5_000_000
MAX_PAGE_TEXT = 200_000
MAX_DESCRIPTION = 10_000
KIND_WORDS = {
    "internship": ("internship", "internships", "intern", "praktikum", "praktikant", "praktikantin"),
    "scholarship": ("scholarship", "scholarships", "fellowship", "fellowships"),
    "grant": ("grant", "grants", "funding"),
}
# Posts that list other opportunities instead of being one.
ROUNDUPS = {"weekly roundup", "list of"}
BLOCKS = ["p", "div", "br", "ul", "ol", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"]
# English and German, by their first three letters.
MONTHS = {m: n for n, names in enumerate(
    ("jan", "feb", "mar mär", "apr", "may mai", "jun", "jul", "aug", "sep", "oct okt", "nov", "dec dez"), 1
) for m in names.split()}
_month = rf"((?:{'|'.join(MONTHS)})[a-zä]*)\.?"
DEADLINE = re.compile(
    r"(?:deadline|closing date|apply by|bewerbungsfrist)\b[^.]{0,30}?"
    rf"(?:\b{_month} (\d{{1,2}})(?:st|nd|rd|th)?,? (\d{{4}})"
    rf"|\b(\d{{1,2}})(?:st|nd|rd|th|\.)? {_month},? (\d{{4}}))",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Site:
    name: str
    url: str
    kind: Kind = "job"  # used when a listing doesn't say
    remote: bool = False  # everything on the site is remote work
    labelled: bool = False  # the text starts with "Location: ...", "Organization: ..."
    since: int = 1  # database version that added it


# Connected from the start. All are public, free and need no account.
DEFAULT_SITES = [
    Site("Himalayas", "https://himalayas.app/jobs/rss", remote=True),
    Site("We Work Remotely", "https://weworkremotely.com/remote-jobs.rss", remote=True),
    Site("Remotive", "https://remotive.com/remote-jobs/feed", remote=True),
    Site("Arbeitnow", "https://www.arbeitnow.com/api/job-board-api"),
    Site("Opportunity Desk", "https://opportunitydesk.org/feed/", kind="other"),
    Site("Opportunities Circle", "https://www.opportunitiescircle.com/feed/", kind="other"),
    Site("Opportunities For Africans", "https://www.opportunitiesforafricans.com/feed/", kind="other"),
    Site("Opportunities for Youth", "https://www.opportunitiesforyouth.org/feed/", kind="other", since=2),
    Site("Scholars4Dev", "https://www.scholars4dev.com/feed/", kind="scholarship"),
]
HIMALAYAS_SEARCH = "https://himalayas.app/jobs/api/search"
COUNTRY_SITES = {
    "Ethiopia": [
        Site("ReliefWeb Ethiopia", "https://reliefweb.int/jobs/rss.xml?advanced-search=(C87)", labelled=True),
        Site("NGO Jobs in Ethiopia", "https://www.ethiongojobs.com/feed/", labelled=True),
    ],
}


def sites_for(country: str) -> list[Site]:
    """Sites worth reading only for people from this country."""
    if country not in CODES:
        return []
    search = f"{HIMALAYAS_SEARCH}?country={CODES[country]}&sort=recent"
    return [Site(f"Himalayas for {country}", search, remote=True), *COUNTRY_SITES.get(country, [])]


_known = {site.url: site for site in [*DEFAULT_SITES, *(s for c in CODES for s in sites_for(c))]}
CONTINENTS = {"africa", "america", "asia", "australia and oceania", "europe", "latin america and the caribbean",
              "middle east and north africa", "south america", "north america"}  # fmt: skip


class SourceError(Exception):
    """A problem worth showing to the user."""


@dataclass
class Fetched:
    name: str
    method: Literal["feed", "page"]
    items: list[OpportunityIn]


def _public_only(request: httpx.Request) -> None:
    """Users choose the links, so keep them away from this computer and its network."""
    try:
        found = socket.getaddrinfo(request.url.host, None)
    except UnicodeError as e:  # a name no address can have
        raise SourceError("That link isn't a valid address.") from e
    except OSError:
        return  # the request itself will fail with a clearer error
    if any(not ipaddress.ip_address(info[4][0].partition("%")[0]).is_global for info in found):
        raise SourceError("That link points to a private address.")


def _rules(client: httpx.Client, url: str) -> RobotFileParser:
    robots = client.get(urljoin(url, "/robots.txt"))
    if robots.status_code >= 500:
        raise SourceError("The site is having problems. Try again later.")
    rules = RobotFileParser()
    rules.parse(robots.text.splitlines() if robots.status_code < 400 else [])
    return rules


def _get(client: httpx.Client, url: str, rules: RobotFileParser | None = None) -> httpx.Response:
    if not (rules or _rules(client, url)).can_fetch(USER_AGENT, url):
        raise SourceError("This site doesn't allow automated reading of that page.")
    response = client.get(url)
    if response.status_code in (401, 403, 429):
        raise SourceError("This site blocks automated reading or needs a login.")
    if response.is_error:
        raise SourceError(f"The page didn't load ({response.status_code}).")
    if len(response.content) > MAX_BYTES:
        raise SourceError("That page is too large to read.")
    return response


def _plain(html: str) -> str:
    """Text of an HTML fragment, keeping paragraphs and bullets on their own lines."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(BLOCKS):
        tag.insert_before("\n")
        tag.insert(0, "• ") if tag.name == "li" else tag.append("\n")
    lines = (" ".join(line.split()) for line in soup.get_text().splitlines())
    return "\n".join(line for line in lines if line.strip("• "))[:MAX_DESCRIPTION]


def _guess_kind(title: str, categories: list[str], default: Kind) -> Kind:
    for text in (title, "\n".join(categories)):
        for kind, words in KIND_WORDS.items():
            if any(contains(text, w) for w in words):
                return kind
    return default


def find_deadline(text: str) -> date | None:
    found = DEADLINE.search(" ".join(text.split()))
    if not found:
        return None
    month, day, year, day2, month2, year2 = found.groups()
    try:
        return date(int(year or year2), MONTHS[(month or month2)[:3].lower()], int(day or day2))
    except ValueError:
        return None


def _place(location: str, remote: bool) -> str:
    if not remote or contains(location, "remote"):
        return location
    return f"Remote ({location})" if location else "Remote"


def _join(base: str, link: str) -> str:
    """The full address, or nothing if the link is broken. _item() then leaves that listing out."""
    try:
        return urljoin(base, link)
    except ValueError:
        return ""


def _clean_link(url: str) -> str:
    """Tracking codes change between visits, which would make the same listing look new."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return ""
    query = [(k, v) for k, v in parse_qsl(parts.query) if not k.startswith("utm_")]
    return parts._replace(query=urlencode(query)).geturl()


def _item(**fields) -> OpportunityIn | None:
    try:
        return OpportunityIn(**fields)
    except ValidationError:
        return None  # not a normal web link


def _label(text: str, name: str) -> str:
    found = re.search(rf"^(?:{name}):\s*(.{{2,80}})$", text, re.IGNORECASE | re.MULTILINE)
    return found[1].strip() if found else ""


def _continents(categories: list[str]) -> str:
    found = [c for c in categories if c.lower() in CONTINENTS]
    return LISTED_FOR + ", ".join(found) if found else ""


def parse_feed(content: bytes, url: str) -> Fetched | None:
    """Returns None if this is not an RSS or Atom feed."""
    site = _known.get(url, Site("", url))
    try:
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError:
        return None

    def local(element) -> str:
        return element.tag.rsplit("}", 1)[-1].lower()

    if local(root) not in ("rss", "feed", "rdf"):
        return None
    channel = next((e for e in root if local(e) == "channel"), root)
    name = next((e.text for e in channel if local(e) == "title" and e.text), None)
    name = site.name or (name or urlsplit(url).netloc).strip()
    items = []
    for entry in root.iter():
        if local(entry) not in ("item", "entry"):
            continue
        fields: dict[str, str] = {}
        categories, places = [], []
        for child in entry:
            value = (child.text or "").strip()
            if local(child) == "link":
                if child.get("rel", "alternate") != "alternate":
                    continue
                value = child.get("href") or value
            if local(child) == "category":
                categories.append(value or child.get("term", ""))
            if local(child) in ("location", "region", "locationrestriction") and value:
                places.append(value)
            fields.setdefault(local(child), value)
        title = " ".join(_plain(fields.get("title", "")).split())
        if not title or not fields.get("link"):
            continue
        if ROUNDUPS & {c.lower() for c in categories}:
            continue
        company = fields.get("company") or fields.get("companyname") or ""
        if site.name == "We Work Remotely" and ": " in title:
            company, title = title.split(": ", 1)
        bodies = [fields.get(k, "") for k in ("description", "summary", "content", "encoded")]
        body = _plain(max(bodies, key=len))
        if site.name == "We Work Remotely" and fields.get("country"):
            # More precise than the region, which says "Anywhere" even when it isn't.
            places = [" ".join(re.sub(r"[^\w\s,.'()-]", "", fields["country"]).split())]
        if site.labelled:
            company = _label(body, "Organi[sz]ation") or company
            places = [_label(body, "Location|Duty station|Country")]
        # Some feeds name the skills in a field of their own.
        if fields.get("skills"):
            body += f"\nSkills: {fields['skills']}"
        items.append(
            _item(
                title=title,
                organization=company,
                kind=_guess_kind(title, [] if site.remote else categories, site.kind),
                location=_place(", ".join(places), site.remote),
                description=body,
                deadline=find_deadline(f"{_plain(fields.get('description', ''))}\n{body}"),
                eligibility=_continents(categories) if site.kind != "job" else "",
                url=_clean_link(_join(url, fields["link"])),
                source=name,
            )
        )
    return Fetched(name, "feed", [i for i in items if i])


def parse_arbeitnow(content: bytes) -> Fetched:
    try:
        items = [
            _item(
                title=job["title"],
                organization=job["company_name"],
                kind=_guess_kind(job["title"], [], "job"),
                location=_place(job["location"], job["remote"]),
                description=_plain(unescape(job["description"])),
                url=job["url"],
                source="Arbeitnow",
            )
            for job in json.loads(content)["data"]
        ]
    except (ValueError, KeyError, TypeError) as e:
        raise SourceError("The site changed its format.") from e
    return Fetched("Arbeitnow", "feed", [i for i in items if i])


def _pay(low, high, currency: str | None, period: str | None) -> str:
    amounts = [f"{float(n):,.10g}" for n in dict.fromkeys((low, high)) if n]
    if not amounts:
        return ""
    sign = "$" if currency in (None, "USD") else f"{currency} "
    per = {"hourly": " per hour", "monthly": " per month", "annual": " per year"}.get(period or "", "")
    return " to ".join(sign + n for n in amounts) + per


def search_himalayas(client: httpx.Client, url: str, first: httpx.Response, skills: list[str]) -> Fetched:
    """The newest jobs open to a country, plus the newest for each of the user's main skills."""
    responses = [first, _get(client, f"{url}&page=2")]
    responses += [_get(client, f"{url}&{urlencode({'q': skill})}") for skill in skills[:6]]
    items = {}
    try:
        for job in (job for r in responses for job in r.json()["jobs"]):
            items[job["guid"]] = _item(
                title=job["title"],
                organization=job["companyName"],
                kind=_guess_kind(job["title"], [], "job"),
                location=_place(", ".join(job["locationRestrictions"]) or "Worldwide", True),
                description=_plain(job["description"]),
                pay=_pay(job.get("minSalary"), job.get("maxSalary"), job.get("currency"), job.get("salaryPeriod")),
                url=_clean_link(job["guid"]),
                source="Himalayas",
            )
    except (ValueError, KeyError, TypeError) as e:
        raise SourceError("The site changed its format.") from e
    return Fetched("Himalayas", "feed", [i for i in items.values() if i])


def read_page(html: str, url: str) -> Fetched:
    soup = BeautifulSoup(html, "html.parser")
    name = urlsplit(url).netloc.removeprefix("www.")
    for tag in soup(["script", "style", "noscript", "svg", "head", "footer"]):
        tag.decompose()
    # Claude refers to links by number, so it can't return an address that isn't on the page.
    links: list[str] = []
    for a in soup.find_all("a", href=True):
        a.append(f" [{len(links)}]")
        links.append(_join(url, a["href"]))
    text = soup.get_text("\n", strip=True)
    if not links or not text:
        raise SourceError("No listings found. The page may only load them in a browser.")
    if len(text) > MAX_PAGE_TEXT:
        raise SourceError("That page is too long to read. Try a narrower search page.")

    items = []
    for found in ai.read_listings(text):
        if not 0 <= found.link < len(links):
            continue
        try:
            deadline = date.fromisoformat(found.deadline)
        except ValueError:
            deadline = None
        items.append(
            _item(
                **found.model_dump(exclude={"link", "deadline"}),
                deadline=deadline,
                url=links[found.link],
                source=name,
            )
        )
    return Fetched(name, "page", [i for i in items if i])


def _read_posts(client: httpx.Client, items: list[OpportunityIn], done: set[str]) -> None:
    """Feeds often leave out the deadline and who can apply, but the post itself has them."""
    rules = None
    for item in items:
        if str(item.url) in done:
            item.eligibility = ""  # keep what was found last time
            continue
        try:
            rules = rules or _rules(client, str(item.url))
            page = BeautifulSoup(_get(client, str(item.url), rules).text, "html.parser")
        except (httpx.HTTPError, httpx.InvalidURL, SourceError):
            continue  # the listing is still useful without it
        item.deadline = item.deadline or find_deadline(page.get_text(" "))
        # Sidebars can use the same names, but the post itself is the longest.
        parts = [*page.find_all(class_=re.compile("entry-content|post-content")), *page.find_all("article")]
        article = max(parts, key=lambda part: len(part.get_text()), default=None)
        for li in article.find_all("li") if article else []:
            text = li.get_text(strip=True)
            if li.a and len(text) > 40 and li.a.get_text(strip=True) == text:
                li.clear()  # a link to another post
        found = extract(_plain(str(article))) if article else ""
        item.eligibility = "\n".join(filter(None, [item.eligibility, found])) or NOT_STATED


def fetch(url: str, skills: list[str] = [], done: set[str] = frozenset()) -> Fetched:
    site = _known.get(url)
    try:
        with httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True, event_hooks={"request": [_public_only]}
        ) as client:
            response = _get(client, url)
            if site and site.kind != "job":
                posts = parse_feed(response.content, url)
                if posts:
                    _read_posts(client, posts.items, done)
                    return posts
            if url.startswith(HIMALAYAS_SEARCH):
                return search_himalayas(client, url, response, skills)
    except (httpx.HTTPError, httpx.InvalidURL) as e:
        raise SourceError("Couldn't reach that site. Check the link.") from e
    final = str(response.url)
    if site and site.name == "Arbeitnow":
        result = parse_arbeitnow(response.content)
    else:
        # Known sites are looked up by the link we asked for, even after a redirect.
        result = parse_feed(response.content, url if site else final)
        if result is None and site:
            raise SourceError("The site didn't return its listings. Try again later.")
        result = result or read_page(response.text, final)
    if not result.items:
        raise SourceError("No opportunities found on that page.")
    return result


def fetch_all(sources: list[Source], skills: list[str], done: set[str]) -> list[Fetched | Exception]:
    """Reads sites side by side. A failing site gives an error instead of stopping the rest."""

    def attempt(source: Source) -> Fetched | Exception:
        try:
            return fetch(source.url, skills, done)
        except (SourceError, ai.AIError) as e:
            return e
        except Exception:  # whatever one site sends, the others must still be read
            logging.getLogger(__name__).exception("Reading %s failed", source.url)
            return SourceError("Something on that site couldn't be read.")

    with ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(attempt, sources))
