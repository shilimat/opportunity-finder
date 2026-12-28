import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import ai, scraping, store
from app.config import settings
from app.main import app
from app.matching import contains, score
from app.schemas import Analysis, CvSuggestions, Opportunity, OpportunityIn, OpportunityUpdate, PageListing, Profile

FEED = b"""<rss version="2.0"><channel><title>Board</title>
<item><title>Marketing Intern</title><link>https://site.test/1</link>
<description>&lt;p&gt;Learn &lt;b&gt;SEO&lt;/b&gt;&lt;/p&gt;</description></item>
<item><title>Unsafe</title><link>javascript:alert(1)</link></item>
</channel></rss>"""
ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom"><title>Atom board</title><entry><title>Dev</title>
<link rel="self" href="/self"/><link href="/jobs/1"/><summary>Python</summary></entry></feed>"""


def sign_up(c, email="me@example.com"):
    assert c.post("/api/auth/sign-up", json={"email": email, "password": "correct horse"}).status_code == 204


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Ten known listings and no sites, so nothing here touches the internet."""
    monkeypatch.setattr(settings, "db_path", tmp_path / "test.db")
    monkeypatch.setattr(store, "DEFAULT_SITES", [])
    samples = json.loads((Path(__file__).parent / "samples.json").read_text("utf-8"))
    with TestClient(app) as c:
        sign_up(c)
        c.get("/api/profile")  # opens this account's file
        app.state.stores[1].add(
            [OpportunityIn(**{k: v for k, v in s.items() if k != "deadline_in_days"}, source="t") for s in samples]
        )
        yield c


def opportunity(**kw):
    base = dict(id=1, title="Developer", kind="job", url="https://example.com/1", source="t")
    return Opportunity(**base | kw)


def skills(*names, level="expert"):
    return [{"name": n, "level": level} for n in names]


def test_contains_whole_terms():
    assert not contains("JavaScript", "java")
    assert contains("Needs C++ and React.", "c++")
    assert not contains("You will excel and go far", "Excel")
    assert not contains("You will excel and go far", "Go")


def test_empty_profile_is_not_rated():
    m = score(opportunity(description="Python"), Profile())
    assert m.fit is None and not m.excluded


def test_skills_levels_and_gaps():
    o = opportunity(description="Python and Docker, on K8s")
    m = score(o, Profile(skills=skills("python", "Kubernetes")))
    assert m.missing == ["Docker"]
    assert m.score == 67
    assert "python and Kubernetes" in m.why
    assert score(o, Profile(skills=skills("python", "Kubernetes", level="learning"))).score == 33


def test_weights_change_the_result():
    o = opportunity(description="Python", location="Oslo")
    profile = dict(skills=skills("Python"), cities=["Berlin"])
    high = score(o, Profile(**profile, weights={"location": "high"}))
    low = score(o, Profile(**profile, weights={"location": "low"}))
    assert high.score < low.score


@pytest.mark.parametrize(
    "location, profile, ok",
    [
        ("Remote", dict(workplaces=["remote"], cities=["Berlin"]), True),
        ("Remote", dict(workplaces=["onsite"]), False),
        ("Berlin, Germany", dict(workplaces=["remote"]), False),
        ("Berlin (hybrid)", dict(workplaces=["hybrid"], cities=["Berlin"]), True),
        ("Oslo", dict(cities=["Berlin"]), False),
        ("Worldwide", dict(workplaces=["remote"], cities=["Berlin"]), True),
    ],
)
def test_location(location, profile, ok):
    assert (score(opportunity(location=location), Profile(**profile)).score == 100) is ok


def test_title_hints_at_experience():
    o = opportunity(title="Senior Python developer")
    result = {y: score(o, Profile(skills=skills("Python"), years=y)).score for y in (6, 3, 0)}
    assert result[6] > result[3] > result[0]


def test_exclusions():
    today = date.today()
    assert score(opportunity(), Profile(kinds=["grant"])).excluded
    assert score(opportunity(organization="Acme"), Profile(hidden=["acme"])).excluded
    assert score(opportunity(deadline=today - timedelta(days=1)), Profile()).excluded
    assert not score(opportunity(deadline=today), Profile(kinds=["job"])).excluded


