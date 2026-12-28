"""Accounts and sessions. Each account's listings and profile live in their own file (see main.py)."""

import hashlib
import hmac
import secrets
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from threading import BoundedSemaphore

from .config import settings
from .limits import Limiter, Rule, network

SESSION_SECONDS = 30 * 24 * 3600
WINDOW = 15 * 60
# Counting per network keeps strangers from locking someone else out of their own account.
MAX_FAILURES = 10  # for one email from one network
MAX_NETWORK_FAILURES = 50  # for all emails from one network
MAX_EMAIL_FAILURES = 100  # for one email from everywhere: guessing spread over many networks
MAX_SIGN_UPS = 10  # tries an hour from one network
_hashing = BoundedSemaphore(4)  # each one takes 32 MB

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL DEFAULT '',
    google_id TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id),
    expires REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_uses (
    day TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    uses INTEGER NOT NULL,
    PRIMARY KEY (day, user_id)
);
"""


class AccountError(Exception):
    """A problem worth showing to the user."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class Full(AccountError):
    def __init__(self):
        super().__init__("This site isn't taking new accounts right now.", 403)


def _scrypt(password: str, salt: bytes) -> bytes:
    with _hashing:
        return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=2**26)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}:{_scrypt(password, salt).hex()}"


def _matches(password: str, stored: str) -> bool:
    # Do the same work without a stored password, so timing doesn't reveal which emails exist.
    salt, _, digest = (stored or f"{'00' * 16}:").partition(":")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), digest)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Accounts:
    def __init__(self, path: Path):
        self.path = path
        self._tries = Limiter()
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript(SCHEMA)
            db.execute("DELETE FROM sessions WHERE expires < ?", (time.time(),))

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def empty(self) -> bool:
        with self._db() as db:
            return db.execute("SELECT 1 FROM users").fetchone() is None

    def _is_full(self, db: sqlite3.Connection) -> bool:
        return 0 < settings.max_accounts <= db.execute("SELECT count(*) FROM users").fetchone()[0]

    def full(self) -> bool:
        with self._db() as db:
            return self._is_full(db)

    def _find(self, column: str, value: str | int) -> sqlite3.Row | None:
        with self._db() as db:
            return db.execute(f"SELECT * FROM users WHERE {column} = ?", (value,)).fetchone()

    def _add(self, email: str, password: str = "", google_id: str | None = None) -> int:
        try:
            with self._db() as db:
                db.execute("BEGIN IMMEDIATE")  # nobody else can take the last place in between
                if self._is_full(db):
                    raise Full
                row = (email, password, google_id)
                return db.execute("INSERT INTO users (email, password, google_id) VALUES (?, ?, ?)", row).lastrowid
        except sqlite3.IntegrityError as e:
            raise AccountError("That email already has an account. Sign in instead.", 409) from e

    # Email and password

    def sign_up(self, email: str, password: str, address: str = "") -> int:
        if self.full():
            raise Full
        if not self._tries.take(Rule(("sign-up", network(address)), MAX_SIGN_UPS, 3600)):
            raise AccountError("Too many new accounts from your network. Try again in an hour.", 429)
        return self._add(email, hash_password(password))

    def check(self, email: str, password: str, address: str = "") -> int:
        here = network(address)
        pair = Rule(("sign-in", email, here), MAX_FAILURES, WINDOW)
        wider = Rule(("network", here), MAX_NETWORK_FAILURES, WINDOW), Rule(("email", email), MAX_EMAIL_FAILURES, WINDOW)
        # Counted before the slow check, so many tries at once can't slip past the limit.
        self._try(pair, *wider)
        user = self._find("email", email)
        if not _matches(password, user["password"] if user else "") or not user:
            raise AccountError("Wrong email or password.", 401)
        self._tries.forget(pair)
        self._tries.give_back(*wider)
        return user["id"]

    def _try(self, *rules: Rule) -> None:
        if not self._tries.take(*rules):
            raise AccountError("Too many tries. Wait 15 minutes, then try again.", 429)

    def change_password(self, user_id: int, current: str, new: str) -> None:
        user = self._find("id", user_id)
        if user["password"]:
            self._confirm(user, current, "Your current password is wrong.")
        self.set_password(user_id, new)

    def _confirm(self, user: sqlite3.Row, password: str, problem: str) -> None:
        # Only this person's own tries count: they are signed in already.
        own = Rule(("password", str(user["id"])), MAX_FAILURES, WINDOW)
        self._try(own)
        if not _matches(password, user["password"]):
            raise AccountError(problem)
        self._tries.forget(own)

    def set_password(self, user_id: int, new: str) -> None:
        """Also signs out everywhere, in case someone else knew the old one."""
        with self._db() as db:
            db.execute("UPDATE users SET password = ? WHERE id = ?", (hash_password(new) if new else "", user_id))
            db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    # Deleting an account

    def exists(self, user_id: int) -> bool:
        return self._find("id", user_id) is not None

    def confirm_delete(self, user_id: int, proof: str) -> None:
        """The proof is the password, or the email for people who only use Google."""
        user = self._find("id", user_id)
        if not user:
            return  # deleted in another tab a moment ago
        if user["password"]:
            self._confirm(user, proof, "That password is wrong.")
        elif proof.strip().lower() != user["email"]:
            raise AccountError("That isn't the email of this account.")

    def delete(self, user_id: int) -> None:
        """Today's AI count stays until tomorrow, so deleting an account can't reset the site's daily limit."""
        with self._db() as db:
            db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            db.execute("DELETE FROM users WHERE id = ?", (user_id,))

    # Google

    def with_google(self, google_id: str, email: str, owns_email: bool) -> int:
        """owns_email: Google itself runs this mailbox, so it knows who owns it today."""
        user = self._find("google_id", google_id)
        if user:
            return user["id"]
        user = self._find("email", email)
        if not user:
            return self._add(email, google_id=google_id)
        if user["google_id"] or not owns_email:
            raise AccountError("exists")
        # Emails aren't confirmed at sign-up, so whoever set this password may not own the address.
        self.set_password(user["id"], "")
        with self._db() as db:
            db.execute("UPDATE users SET google_id = ? WHERE id = ?", (google_id, user["id"]))
        return user["id"]

    # AI requests, which cost the person who runs the app money

    def use_ai(self, user_id: int) -> None:
        """Counts one request, or refuses it when today's are used up."""
        today = datetime.now(UTC).date().isoformat()
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")  # two requests at once can't both be the last one
            db.execute("DELETE FROM ai_uses WHERE day < ?", (today,))
            mine, everyone = db.execute(
                "SELECT coalesce(sum(uses) FILTER (WHERE user_id = ?), 0), coalesce(sum(uses), 0) FROM ai_uses", (user_id,)
            ).fetchone()
            if 0 < settings.ai_daily_per_person <= mine:
                raise AccountError(f"You've used all {mine} AI requests for today. Try again tomorrow.", 429)
            if 0 < settings.ai_daily_total <= everyone:
                raise AccountError("This site's AI requests for today are used up. Try again tomorrow.", 429)
            db.execute(
                "INSERT INTO ai_uses VALUES (?, ?, 1) ON CONFLICT (day, user_id) DO UPDATE SET uses = uses + 1", (today, user_id)
            )

    def return_ai(self, user_id: int) -> None:
        """For a request that Claude turned away, which costs nothing."""
        with self._db() as db:
            db.execute("UPDATE ai_uses SET uses = uses - 1 WHERE user_id = ? AND uses > 0", (user_id,))

    # Sessions. Only a hash is stored, so the file alone can't be used to sign in.

    def start_session(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        with self._db() as db:
            db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (_hash_token(token), user_id, time.time() + SESSION_SECONDS))
        return token

    def end_session(self, token: str) -> None:
        with self._db() as db:
            db.execute("DELETE FROM sessions WHERE token = ?", (_hash_token(token),))

    def user_for(self, token: str) -> sqlite3.Row | None:
        with self._db() as db:
            return db.execute(
                "SELECT users.* FROM sessions JOIN users ON users.id = user_id WHERE token = ? AND expires > ?",
                (_hash_token(token), time.time()),
            ).fetchone()
