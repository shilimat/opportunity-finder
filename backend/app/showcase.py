"""Real listings for the landing page. They come from the built-in sites only, never from anyone's account."""

from datetime import UTC, datetime, timedelta
from itertools import zip_longest
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request

from . import matching, scraping
from .config import settings
from .countries import CODES
from .schemas import Kind, Match, Profile, Showcase, Showcased
from .store import Store

STALE_AFTER = timedelta(hours=6)
RETRY_AFTER = timedelta(minutes=10)  # when no site could be read
SHOWN = 3
router = APIRouter(prefix="/api")


class Listings:
    """One shared file next to the accounts, read again a few times a day."""

    def __init__(self):
        self.store = Store(settings.db_path.parent / "public.db")
        self.lock = Lock()
        self.tried = datetime.min.replace(tzinfo=UTC)

    def is_due(self) -> bool:
        now = datetime.now(UTC)
        cutoff = (now - STALE_AFTER).isoformat()
        return now - self.tried > RETRY_AFTER and any(s.checked < cutoff for s in self.store.sources())

    def refresh(self) -> None:
        with self.lock:  # visitors who arrive together share one reading
            if not self.is_due():
                return
            self.tried = datetime.now(UTC)
            sources = self.store.sources()
            for source, result in zip(sources, scraping.fetch_all(sources, [], self.store.read_posts())):
                if not isinstance(result, Exception):
                    self.store.add([i.model_copy(update={"source": source.name}) for i in result.items])
                    self.store.mark_checked(source.id)
            self.store.drop_old()


def pick(matches: list[Match], kinds: list[Kind]) -> list[Match]:
    """The newest of each kind in turn, ones that say they accept this country first."""
    usable = [m for m in matches if not m.excluded and m.access != "no"]
    usable.sort(key=lambda m: (m.access != "yes", -m.opportunity.id))
    by_kind = [[m for m in usable if m.opportunity.kind == kind] for kind in kinds]
    return [m for turn in zip_longest(*by_kind) for m in turn if m][:SHOWN]


@router.get("/showcase")
def showcase(
    request: Request,
    tasks: BackgroundTasks,
    country: str,
    kind: Annotated[list[Kind], Query(min_length=1, max_length=5)],
) -> Showcase:
    """A few current listings of these kinds that someone from this country can apply to."""
    if country not in CODES:
        raise HTTPException(400, "Unknown country.")
    listings: Listings = request.app.state.showcase
    everything = listings.store.all()
    if not everything:
        listings.refresh()
        everything = listings.store.all()
    elif listings.is_due():
        tasks.add_task(listings.refresh)  # nobody waits for this
    profile = Profile(country=country)
    found = pick([matching.score(o, profile) for o in everything if o.kind in kind], list(dict.fromkeys(kind)))
    shown = [Showcased(**m.opportunity.model_dump(include=set(Showcased.model_fields)), access=m.access) for m in found]
    return Showcase(listings=shown, countries=sorted(CODES))