def test_profile_is_saved_and_previewed(client):
    assert client.get("/api/profile").json()["profile"]["onboarded"] is False
    body = {"skills": skills("Python", "SQL", "pandas"), "kinds": ["internship"]}
    state = client.put("/api/profile", json=body).json()
    assert state["preview"]["top"]["opportunity"]["title"] == "Sample: Data Science Internship"
    assert state["preview"]["strong"] == 1
    assert client.get("/api/profile").json() == state


def test_suggestions_leave_out_owned_skills(client):
    preview = client.put("/api/profile", json={"skills": skills("React")}).json()["preview"]
    assert len(preview["suggested_skills"]) == 6
    assert "React" not in preview["suggested_skills"]
    assert "TypeScript" in preview["suggested_skills"]


def test_stage_and_notes(client):
    assert client.patch("/api/opportunities/1", json={"stage": "applied"}).json()["stage"] == "applied"
    updated = client.patch("/api/opportunities/1", json={"notes": "Call Sam"}).json()
    assert (updated["stage"], updated["notes"]) == ("applied", "Call Sam")
    assert client.patch("/api/opportunities/1", json={"stage": "nope"}).status_code == 422
    assert client.patch("/api/opportunities/999", json={}).status_code == 404


def test_feeds():
    rss = scraping.parse_feed(FEED, "https://site.test/feed")
    [item] = rss.items
    assert (rss.name, item.kind, item.description) == ("Board", "internship", "Learn SEO")
    [entry] = scraping.parse_feed(ATOM, "https://site.test/feed").items
    assert str(entry.url) == "https://site.test/jobs/1"
    assert scraping.parse_feed(b"<html><p>Hi</html>", "https://site.test") is None


def test_page_links_come_from_the_page(monkeypatch):
    def fake(text):
        assert "Dev job [1]" in text.replace("\n", " ")
        base = dict(title="Dev", organization="", kind="job", location="", description="")
        return [
            PageListing(**base, deadline="2030-01-02", link=1),
            PageListing(**base, deadline="soon", link=99),
        ]

    monkeypatch.setattr(ai, "read_listings", fake)
    page = '<a href="/">Home</a><a href="/j/1">Dev job</a><script>x</script>'
    [item] = scraping.read_page(page, "https://site.test/jobs").items
    assert (str(item.url), item.deadline) == ("https://site.test/j/1", date(2030, 1, 2))


def test_many_unreachable_sites_give_one_message(client, monkeypatch):
    def fetch(url, *rest):
        if "down" in url:
            raise scraping.Unreachable("no answer")
        return scraping.parse_feed(FEED, url)

    monkeypatch.setattr(scraping, "fetch", fetch)
    for n in ("up", "down1", "down2"):
        monkeypatch.setattr(scraping, "fetch", lambda url, *rest, n=n: scraping.parse_feed(FEED.replace(b"Board", n.encode()), url))
        assert client.post("/api/sources", json={"url": f"https://{n}.test"}).status_code == 200
    monkeypatch.setattr(scraping, "fetch", fetch)
    assert client.post("/api/sources/check").json()["errors"] == ["Couldn't reach down1 and down2. Try again later."]

    def offline(url, *rest):
        raise scraping.Unreachable("no answer")

    monkeypatch.setattr(scraping, "fetch", offline)
    [message] = client.post("/api/sources/check").json()["errors"]
    assert message.startswith("Couldn't reach 3 of 3 sites. There may be a problem with the internet connection")


def test_adding_a_source(client, monkeypatch):
    client.patch("/api/opportunities/1", json={"stage": "saved"})
    monkeypatch.setattr(scraping, "fetch", lambda url, *rest: scraping.parse_feed(FEED, url))
    link = {"url": "https://site.test/feed"}
    assert client.post("/api/sources", json=link).json()["added"] == 1
    assert client.post("/api/sources", json=link).status_code == 409
    assert len(client.get("/api/matches").json()) == 11
    assert client.post("/api/sources/check").json() == {"added": 0, "errors": []}

    def fail(url, *rest):
        raise scraping.SourceError("down")

    monkeypatch.setattr(scraping, "fetch", fail)
    assert client.post("/api/sources/check").json()["errors"] == ["Board: down"]
    assert client.post("/api/sources", json={"url": "https://b.test"}).status_code == 502
    [source] = client.get("/api/sources").json()
    assert client.delete(f"/api/sources/{source['id']}").status_code == 204
    assert client.get("/api/sources").json() == []
    assert len(client.get("/api/matches").json()) == 10  # its untouched listing went too


