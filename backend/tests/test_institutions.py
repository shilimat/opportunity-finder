"""UN and AU jobs, and who they recruit."""

from datetime import date, timedelta

import httpx
import pytest

from app import institutions, scraping, web
from app.eligibility import check
from app.institutions import AFRICAN_UNION, UNITED_NATIONS, au_job, un_job
from app.schemas import Opportunity
from app.store import Store

STATIONS = {"1": ("Nairobi", "Kenya"), "2": ("New York", "United States of America"), "3": ("Addis Ababa", "Ethiopia")}
MISSION = "Applicants cannot be of the nationality of the country where the position is located."


def job(group="PD", station="1", title="Economist, P3", text="", work="", **other):
    def part(name, content):
        return (
            f"<div class='jobPostingItem'><div class='jobPostingItemTitle'>{name}</div>"
            f"<div class='jobPostingItemContent'>{content}</div></div>"
        )

    html = part("Education", "A master's degree is required.") + part("Special Notice", text) + part("Work Location", work)
    return {
        "jobId": 7, "postingTitle": title, "jobDescription": html, "jobLevel": "P-3", "categoryCode": group,
        "dutyStation": [{"code": station, "description": "SOMEWHERE"}], "endDate": "2027-01-06T04:59:59.000Z",
        "dept": {"name": "OCHA"}, **other,
    }  # fmt: skip


def access(item, country, cities=()):
    return check(Opportunity(id=1, **item.model_dump()), country, list(cities)).status


def test_a_un_job():
    item = un_job(job(title="SENIOR FINANCE AND BUDGET OFFICER (TJO), P5"), STATIONS)
    assert item.title == "Senior Finance and Budget Officer (TJO), P5"
    assert (item.organization, item.location, item.kind) == ("OCHA", "Nairobi, Kenya", "job")
    assert item.deadline == date(2027, 1, 5)  # the last minute of the day in New York
    assert "master's degree" in item.description


@pytest.mark.parametrize(
    "posting, country, expected",
    [
        (job("PD", "2"), "Ethiopia", "yes"),
        (job("PD", "1", text=MISSION), "Ethiopia", "yes"),
        (job("PD", "1", text=MISSION), "Kenya", "unknown"),
        (job("PD", "1", text="This is a local recruitment."), "Ethiopia", "no"),
        (job("FS", "1"), "Kenya", "no"),
        (job("FS", "1"), "Ethiopia", "yes"),
        (job("NPO", "3"), "Ethiopia", "yes"),
        (job("NPO", "1"), "Ethiopia", "no"),
        (job("GS", "3"), "Ethiopia", "yes"),
        (job("GS", "2"), "Ethiopia", "no"),
        (job("INT", "2"), "Ethiopia", "yes"),
        (job("CON", "2", work="Home-based"), "Ethiopia", "yes"),
        (job("CON", "2", title="National Consultant", work="Home-based"), "Ethiopia", "unknown"),
        (job("CON", "2", work="Somalia"), "Ethiopia", "unknown"),
        (job("RLG", "1"), "Ethiopia", "unknown"),
        (job("GS", "?"), "Ethiopia", "unknown"),
    ],
)
def test_whom_the_un_recruits(posting, country, expected):
    assert access(un_job(posting, STATIONS), country) == expected


def test_people_living_abroad_can_take_local_jobs_but_not_national_ones():
    assert access(un_job(job("GS", "1"), STATIONS), "Ethiopia", ["Nairobi"]) == "yes"
    assert access(un_job(job("NPO", "1"), STATIONS), "Ethiopia", ["Nairobi"]) == "no"


def test_un_jobs_for_staff_are_left_out():
    assert un_job(job(title="Nurse - For Internal Candidates Only"), STATIONS) is None
    assert un_job(job(title="Nurse - For Internal and External Candidates"), STATIONS)


def au_page(grade="P2", until="January 4,2027 11:59 p.m. EAT", lang="en-US", title="Grants Officer", filler=""):
    return (
        f'<html lang="{lang}"><span itemprop="title">{title}</span><span itemprop="description"><p>Job Grade: {grade}</p>'
        f"<p>Location: Addis Ababa, Ethiopia</p><p>{filler}</p><p>Applications must be submitted no later than {until}.</p></span></html>"
    )


