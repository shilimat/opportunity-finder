"""Accounts and sessions. Each account's listings and profile live in their own file (see main.py)."""

import hashlib
import hmac
import secrets
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SESSION_SECONDS = 30 * 24 * 3600
MAX_FAILURES = 10
FAILURE_WINDOW = 15 * 60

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
"""


class AccountError(Exception):
    """A problem worth showing to the user."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _scrypt(password: str, salt: bytes) -> bytes:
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
        self._failures: dict[str, list[float]] = {}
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

    def _find(self, column: str, value: str | int) -> sqlite3.Row | None:
        with self._db() as db:
            return db.execute(f"SELECT * FROM users WHERE {column} = ?", (value,)).fetchone()

    def _add(self, email: str, password: str = "", google_id: str | None = None) -> int:
        try:
            with self._db() as db:
                row = (email, password, google_id)
                return db.execute("INSERT INTO users (email, password, google_id) VALUES (?, ?, ?)", row).lastrowid
        except sqlite3.IntegrityError as e:
            raise AccountError("That email already has an account. Sign in instead.", 409) from e

    # Email and password

    def sign_up(self, email: str, password: str) -> int:
        return self._add(email, hash_password(password))

    def check(self, email: str, password: str) -> int:
        self._limit(email)
        user = self._find("email", email)
        if not _matches(password, user["password"] if user else "") or not user:
            self._failures.setdefault(email, []).append(time.time())
            raise AccountError("Wrong email or password. If you joined with Google, use that button.", 401)
        self._failures.pop(email, None)
        return user["id"]

    def _limit(self, email: str) -> None:
        since = time.time() - FAILURE_WINDOW
        recent = {e: [t for t in times if t > since] for e, times in self._failures.items()}
        self._failures = {e: times for e, times in recent.items() if times}
        if len(self._failures.get(email, [])) >= MAX_FAILURES:
            raise AccountError("Too many tries. Wait 15 minutes, then try again.", 429)

    def change_password(self, user_id: int, current: str, new: str) -> None:
        user = self._find("id", user_id)
        if user["password"]:
            self.check(user["email"], current)
        self.set_password(user_id, new)

    def set_password(self, user_id: int, new: str) -> None:
        """Also signs out everywhere, in case someone else knew the old one."""
        with self._db() as db:
            db.execute("UPDATE users SET password = ? WHERE id = ?", (hash_password(new) if new else "", user_id))
            db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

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