def test_cv(client, monkeypatch):
    found = CvSuggestions(skills=skills("Python"), interests=["AI"], degree="bachelor", years=3)
    monkeypatch.setattr(ai, "read_cv", lambda pdf: found)
    assert client.post("/api/profile/from-cv", content=b"%PDF-1.7").json()["years"] == 3
    assert client.post("/api/profile/from-cv", content=b"hello").status_code == 400


def test_analyze(client, monkeypatch):
    result = Analysis(fit="strong", summary="s", strengths=[], gaps=[], next_step="n")
    monkeypatch.setattr(ai, "analyze", lambda o, p: result)
    assert client.post("/api/opportunities/1/analyze").json()["fit"] == "strong"
    assert client.post("/api/opportunities/999/analyze").status_code == 404


def test_analyze_without_credentials(client, monkeypatch):
    # An empty key means "no credentials", whatever is set up on this machine.
    real = ai.anthropic.Anthropic
    monkeypatch.setattr(ai.anthropic, "Anthropic", lambda **kw: real(api_key="", **kw))
    r = client.post("/api/opportunities/1/analyze")
    assert r.status_code == 502
    assert "credentials" in r.json()["detail"]


def test_knowing_half_the_skills_is_a_good_match():
    o = opportunity(description="React, TypeScript, Node.js and PostgreSQL")
    fit = lambda *names: score(o, Profile(skills=skills(*names, level="good"))).fit
    assert fit("React") == "weak"
    assert fit("React", "TypeScript") == "good"
    assert fit("React", "TypeScript", "Node.js", "PostgreSQL") == "strong"


def test_default_sites_are_connected_once(tmp_path):
    path = tmp_path / "new.db"
    first = store.Store(path)
    assert len(first.sources()) == len(scraping.DEFAULT_SITES)
    first.delete_source(first.sources()[0].id)
    assert len(store.Store(path).sources()) == len(scraping.DEFAULT_SITES) - 1


def test_automatic_checks_skip_recent_and_paid_sites(client, monkeypatch):
    read = []

    def fake(url, *rest):
        read.append(url)
        return scraping.parse_feed(FEED, url)

    monkeypatch.setattr(scraping, "fetch", fake)
    app.state.stores[1].add_source("Free", "https://a.test/", "feed")
    app.state.stores[1].add_source("Paid", "https://b.test/", "page")
    assert client.post("/api/sources/check?automatic=true").json()["added"] == 1
    client.post("/api/sources/check?automatic=true")
    assert read == ["https://a.test/"]
    client.post("/api/sources/check")
    assert len(read) == 3


def test_known_feed_details():
    wwr = b"""<rss><channel><title>x</title><item><title>Acme: Python Developer</title><region>Canada</region>
    <skills>SQL</skills><link>https://w.test/1?utm_source=x&amp;id=2</link></item></channel></rss>"""
    [job] = scraping.parse_feed(wwr, "https://weworkremotely.com/remote-jobs.rss").items
    assert (job.organization, job.title, job.location) == ("Acme", "Python Developer", "Remote (Canada)")
    assert str(job.url) == "https://w.test/1?id=2" and "SQL" in job.description

    posts = b"""<rss><channel><title>x</title>
    <item><title>Essay Contest</title><link>https://o.test/1</link><category>Contests</category>
    <description>Deadline: January 31st, 2027 Apply now</description></item>
    <item><title>Top 10</title><link>https://o.test/2</link><category>Weekly Roundup</category></item>
    </channel></rss>"""
    [post] = scraping.parse_feed(posts, "https://opportunitydesk.org/feed/").items
    assert (post.kind, post.deadline) == ("other", date(2027, 1, 31))


def test_arbeitnow():
    job = dict(title="Intern Data", company_name="Acme", location="Berlin", remote=False,
               description="&lt;ul&gt;&lt;li&gt;SQL&lt;/li&gt;&lt;/ul&gt;", url="https://a.test/1")
    [item] = scraping.parse_arbeitnow(json.dumps({"data": [job]}).encode()).items
    assert (item.kind, item.location, item.description) == ("internship", "Berlin", "\u2022 SQL")
    with pytest.raises(scraping.SourceError):
        scraping.parse_arbeitnow(b"<html>")


