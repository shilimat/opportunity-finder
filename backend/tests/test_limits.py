"""What keeps one visitor from locking others out, or from spending the owner's money."""

from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app import accounts, ai, google, limits, scraping, store
from app.accounts import AccountError, Accounts
from app.config import settings
from app.main import app
from app.schemas import Analysis, CvSuggestions, OpportunityIn, PageListings, Source

ME = {"email": "me@example.com", "password": "correct horse"}
WRONG = ME | {"password": "wrong"}
PAGE = b"<html><body><a href='/job'>A job</a></body></html>"


@pytest.fixture
def site(tmp_path, monkeypatch):
    """Opens a browser at a given network address."""
    monkeypatch.setattr(settings, "db_path", tmp_path / "finder.db")
    monkeypatch.setattr(store, "DEFAULT_SITES", [])
    with TestClient(app):
        yield lambda address="203.0.113.1": TestClient(app, client=(address, 5000))


def test_strangers_cannot_lock_you_out(site):
    site().post("/api/auth/sign-up", json=ME)
    stranger, owner = site("198.51.100.7"), site()
    codes = [stranger.post("/api/auth/sign-in", json=WRONG).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
    assert owner.post("/api/auth/sign-in", json=ME).status_code == 204


def test_one_network_cannot_try_many_accounts(site, monkeypatch):
    monkeypatch.setattr(accounts, "MAX_NETWORK_FAILURES", 3)
    tries = [ME | {"email": f"{i}@example.com"} for i in range(4)]
    assert [site().post("/api/auth/sign-in", json=t).status_code for t in tries] == [401, 401, 401, 429]


def test_guessing_from_many_networks_stops(site, monkeypatch):
    monkeypatch.setattr(accounts, "MAX_EMAIL_FAILURES", 3)
    codes = [site(f"198.51.100.{i}").post("/api/auth/sign-in", json=WRONG).status_code for i in range(4)]
    assert codes == [401, 401, 401, 429]


def test_tries_at_the_same_time_all_count(site, monkeypatch):
    monkeypatch.setattr(accounts, "MAX_FAILURES", 3)
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: site().post("/api/auth/sign-in", json=WRONG).status_code, range(8)))
    assert sorted(codes) == [401] * 3 + [429] * 5


def test_signing_in_correctly_is_never_limited(site, monkeypatch):
    monkeypatch.setattr(accounts, "MAX_EMAIL_FAILURES", 2)
    monkeypatch.setattr(accounts, "MAX_NETWORK_FAILURES", 2)
    site().post("/api/auth/sign-up", json=ME)
    assert [site().post("/api/auth/sign-in", json=ME).status_code for _ in range(5)] == [204] * 5


def test_password_change_is_limited_by_your_own_tries_only(site, monkeypatch):
    monkeypatch.setattr(accounts, "MAX_FAILURES", 2)
    monkeypatch.setattr(accounts, "MAX_EMAIL_FAILURES", 2)
    owner = site()
    owner.post("/api/auth/sign-up", json=ME)
    for i in range(3):
        site(f"198.51.100.{i}").post("/api/auth/sign-in", json=WRONG)
    change = {"current": "wrong", "new": "a new password"}
    assert owner.post("/api/auth/password", json=change).status_code == 400
    assert owner.post("/api/auth/password", json=change | {"current": ME["password"]}).status_code == 204
    assert [owner.post("/api/auth/password", json=change).status_code for _ in range(3)] == [400, 400, 429]


def test_limits_end(monkeypatch):
    now = 1000.0
    monkeypatch.setattr(limits.time, "time", lambda: now)
    limiter, rule = limits.Limiter(), limits.Rule(("x",), 1, 60)
    assert limiter.take(rule) and not limiter.take(rule)
    now += 61
    assert limiter.take(rule)


def test_an_ipv6_network_counts_once():
    assert limits.network("2001:db8::1") == limits.network("2001:db8::ffff:2") != limits.network("2001:db8:0:1::1")
    assert limits.network("203.0.113.1") != limits.network("203.0.113.2")


def test_sign_ups_from_one_network(site, monkeypatch):
    monkeypatch.setattr(accounts, "MAX_SIGN_UPS", 2)

    def sign_up(i, address):
        return site(address).post("/api/auth/sign-up", json=ME | {"email": f"{i}@example.com"}).status_code

    assert [sign_up(i, "203.0.113.1") for i in range(3)] == [204, 204, 429]
    assert sign_up(3, "203.0.113.2") == 204


