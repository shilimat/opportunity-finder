import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from itertools import count
from pathlib import Path
from threading import RLock

from .schemas import Opportunity, OpportunityIn, OpportunityUpdate, Profile, Source
from .scraping import DEFAULT_SITES, HIMALAYAS_SEARCH, MAIN_SKILLS, Site, sites_for

KEEP_DAYS = 45  # untouched listings older than this are probably filled
COLUMNS = ("title", "organization", "kind", "location", "description", "deadline", "eligibility", "pay", "url", "source")

SCHEMA = """
CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    organization TEXT NOT NULL,
    kind TEXT NOT NULL,
    location TEXT NOT NULL,
    description TEXT NOT NULL,
    deadline TEXT,
    url TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL,
    stage TEXT NOT NULL DEFAULT 'new',
    notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    method TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    data TEXT NOT NULL
);
"""


def main_skills(profile: Profile) -> list[str]:
    return [s.name for s in profile.skills[:MAIN_SKILLS]]


class Gone(Exception):
    """The account was deleted while a request for it was still running."""


class Store:
    def __init__(self, path: Path):
        self.path = path
        self._gone = False
        self._lock = RLock()  # so the file is never deleted, or made again, while something uses it
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript(SCHEMA)
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version < 1:
                db.execute("ALTER TABLE opportunities ADD COLUMN added TEXT NOT NULL DEFAULT ''")
                db.execute("ALTER TABLE sources ADD COLUMN checked TEXT NOT NULL DEFAULT ''")
                db.execute("DELETE FROM opportunities WHERE source = 'sample'")  # from older versions
            if version < 2:
                db.execute("ALTER TABLE opportunities ADD COLUMN eligibility TEXT NOT NULL DEFAULT ''")
                db.execute("UPDATE sources SET checked = ''")  # read again to learn who can apply
            if version < 3:
                db.execute("ALTER TABLE opportunities ADD COLUMN pay TEXT NOT NULL DEFAULT ''")
            if 3 <= version < 5:  # these versions also collected AI training jobs
                for name in ("Invisible AI training", "G2i"):
                    self._disconnect(db, name)
                extra = "SELECT name FROM sources WHERE url LIKE 'https://himalayas.app/jobs/api/search%'"
                db.execute(f"DELETE FROM opportunities WHERE stage = 'new' AND source IN ({extra})")
                db.execute(f"UPDATE sources SET checked = '' WHERE name IN ({extra})")  # read again without them
            # Once per database, so sites the user removes stay removed.
            self._connect(db, [s for s in DEFAULT_SITES if s.since > version])
            db.execute("PRAGMA user_version = 6")

    def _connect(self, db: sqlite3.Connection, sites: list[Site]) -> None:
        db.executemany(
            "INSERT OR IGNORE INTO sources (name, url, method) VALUES (?, ?, 'feed')",
            [(site.name, site.url) for site in sites],
        )

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            if self._gone:
                raise Gone
            db = sqlite3.connect(self.path)
            db.row_factory = sqlite3.Row
            try:
                with db:
                    yield db
            finally:
                db.close()

    def delete(self) -> None:
        with self._lock:
            self.path.unlink(missing_ok=True)
            self._gone = True

    # Opportunities

    def add(self, items: list[OpportunityIn]) -> int:
        """Insert new items and returns how many. Known ones get what was learned since."""
        rows = [item.model_dump(mode="json") for item in items]
        values = ", ".join(f":{c}" for c in COLUMNS)
        now = datetime.now(UTC)
        with self._db() as db:
            size = "SELECT count(*) FROM opportunities"
            before = db.execute(size).fetchone()[0]
            db.executemany(
                f"INSERT INTO opportunities ({', '.join(COLUMNS)}, added)"
                f" VALUES ({values}, '{now.isoformat()}')"
                " ON CONFLICT (url) DO UPDATE SET deadline = coalesce(excluded.deadline, deadline),"
                " location = excluded.location, eligibility = CASE excluded.eligibility"
                " WHEN '' THEN eligibility ELSE excluded.eligibility END,"
                " pay = CASE excluded.pay WHEN '' THEN pay ELSE excluded.pay END",
                rows,
            )
            return db.execute(size).fetchone()[0] - before

    def drop_old(self) -> None:
        cutoff = (datetime.now(UTC) - timedelta(days=KEEP_DAYS)).isoformat()
        with self._db() as db:
            db.execute("DELETE FROM opportunities WHERE stage = 'new' AND added < ?", (cutoff,))

    def all(self) -> list[Opportunity]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM opportunities ORDER BY id DESC").fetchall()
        return [Opportunity(**dict(r)) for r in rows]

    def read_posts(self) -> set[str]:
        """Posts whose rules are known already, so their pages needn't be read again."""
        with self._db() as db:
            rows = db.execute("SELECT url FROM opportunities WHERE eligibility != ''").fetchall()
        return {r["url"] for r in rows}

    def get(self, id: int) -> Opportunity | None:
        with self._db() as db:
            row = db.execute("SELECT * FROM opportunities WHERE id = ?", (id,)).fetchone()
        return Opportunity(**dict(row)) if row else None

    def keep(self, item: OpportunityIn) -> Opportunity:
        """Adds one listing, or finds it if it is here already."""
        self.add([item])
        with self._db() as db:
            row = db.execute("SELECT * FROM opportunities WHERE url = ?", (str(item.url),)).fetchone()
        return Opportunity(**dict(row))

    def update(self, id: int, change: OpportunityUpdate) -> Opportunity | None:
        with self._db() as db:
            db.execute(
                "UPDATE opportunities SET stage = coalesce(?, stage), notes = coalesce(?, notes)"
                " WHERE id = ?",
                (change.stage, change.notes, id),
            )
        return self.get(id)

    # Profile

    def profile(self) -> Profile:
        with self._db() as db:
            row = db.execute("SELECT data FROM profile").fetchone()
        return Profile.model_validate_json(row["data"]) if row else Profile()

    def save_profile(self, profile: Profile) -> None:
        before = self.profile()
        with self._db() as db:
            if profile.country != before.country:
                for site in sites_for(before.country):
                    self._disconnect(db, site.name)
                self._connect(db, sites_for(profile.country))
            if main_skills(profile) != main_skills(before):  # this site is searched for them, so it's due again
                db.execute("UPDATE sources SET checked = '' WHERE url LIKE ?", (f"{HIMALAYAS_SEARCH}%",))
            db.execute(
                "INSERT INTO profile (id, data) VALUES (1, ?)"
                " ON CONFLICT (id) DO UPDATE SET data = excluded.data",
                (profile.model_dump_json(),),
            )

    # Sources

    def sources(self) -> list[Source]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM sources ORDER BY name").fetchall()
        return [Source(**dict(r)) for r in rows]

    def add_source(self, name: str, url: str, method: str) -> str:
        """Returns the name it got. Listings point to their site by name, so no two may share one."""
        with self._db() as db:
            taken = {r["name"] for r in db.execute("SELECT name FROM sources")}
            unique = name
            for i in count(2):
                if unique not in taken:
                    break
                unique = f"{name} ({i})"
            db.execute("INSERT INTO sources (name, url, method) VALUES (?, ?, ?)", (unique, url, method))
        return unique

    def mark_checked(self, id: int) -> None:
        with self._db() as db:
            db.execute("UPDATE sources SET checked = ? WHERE id = ?", (datetime.now(UTC).isoformat(), id))

    def delete_source(self, id: int) -> None:
        """Also removes its listings, except ones the user has acted on."""
        with self._db() as db:
            row = db.execute("SELECT name FROM sources WHERE id = ?", (id,)).fetchone()
            if not row:
                return
            db.execute("DELETE FROM sources WHERE id = ?", (id,))
            # Older versions let two sites share a name. Then the listings stay until both are gone.
            if not db.execute("SELECT 1 FROM sources WHERE name = ?", (row["name"],)).fetchone():
                self._disconnect(db, row["name"])

    def _disconnect(self, db: sqlite3.Connection, name: str) -> None:
        db.execute("DELETE FROM opportunities WHERE stage = 'new' AND source = ?", (name,))
        db.execute("DELETE FROM sources WHERE name = ?", (name,))