@pytest.mark.parametrize("text, expected", [
    ("Deadline: January 17, 2027 Applications", date(2027, 1, 17)),
    ("Application Deadline: Friday, January 8, 2027.", date(2027, 1, 8)),
    ("Application Deadline: \xa025 January 2027.", date(2027, 1, 25)),
    ("Application Deadline: Varying by Institutions", None),
    ("Deadline: February 31, 2027", None),
    ("Deadline: 17 Feb 2027 (annual)", date(2027, 2, 17)),
    ("Bewerbungsfrist: 5. Januar 2027", date(2027, 1, 5)),
    ("Strong at meeting deadlines. Start: 1 March 2027", None),
])
def test_deadlines(text, expected):
    assert scraping.find_deadline(text) == expected


def test_nothing_in_common_is_weak():
    o = opportunity(title="Dental Assistant", location="Remote")
    assert score(o, Profile(skills=skills("Python"), workplaces=["remote"])).fit == "weak"


def test_remote_but_limited_to_a_country():
    o = opportunity(location="Remote (Canada)", description="Python")
    texts = lambda **kw: [c.text for c in score(o, Profile(workplaces=["remote"], **kw)).checks]
    assert texts(cities=["Berlin"]) == ["Remote, but only from Canada"]
    assert texts(cities=["Canada"]) == ["Remote (Canada) works for you"]


def test_passing_mentions_do_not_make_a_match():
    ad = "We offer health insurance and use Python. " + "Lorem ipsum dolor sit amet. " * 60
    o = opportunity(title="Electrical Engineer", description=ad)
    m = score(o, Profile(skills=skills("Python", "React"), interests=["Health"]))
    assert m.fit == "weak" and "Health" not in m.why
    about = score(o.model_copy(update={"title": "Python Developer, Health"}), Profile(skills=skills("Python"), interests=["Health"]))
    assert about.fit == "strong"


def test_known_listing_gets_its_missing_deadline(tmp_path):
    db = store.Store(tmp_path / "d.db")
    item = OpportunityIn(title="Grant", url="https://g.test/1", source="t")
    assert db.add([item]) == 1
    assert db.add([item.model_copy(update={"deadline": date(2027, 1, 2)})]) == 0
    assert db.add([item]) == 0
    assert db.all()[0].deadline == date(2027, 1, 2)


def test_company_closed_to_a_country_and_languages():
    profile = Profile(country="Ethiopia", skills=[{"name": "Python"}])

    def job(title, organization):
        return score(opportunity(title=title, organization=organization, location="Remote (Worldwide)"), profile)

    closed = job("Python Developer", "micro1")
    assert closed.access == "no" and closed.fit == "weak"
    assert job("Python Developer", "Acme").access == "yes"
    khmer = job("Khmer Python Teacher", "Acme")
    assert khmer.fit == "weak" and "Khmer" in khmer.missing


def test_pay():
    assert scraping._pay(8, 65, "USD", "hourly") == "$8 to $65 per hour"
    assert scraping._pay(60, 60, "EUR", "hourly") == "EUR 60 per hour"
    assert scraping._pay(None, None, None, "annual") == ""


def test_ai_training_listings_are_removed_unless_saved(tmp_path):
    path = tmp_path / "f.db"
    old = store.Store(path)
    items = [OpportunityIn(title=t, url=f"https://example.org/{t}", source=s)
             for t, s in (("a", "G2i"), ("b", "G2i"), ("c", "Remotive"))]
    old.add_source("G2i", "https://example.org/", "feed")
    old.add(items)
    saved = next(o for o in old.all() if o.title == "b")
    old.update(saved.id, OpportunityUpdate(stage="saved"))
    with old._db() as db:
        db.execute("PRAGMA user_version = 4")
    new = store.Store(path)
    assert {o.title for o in new.all()} == {"b", "c"}
    assert "G2i" not in {s.name for s in new.sources()}


@pytest.mark.parametrize(
    "location, country, expected",
    [
        ("Remote (Kenya)", "Ethiopia", "remote"),
        ("Worldwide", "Ethiopia", "remote"),
        ("Addis Ababa", "Ethiopia", "home"),
        ("Hawassa, Ethiopia", "Ethiopia", "home"),
        ("Nairobi, Kenya", "Ethiopia", "abroad"),
        ("Nairobi, Kenya", "", "abroad"),
        ("", "Ethiopia", ""),
    ],
)
def test_where_a_listing_is(location, country, expected):
    text = "At least 5 years of experience."
    o = Opportunity(id=1, kind="job", title="Officer", url="https://a.test/1", source="A", location=location, description=text)
    found = score(o, Profile(country=country))
    assert (found.where, found.years) == (expected, 5)
