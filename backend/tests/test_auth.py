import base64
import json
import time
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient

from app import accounts, google, scraping, store
from app.config import settings
from app.main import app

ME = {"email": "me@example.com", "password": "correct horse"}
OTHER = {"email": "other@example.com", "password": "battery staple"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", tmp_path / "finder.db")
    monkeypatch.setattr(settings, "public_url", "http://testserver")
    monkeypatch.setattr(settings, "google_client_id", "our-app")
    monkeypatch.setattr(settings, "google_client_secret", "shh")
    monkeypatch.setattr(store, "DEFAULT_SITES", [])
    with TestClient(app, follow_redirects=False) as c:
        yield c


def me(client):
    return client.get("/api/auth/me").json()["user"]


def test_everything_else_needs_an_account(client):
    open_paths = {"/api/health", "/api/showcase"}  # showcase has its own tests
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        if path in open_paths or path.startswith("/api/auth/"):
            continue
        for method in methods:
            assert client.request(method, path.replace("{id}", "1")).status_code == 401, (method, path)
            checked += 1
    assert checked >= 11


def test_sign_up_in_and_out(client):
    assert me(client) is None
    response = client.post("/api/auth/sign-up", json=ME | {"email": " Me@Example.com "})
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert me(client)["email"] == "me@example.com"
    old = client.cookies["of_session"]
    client.post("/api/auth/sign-out")
    assert me(client) is None
    client.cookies.set("of_session", old)
    assert me(client) is None  # ended on the server too
    client.cookies.clear()
    assert client.post("/api/auth/sign-in", json=ME | {"password": "wrong"}).status_code == 401
    assert client.post("/api/auth/sign-in", json=ME).status_code == 204
    assert me(client)


def test_sign_up_rules(client):
    bad = [{"email": "nope"}, {"email": "a@b"}, {"email": "a b@c.de"}, {"password": "short"}]
    assert [client.post("/api/auth/sign-up", json=ME | b).status_code for b in bad] == [422] * 4
    client.post("/api/auth/sign-up", json=ME)
    assert client.post("/api/auth/sign-up", json=ME).status_code == 409


def test_accounts_cannot_see_each_other(client):
    client.post("/api/auth/sign-up", json=ME)
    client.put("/api/profile", json={"country": "Ethiopia", "note": "private"})
    client.cookies.clear()
    client.post("/api/auth/sign-up", json=OTHER)
    assert client.get("/api/profile").json()["profile"]["note"] == ""
    assert client.get("/api/sources").json() == []
    client.cookies.clear()
    client.post("/api/auth/sign-in", json=ME)
    assert client.get("/api/profile").json()["profile"]["note"] == "private"


def test_first_account_keeps_earlier_data(client):
    assert client.get("/api/auth/me").json()["keeps_data"] is False
    with store.Store(settings.db_path)._db() as db:
        db.execute("INSERT INTO profile VALUES (1, ?)", ('{"note": "from before"}',))
    assert client.get("/api/auth/me").json()["keeps_data"] is True
    client.post("/api/auth/sign-up", json=ME)
    assert client.get("/api/profile").json()["profile"]["note"] == "from before"
    assert client.get("/api/auth/me").json()["keeps_data"] is False


def test_too_many_tries(client, monkeypatch):
    monkeypatch.setattr(accounts, "MAX_FAILURES", 3)
    client.post("/api/auth/sign-up", json=ME)
    wrong = ME | {"password": "wrong"}
    assert [client.post("/api/auth/sign-in", json=wrong).status_code for _ in range(4)] == [401, 401, 401, 429]
    assert client.post("/api/auth/sign-in", json=ME).status_code == 429


def test_change_password_signs_out_elsewhere(client):
    client.post("/api/auth/sign-up", json=ME)
    elsewhere = client.cookies["of_session"]
    change = {"current": "wrong", "new": "a new password"}
    assert client.post("/api/auth/password", json=change).status_code == 400
    assert client.post("/api/auth/password", json=change | {"current": ME["password"]}).status_code == 204
    assert me(client)
    client.cookies.clear()
    client.cookies.set("of_session", elsewhere)
    assert me(client) is None


def test_session_expires(client, monkeypatch):
    client.post("/api/auth/sign-up", json=ME)
    now = time.time()
    monkeypatch.setattr(accounts.time, "time", lambda: now + accounts.SESSION_SECONDS + 1)
    assert me(client) is None


def test_files_hold_no_secrets(client):
    client.post("/api/auth/sign-up", json=ME)
    content = settings.accounts_path.read_bytes()
    assert ME["password"].encode() not in content and client.cookies["of_session"].encode() not in content


def test_other_sites_cannot_act_for_you(client):
    client.post("/api/auth/sign-up", json=ME)
    for site, status in (("cross-site", 403), ("same-site", 403), ("same-origin", 200)):
        assert client.put("/api/profile", json={}, headers={"Sec-Fetch-Site": site}).status_code == status


def go_to_google(client, monkeypatch, claims=None, **callback):
    """Plays Google's part: checks what we send, then answers with these claims."""
    asked = client.get("/api/auth/google")
    query = {k: v[0] for k, v in parse_qs(urlsplit(asked.headers["location"]).query).items()}
    assert query["redirect_uri"] == "http://testserver/api/auth/google/callback"
    claims = {"iss": "https://accounts.google.com", "aud": "our-app", "exp": time.time() + 60, "nonce": query["nonce"],
              "sub": "g1", "email": "Me@gmail.com", "email_verified": True} | (claims or {})

    def post(url, data, timeout):
        challenge = base64.urlsafe_b64encode(google.hashlib.sha256(data["code_verifier"].encode()).digest())
        assert challenge.rstrip(b"=").decode() == query["code_challenge"] and data["code"] == "c"
        token = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
        return httpx.Response(200, json={"id_token": f"h.{token}.s"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(google.httpx, "post", post)
    params = {"code": "c", "state": query["state"]} | callback
    return client.get("/api/auth/google/callback", params=params).headers["location"]


def test_google_creates_then_finds_the_account(client, monkeypatch):
    assert go_to_google(client, monkeypatch) == "http://testserver/"
    first = me(client)
    assert first["email"] == "me@gmail.com" and first["has_google"] and not first["has_password"]
    client.cookies.clear()
    go_to_google(client, monkeypatch, {"email": "renamed@gmail.com"})
    assert me(client)["id"] == first["id"]


@pytest.mark.parametrize("claims", [
    {"aud": "another-app"}, {"iss": "https://evil.test"}, {"exp": 1}, {"nonce": "old"}, {"email_verified": False},
])
def test_google_rejects_bad_answers(client, monkeypatch, claims):
    assert go_to_google(client, monkeypatch, claims).endswith("?google=failed")
    assert me(client) is None


def test_google_needs_the_same_browser(client, monkeypatch):
    assert go_to_google(client, monkeypatch, state="forged").endswith("?google=failed")
    client.cookies.clear()
    assert client.get("/api/auth/google/callback?code=c&state=").headers["location"].endswith("?google=failed")
    assert go_to_google(client, monkeypatch, error="access_denied").endswith("?google=cancelled")


def test_google_owner_takes_over_an_unconfirmed_sign_up(client, monkeypatch):
    squatter = {"email": "me@gmail.com", "password": "correct horse"}
    client.post("/api/auth/sign-up", json=squatter)
    old = client.cookies["of_session"]
    client.cookies.clear()
    go_to_google(client, monkeypatch)
    assert me(client)["id"] == 1
    client.cookies.clear()
    client.cookies.set("of_session", old)
    assert me(client) is None
    assert client.post("/api/auth/sign-in", json=squatter).status_code == 401


def test_google_does_not_take_over_other_mailboxes(client, monkeypatch):
    client.post("/api/auth/sign-up", json=ME)
    client.cookies.clear()
    assert go_to_google(client, monkeypatch, {"email": ME["email"]}).endswith("?google=exists")


def test_google_off(client, monkeypatch):
    monkeypatch.setattr(settings, "google_client_secret", "")
    assert client.get("/api/auth/me").json()["google"] is False
    assert client.get("/api/auth/google").headers["location"].endswith("?google=unavailable")


@pytest.mark.parametrize("url", ["http://127.0.0.1:8000/x", "http://localhost/", "http://192.168.1.1/", "http://[::1]/"])
def test_sites_on_the_private_network_are_refused(url):
    with pytest.raises(scraping.SourceError, match="private"):
        scraping.fetch(url)


def test_wrong_password_mentions_google_only_when_it_is_set_up(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", tmp_path / "g.db")
    monkeypatch.setattr(settings, "google_client_id", "")
    body = {"email": "nobody@example.com", "password": "wrong horse"}
    with TestClient(app) as c:
        assert c.post("/api/auth/sign-in", json=body).json()["detail"] == "Wrong email or password."
        monkeypatch.setattr(settings, "google_client_id", "id")
        monkeypatch.setattr(settings, "google_client_secret", "secret")
        answer = c.post("/api/auth/sign-in", json=body)
        assert answer.status_code == 401 and "Google" in answer.json()["detail"]


def delete(client, proof):
    return client.post("/api/account/delete", json={"proof": proof})


def test_deleting_an_account_removes_everything(client, tmp_path):
    client.post("/api/auth/sign-up", json=OTHER)
    client.put("/api/profile", json={"country": "Ghana"})
    client.cookies.clear()
    client.post("/api/auth/sign-up", json=ME)
    client.put("/api/profile", json={"country": "Kenya"})
    cookie, file = client.cookies["of_session"], tmp_path / "users" / "2.db"
    assert file.exists()
    assert delete(client, "wrong").status_code == 400
    assert file.exists() and me(client)

    assert delete(client, ME["password"]).status_code == 204
    assert not file.exists()
    assert "of_session" not in client.cookies
    client.cookies.set("of_session", cookie)
    assert client.get("/api/profile").status_code == 401
    client.cookies.clear()
    assert client.post("/api/auth/sign-in", json=ME).status_code == 401

    # The same email starts from nothing, and other people keep theirs.
    client.post("/api/auth/sign-up", json=ME)
    assert me(client)["id"] == 3
    assert client.get("/api/profile").json()["profile"]["country"] == ""
    client.cookies.clear()
    client.post("/api/auth/sign-in", json=OTHER)
    assert client.get("/api/profile").json()["profile"]["country"] == "Ghana"


def test_deleting_the_first_account_frees_nothing_for_the_next(client):
    client.post("/api/auth/sign-up", json=ME)
    client.put("/api/profile", json={"country": "Kenya"})
    delete(client, ME["password"])
    assert not settings.db_path.exists()
    assert client.get("/api/auth/me").json()["keeps_data"] is False
    client.post("/api/auth/sign-up", json=OTHER)
    assert client.get("/api/profile").json()["profile"]["country"] == ""


def test_google_accounts_confirm_deleting_with_their_email(client):
    accounts_ = app.state.accounts
    client.cookies.set("of_session", accounts_.start_session(accounts_.with_google("g1", "me@gmail.com", True)))
    client.get("/api/profile")
    assert delete(client, "").status_code == 400
    assert delete(client, "other@gmail.com").status_code == 400
    assert delete(client, " Me@Gmail.com ").status_code == 204
    assert me(client) is None


def test_guessing_the_password_to_delete_is_limited(client, monkeypatch):
    monkeypatch.setattr(accounts, "MAX_FAILURES", 2)
    client.post("/api/auth/sign-up", json=ME)
    assert [delete(client, "wrong").status_code for _ in range(3)] == [400, 400, 429]


def test_a_search_still_running_does_not_bring_the_account_back(client, monkeypatch):
    def fetch_all(due, skills, posts):
        assert delete(client, ME["password"]).status_code == 204
        return []

    client.post("/api/auth/sign-up", json=ME)
    client.get("/api/profile")
    monkeypatch.setattr(scraping, "fetch_all", fetch_all)
    assert client.post("/api/sources/check").status_code == 401
    assert not settings.db_path.exists()


def test_data_that_cannot_be_removed_keeps_the_account(client, monkeypatch):
    client.post("/api/auth/sign-up", json=ME)
    client.get("/api/profile")
    with monkeypatch.context() as m:
        m.setattr("pathlib.Path.unlink", lambda *a, **k: (_ for _ in ()).throw(PermissionError()))
        with pytest.raises(PermissionError):
            delete(client, ME["password"])
    assert me(client)
    assert delete(client, ME["password"]).status_code == 204