def test_au_jobs():
    officer = au_job(au_page(filler="word " * 4000), "https://jobs.au.int/job/1/")
    assert (officer.kind, officer.location, officer.deadline) == ("job", "Addis Ababa, Ethiopia", date(2027, 1, 4))
    assert [access(officer, c) for c in ("Ethiopia", "Nigeria", "Germany")] == ["yes", "yes", "no"]
    guard = au_job(au_page("GSB5"), "https://jobs.au.int/job/2/")
    assert [access(guard, c) for c in ("Ethiopia", "Nigeria")] == ["yes", "no"]
    assert au_job(au_page(lang="fr-FR"), "https://jobs.au.int/job/3/") is None
    assert au_job(au_page(title="Internship Program"), "https://jobs.au.int/job/4/").kind == "internship"


def test_a_deadline_with_last_years_date_is_not_believed():
    long_ago = date.today() - timedelta(days=350)
    assert au_job(au_page(until=f"{long_ago:%d %B, %Y}"), "https://jobs.au.int/job/1/").deadline is None


@pytest.fixture
def site(monkeypatch):
    """Answers in place of both sites, and counts the requests."""
    asked = []

    def answer(request):
        asked.append(request.url.path)
        path = request.url.path
        if path == "/robots.txt":
            return httpx.Response(404)
        if "filteredV2" in path:
            page = int(request.content.split(b'"page":')[1].split(b",")[0])
            jobs = [job("PD", "1", jobId=page * 100 + i) for i in range(100 if page == 0 else 1)]
            return httpx.Response(200, json={"data": {"count": 101, "list": jobs}})
        if "jo-filter" in path:
            place = {"name": "Nairobi", "countryName": "Kenya", "inspiraDutyStations": [{"code": "1"}]}
            return httpx.Response(200, json={"data": {"jl": {"values": [place]}}})
        if path == "/sitemap.xml":
            links = "".join(f"<url><loc>https://jobs.au.int/job/{i}/</loc></url>" for i in (1, 2))
            return httpx.Response(200, text=f'<urlset xmlns="http://www.google.com/schemas/sitemap/0.9">{links}</urlset>')
        return httpx.Response(200, text=au_page()) if path == "/job/1/" else httpx.Response(404)

    monkeypatch.setattr(web, "client", lambda: httpx.Client(transport=httpx.MockTransport(answer)))
    monkeypatch.setattr(institutions, "_read_before", {})
    return asked


def test_reading_the_sites(site):
    un = scraping.fetch(UNITED_NATIONS)
    assert (len(un.items), un.items[0].location) == (101, "Nairobi, Kenya")
    assert len(scraping.fetch(AFRICAN_UNION).items) == 1  # one page has just closed
    before = len(site)
    scraping.fetch(UNITED_NATIONS)
    assert len(site) == before  # the next account gets the same reading


def test_a_changed_format_is_reported(site, monkeypatch):
    monkeypatch.setattr(web, "client", lambda: httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text="{}"))))
    for url in (UNITED_NATIONS, AFRICAN_UNION):
        with pytest.raises(scraping.SourceError, match="format"):
            scraping.fetch(url)


def test_a_request_body_gets_through_the_address_check(monkeypatch):
    sent = []
    monkeypatch.setattr(web, "_addresses", lambda host: ["93.184.216.34"])
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", lambda self, r: sent.append(r.read()) or httpx.Response(200))
    with web.client() as client:
        web.download(client, "https://a.test/", {"page": 1})
    assert b"page" in sent[0]


def test_older_accounts_get_both_sites_once(tmp_path):
    import sqlite3

    path = tmp_path / "s.db"
    Store(path)
    db = sqlite3.connect(path)
    db.execute("DELETE FROM sources WHERE url IN (?, ?)", (UNITED_NATIONS, AFRICAN_UNION))
    db.execute("PRAGMA user_version = 5")
    db.commit()
    db.close()
    store = Store(path)
    added = [s for s in store.sources() if s.name in ("UN Careers", "African Union")]
    assert len(added) == 2
    store.delete_source(added[0].id)
    assert added[0].name not in [s.name for s in Store(path).sources()]
