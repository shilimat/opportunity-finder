import pytest
from fastapi.testclient import TestClient

from app import scraping, store
from app.config import settings
from app.main import app
from app.schemas import OpportunityIn
from app.scraping import Fetched, Site, SourceError


def listing(n, **kw):
    base = dict(title=f"Research role {n}", kind="job", location="Remote (Worldwide)", description="Research", source="x")
    return OpportunityIn(**base | dict(url=f"https://site.test/{n}") | kw)


@pytest.fixture
def site(tmp_path, monkeypatch):
    """One site. `reads` counts how often it was read; `items` is what it returns."""

    class Fake:
        reads = 0
        items = [listing(1), listing(2), listing(3), listing(4, kind="grant", title="Research grant")]

    def fetch(url, skills=(), done=()):
        Fake.reads += 1
        if Fake.items is None:
            raise SourceError("down")
        return Fetched(name="Board", method="feed", items=Fake.items)

    monkeypatch.setattr(settings, "db_path", tmp_path / "finder.db")
    monkeypatch.setattr(store, "DEFAULT_SITES", [Site("Board", "https://site.test/feed")])
    monkeypatch.setattr(scraping, "fetch", fetch)
    return Fake


def ask(c, country="Ethiopia", kind=("job", "grant")):
    return c.get("/api/showcase", params={"country": country, "kind": list(kind)})


def test_shows_real_listings_without_an_account(site):
    with TestClient(app) as c:
        found = ask(c).json()["listings"]
        ask(c, "Kenya")
    assert len(found) == 3
    assert [m["kind"] for m in found] == ["job", "grant", "job"]
    assert all(m["source"] == "Board" and "url" not in m for m in found)
    assert site.reads == 1


def test_leaves_out_listings_that_exclude_the_country(site):
    site.items = [listing(1, location="Remote (Germany)"), listing(2)]
    with TestClient(app) as c:
        assert [m["title"] for m in ask(c).json()["listings"]] == ["Research role 2"]
        assert len(ask(c, "Germany").json()["listings"]) == 2


def test_never_shows_what_is_in_an_account(site):
    with TestClient(app) as c:
        c.post("/api/auth/sign-up", json={"email": "me@example.com", "password": "correct horse"})
        c.get("/api/profile")
        app.state.stores[1].add([listing(9, title="Private Research")])
        assert "Private" not in ask(c).text


def test_a_failing_site_is_not_hammered(site):
    site.items = None
    with TestClient(app) as c:
        assert ask(c).json()["listings"] == []
        ask(c)
    assert site.reads == 1


def test_rejects_unknown_choices(site):
    with TestClient(app) as c:
        assert ask(c, "Atlantis").status_code == 400
        assert ask(c, kind=["x"]).status_code == 422
    assert site.reads == 0


def test_a_picked_listing_opens_after_signing_in(site):
    with TestClient(app) as c:
        id = ask(c).json()["listings"][0]["id"]
        assert c.post(f"/api/showcase/{id}").status_code == 401
        c.post("/api/auth/sign-up", json={"email": "me@example.com", "password": "correct horse"})
        kept = c.post(f"/api/showcase/{id}").json()
        assert kept["url"].startswith("https://site.test/") and kept["description"] == "Research"
        c.patch(f"/api/opportunities/{kept['id']}", json={"stage": "applied", "notes": "mine"})
        again = c.post(f"/api/showcase/{id}").json()
        assert (again["id"], again["stage"], again["notes"]) == (kept["id"], "applied", "mine")
        assert [m["opportunity"]["id"] for m in c.get("/api/matches").json()] == [kept["id"]]
        assert c.post("/api/showcase/999").status_code == 404