def test_a_full_site_takes_no_new_accounts(site, monkeypatch):
    monkeypatch.setattr(settings, "max_accounts", 1)
    monkeypatch.setattr(settings, "google_client_id", "id")
    monkeypatch.setattr(settings, "google_client_secret", "secret")
    assert site().get("/api/auth/me").json()["open"] is True
    site().post("/api/auth/sign-up", json=ME)
    assert site().get("/api/auth/me").json()["open"] is False
    assert site().post("/api/auth/sign-up", json=ME | {"email": "b@example.com"}).status_code == 403
    monkeypatch.setattr(google, "finish", lambda *_: ("g1", "new@gmail.com", True))
    back = site().get("/api/auth/google/callback?code=c&state=s", follow_redirects=False)
    assert back.headers["location"].endswith("?google=full")
    assert site().post("/api/auth/sign-in", json=ME).status_code == 204


def test_the_last_place_goes_to_one_person(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "max_accounts", 1)
    everyone = Accounts(tmp_path / "accounts.db")

    def join(i):
        try:
            return bool(everyone.with_google(f"g{i}", f"{i}@gmail.com", True))
        except AccountError:
            return False

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(join, range(8))) == 1


# AI


@pytest.fixture
def claude(monkeypatch):
    """Stands in for Claude and counts what would be paid for."""
    paid = []
    answers = {
        Analysis: Analysis(fit="strong", summary="Fits.", strengths=[], gaps=[], next_step="Apply."),
        CvSuggestions: CvSuggestions(skills=[], interests=[], degree="", years=None),
        PageListings: PageListings(listings=[]),
    }

    class Claude:
        beta = property(lambda self: self)
        messages = property(lambda self: self)

        def __init__(self, **_): ...
        def __enter__(self):
            return self

        def __exit__(self, *_): ...
        def parse(self, output_format, **_):
            paid.append(output_format)
            return SimpleNamespace(stop_reason="end_turn", parsed_output=answers[output_format])

    monkeypatch.setattr(ai.anthropic, "Anthropic", Claude)
    monkeypatch.setattr(scraping, "_get", lambda client, url, rules=None: httpx.Response(200, content=PAGE, request=httpx.Request("GET", url)))
    return paid


def join(site, email):
    c = site()
    c.post("/api/auth/sign-up", json=ME | {"email": email})
    c.get("/api/profile")
    mine = app.state.stores[c.get("/api/auth/me").json()["user"]["id"]]
    mine.add([OpportunityIn(title="Job", url="https://a.test/1", source="t")])
    mine.add_source("page", "https://a.test/list", "page")
    return c


ACTIONS = [
    lambda c: c.post("/api/opportunities/1/analyze"),
    lambda c: c.post("/api/profile/from-cv", content=b"%PDF-1.4"),
    lambda c: c.post("/api/sources", json={"url": "https://b.test/list"}),
]


@pytest.mark.parametrize("act", ACTIONS)
def test_every_ai_feature_counts(site, claude, monkeypatch, act):
    monkeypatch.setattr(settings, "ai_daily_per_person", 1)
    c = join(site, "a@example.com")
    c.post("/api/opportunities/1/analyze")
    refused = act(c)
    assert refused.status_code == 429 and "today" in refused.json()["detail"] and len(claude) == 1
    assert act(join(site, "b@example.com")).status_code != 429 and len(claude) == 2


def test_reading_pages_counts_too(site, claude, monkeypatch):
    monkeypatch.setattr(settings, "ai_daily_per_person", 1)
    c = join(site, "a@example.com")
    c.post("/api/sources/check")
    assert len(claude) == 1
    assert "today" in c.post("/api/sources/check").json()["errors"][0] and len(claude) == 1


def test_everyone_together_has_a_limit(site, claude, monkeypatch):
    monkeypatch.setattr(settings, "ai_daily_total", 1)
    codes = [join(site, f"{n}@example.com").post("/api/opportunities/1/analyze").status_code for n in "ab"]
    assert codes == [200, 429] and len(claude) == 1


def test_no_limit_by_default(site, claude):
    c = join(site, "a@example.com")
    assert {c.post("/api/opportunities/1/analyze").status_code for _ in range(30)} == {200}


def test_the_ai_limit_holds_for_requests_at_the_same_time_and_after_a_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "ai_daily_per_person", 3)

    def use(_):
        try:
            Accounts(tmp_path / "accounts.db").use_ai(1)
            return True
        except AccountError:
            return False

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(use, range(8))) == 3


def test_requests_claude_turns_away_are_free(site, monkeypatch):
    monkeypatch.setattr(settings, "ai_daily_per_person", 1)
    real = ai.anthropic.Anthropic
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(ai.anthropic, "Anthropic", lambda **kw: real(api_key="", **kw))
    c = join(site, "a@example.com")
    assert [c.post("/api/opportunities/1/analyze").status_code for _ in range(3)] == [502] * 3
