"""Sign in with Google: OpenID Connect, authorization code flow with PKCE."""

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import NamedTuple
from urllib.parse import urlencode

import httpx

from .config import settings

AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")
CALLBACK = "/api/auth/google/callback"


class GoogleError(Exception):
    pass


class GoogleUser(NamedTuple):
    id: str
    email: str
    owns_email: bool


def enabled() -> bool:
    return bool(settings.google_client_id and settings.google_client_secret)


def _redirect_uri() -> str:
    return settings.public_url.rstrip("/") + CALLBACK


def start() -> tuple[str, str]:
    """The Google page to open, and secrets to keep in a cookie until the user is back."""
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    query = {
        "client_id": settings.google_client_id,
        "redirect_uri": _redirect_uri(),
        "response_type": "code",
        "scope": "openid email",
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    return f"{AUTHORIZE}?{urlencode(query)}", f"{state}.{nonce}.{verifier}"


def finish(code: str, state: str, kept: str) -> GoogleUser:
    expected, _, rest = kept.partition(".")
    nonce, _, verifier = rest.partition(".")
    if not verifier or not hmac.compare_digest(state.encode(), expected.encode()):
        raise GoogleError("This sign-in was not started in this browser.")
    form = {
        "code": code,
        "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret,
        "redirect_uri": _redirect_uri(),
        "grant_type": "authorization_code",
        "code_verifier": verifier,
    }
    try:
        response = httpx.post(TOKEN, data=form, timeout=15)
        response.raise_for_status()
        # It comes straight from Google over HTTPS, so its signature needs no separate check.
        payload = response.json()["id_token"].split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if (
            claims["iss"] not in ISSUERS
            or claims["aud"] != settings.google_client_id
            or claims["exp"] < time.time()
            or not hmac.compare_digest(claims["nonce"].encode(), nonce.encode())
        ):
            raise GoogleError("Google's answer was meant for someone else.")
        if claims.get("email_verified") is not True:
            raise GoogleError("Google hasn't confirmed this email.")
        email = claims["email"].lower()
        return GoogleUser(claims["sub"], email, email.endswith("@gmail.com") or "hd" in claims)
    except (httpx.HTTPError, ValueError, KeyError, IndexError, AttributeError, TypeError) as e:
        raise GoogleError("Google sign-in failed.") from e
