"""One odd site or listing must not get in the way of the rest."""

import time

import pytest
from fastapi.testclient import TestClient

from app import scraping, store
from app.config import settings
from app.main import app
from app.matching import score
from app.requirements import years_for
from app.schemas import Opportunity, OpportunityIn, Profile, Source
from app.store import Store


def feed(*links):
    items = "".join(f"<item><title>Job {i}</title><link>{link}</link></item>" for i, link in enumerate(links))
    return f"<rss><channel><title>Board</title>{items}</channel></rss>".encode()


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DEFAULT_SITES", [])
    return Store(tmp_path / "s.db")


def test_a_broken_link_only_drops_its_own_listing():
    found = scraping.parse_feed(feed("https://a.test/1", "http://[bad/2", "https://a.test/3"), "https://a.test/feed")
    assert [str(i.url) for i in found.items] == ["https://a.test/1", "https://a.test/3"]


def test_one_failing_site_does_not_stop_the_others(monkeypatch):
    def fetch(url, *_):
        if "bad" in url:
            raise ValueError("something nobody thought of")
        return scraping.parse_feed(feed("https://a.test/1"), url)

    monkeypatch.setattr(scraping, "fetch", fetch)
    sites = [Source(id=i, name=n, url=f"https://{n}.test", method="feed") for i, n in enumerate(("bad", "good"))]
    bad, good = scraping.fetch_all(sites, [], set())
    assert isinstance(bad, scraping.SourceError) and len(good.items) == 1


@pytest.mark.parametrize("url", [f"https://{'a' * 70}.com/", "https://a..b/"])
def test_impossible_addresses_get_a_clear_error(url):
    with pytest.raises(scraping.SourceError):
        scraping.fetch(url)


def test_removing_a_site_keeps_others_with_the_same_name(db):
    names = [db.add_source("jobs.test", f"https://jobs.test/{page}", "page") for page in ("python", "design")]
    assert names == ["jobs.test", "jobs.test (2)"]
    db.add([OpportunityIn(title=n, url=f"https://jobs.test/{i}", source=n) for i, n in enumerate(names)])
    db.delete_source(db.sources()[0].id)
    assert [s.name for s in db.sources()] == ["jobs.test (2)"]
    assert [o.source for o in db.all()] == ["jobs.test (2)"]


def test_sites_that_already_share_a_name(db):
    with db._db() as raw:  # as older versions stored them
        raw.executemany("INSERT INTO sources (name, url, method) VALUES ('x', ?, 'page')", [("https://x/1",), ("https://x/2",)])
    db.add([OpportunityIn(title="Job", url="https://x.test/1", source="x")])
    first, second = db.sources()
    db.delete_source(first.id)
    assert [s.id for s in db.sources()] == [second.id] and len(db.all()) == 1
    db.delete_source(second.id)
    assert db.sources() == [] and db.all() == []


def test_repetitive_text_is_read_quickly():
    def years(text):
        return years_for(Opportunity(id=1, title="Dev", kind="job", url="https://e.com/1", source="t", description=text))

    start = time.perf_counter()
    years("you 5 years " * 830)
    assert time.perf_counter() - start < 2
    assert years("You bring more than 4 years of experience.") == 4
    assert years("You have worked for over 6 years.") == 6


def test_new_skills_make_the_country_search_due_again(db):
    def due():
        return {s.name for s in db.sources() if not s.checked}

    def save(*names):
        db.save_profile(Profile(country="Kenya", skills=[{"name": n} for n in names]))
        found = due()
        for site in db.sources():
            db.mark_checked(site.id)
        return found

    db.add_source("Feed", "https://a.test/feed", "feed")
    assert save() == {"Feed", "Himalayas for Kenya"}
    assert save("Python") == {"Himalayas for Kenya"}
    assert save("Python") == set()
    assert save(*"abcdef") == {"Himalayas for Kenya"}
    assert save(*"abcdefg") == set()  # only the first six are searched for


def test_skills_added_during_a_search_are_searched_for_next(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", tmp_path / "f.db")
    monkeypatch.setattr(store, "DEFAULT_SITES", [])
    searched = []

    def fetch(url, skills, done):
        if not searched:  # they finish setup while the first search runs
            c.put("/api/profile", json={"country": "Kenya", "skills": [{"name": "Python"}]})
        searched.append(skills)
        return scraping.parse_feed(feed("https://a.test/1"), url)

    monkeypatch.setattr(scraping, "fetch", fetch)
    with TestClient(app) as c:
        c.post("/api/auth/sign-up", json={"email": "a@example.com", "password": "correct horse"})
        c.put("/api/profile", json={"country": "Kenya"})
        for _ in range(3):
            c.post("/api/sources/check?automatic=true")
    assert searched == [[], ["Python"]]


def test_other_spellings_of_a_skill():
    listing = Opportunity(id=1, title="Analyst", kind="job", url="https://e.com/1", source="t", description="Excel and SQL")
    usual, other = (score(listing, Profile(skills=[{"name": n}])) for n in ("Excel", "Microsoft Excel"))
    assert other.score == usual.score and other.missing == ["SQL"]
