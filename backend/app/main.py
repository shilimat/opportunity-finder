from collections import defaultdict
from collections.abc import Callable
from contextlib import AbstractContextManager, asynccontextmanager
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from . import ai, auth, matching, scraping, showcase
from .accounts import AccountError, Accounts
from .auth import AccountsDep, UserDep, current_user
from .catalog import INTERESTS, LANGUAGES, SKILLS
from .config import settings
from .countries import CODES
from .schemas import (
    AccountDeletion,
    Analysis,
    Catalog,
    CheckResult,
    CvSuggestions,
    Match,
    Opportunity,
    OpportunityIn,
    OpportunityUpdate,
    Profile,
    ProfileState,
    Source,
    SourceIn,
)
from .store import Gone, Store, main_skills

MAX_CV_BYTES = 10_000_000
STALE_AFTER = timedelta(hours=6)
_checking: defaultdict[int, Lock] = defaultdict(Lock)  # one per account
_opening = Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.accounts = Accounts(settings.accounts_path)
    app.state.stores = {}
    app.state.showcase = showcase.Listings()
    yield


# The API docs are for development, not for visitors.
_no_docs = {"docs_url": None, "redoc_url": None, "openapi_url": None} if settings.online else {}
app = FastAPI(title="Opportunity Finder", lifespan=lifespan, **_no_docs)
# Everything here needs a signed-in user. Only health, auth.py and showcase.py are open.
api = APIRouter(prefix="/api", dependencies=[Depends(current_user)])


@app.middleware("http")
async def same_site_only(request: Request, call_next):
    """Other websites must not be able to act for a signed-in user. Browsers always send this header."""
    safe = request.method in ("GET", "HEAD", "OPTIONS")
    if not safe and request.headers.get("sec-fetch-site", "none") not in ("same-origin", "none"):
        return JSONResponse({"detail": "This request came from another site."}, status_code=403)
    return await call_next(request)


@app.exception_handler(AccountError)
def account_error(request: Request, error: AccountError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=error.status)


@app.exception_handler(ai.AIError)
@app.exception_handler(scraping.SourceError)
def readable_error(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=502)


@app.exception_handler(Gone)
def account_gone(request: Request, error: Gone) -> JSONResponse:
    return JSONResponse({"detail": "This account was deleted."}, status_code=401)


def get_store(request: Request, user: UserDep, accounts: AccountsDep) -> Store:
    """Each account has its own file, so nobody can reach another person's data."""
    stores = request.app.state.stores
    with _opening:
        if user.id not in stores:
            if not accounts.exists(user.id):  # deleted since this request signed in
                raise Gone
            # The first account takes over the file from before accounts existed.
            path = settings.db_path if user.id == 1 else settings.db_path.parent / "users" / f"{user.id}.db"
            stores[user.id] = Store(path)
        return stores[user.id]


StoreDep = Annotated[Store, Depends(get_store)]


def get_meter(user: UserDep, accounts: AccountsDep) -> Callable[[], AbstractContextManager]:
    """`with meter():` counts the AI requests made inside it towards this person's daily limit."""
    return lambda: ai.metered(lambda: accounts.use_ai(user.id), lambda: accounts.return_ai(user.id))


MeterDep = Annotated[Callable[[], AbstractContextManager], Depends(get_meter)]


@api.post("/account/delete", status_code=204)
def delete_account(
    body: AccountDeletion, request: Request, response: Response, store: StoreDep, user: UserDep, accounts: AccountsDep
) -> None:
    """Removes the account and everything in it, for good."""
    accounts.confirm_delete(user.id, body.proof)
    with _opening:
        # The data goes first: if that fails, the account is still there to try again.
        store.delete()
        accounts.delete(user.id)
        request.app.state.stores.pop(user.id, None)
    response.delete_cookie(auth.SESSION, path="/")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@api.get("/catalog")
def catalog() -> Catalog:
    return Catalog(skills=sorted([*SKILLS, *LANGUAGES], key=str.lower), interests=list(INTERESTS), countries=sorted(CODES))


@api.get("/profile")
def get_profile(store: StoreDep) -> ProfileState:
    profile = store.profile()
    return ProfileState(profile=profile, preview=matching.preview(store.all(), profile))


@api.put("/profile")
def put_profile(profile: Profile, store: StoreDep) -> ProfileState:
    store.save_profile(profile)
    return get_profile(store)


@api.post("/profile/from-cv")
async def profile_from_cv(request: Request, meter: MeterDep) -> CvSuggestions:
    """Takes the PDF as the raw request body. The file is not stored."""
    pdf = bytearray()
    async for chunk in request.stream():
        pdf += chunk
        if len(pdf) > MAX_CV_BYTES:
            raise HTTPException(413, "That PDF is over 10 MB.")
    if not pdf.startswith(b"%PDF-"):
        raise HTTPException(400, "That doesn't look like a PDF.")
    with meter():
        return await run_in_threadpool(ai.read_cv, bytes(pdf))


@api.get("/matches")
def matches(store: StoreDep) -> list[Match]:
    return matching.rank(store.all(), store.profile())


@api.post("/showcase/{id}")
def open_showcased(id: int, request: Request, store: StoreDep) -> Opportunity:
    """Puts a listing picked on the landing page into this account, so it can be opened."""
    listing = request.app.state.showcase.store.get(id)
    if listing is None:
        raise HTTPException(404, "That listing is no longer available.")
    return store.keep(OpportunityIn(**listing.model_dump(include=set(OpportunityIn.model_fields))))


def find(id: int, store: StoreDep) -> Opportunity:
    opportunity = store.get(id)
    if opportunity is None:
        raise HTTPException(404, "Opportunity not found")
    return opportunity


@api.patch("/opportunities/{id}", dependencies=[Depends(find)])
def update_opportunity(id: int, change: OpportunityUpdate, store: StoreDep) -> Opportunity:
    return store.update(id, change)


@api.post("/opportunities/{id}/analyze")
def analyze(opportunity: Annotated[Opportunity, Depends(find)], store: StoreDep, meter: MeterDep) -> Analysis:
    with meter():
        return ai.analyze(opportunity, store.profile())


@api.get("/sources")
def sources(store: StoreDep) -> list[Source]:
    return store.sources()


@api.post("/sources")
def add_source(source: SourceIn, store: StoreDep, meter: MeterDep) -> CheckResult:
    """Reads the link first, so only links that work are kept."""
    url = str(source.url)
    if any(s.url == url for s in store.sources()):
        raise HTTPException(409, "You've already added that link.")
    with meter():
        result = scraping.fetch(url)
    name = store.add_source(result.name, url, result.method)
    return CheckResult(added=store.add([i.model_copy(update={"source": name}) for i in result.items]))


@api.delete("/sources/{id}", status_code=204)
def delete_source(id: int, store: StoreDep) -> None:
    store.delete_source(id)


@api.post("/sources/check")
def check_sources(store: StoreDep, user: UserDep, meter: MeterDep, automatic: bool = False) -> CheckResult:
    """Looks for new listings. Automatic checks only read free sites, a few times a day."""
    with _checking[user.id]:  # two open tabs shouldn't read every site twice
        due = store.sources()
        if automatic:
            cutoff = (datetime.now(UTC) - STALE_AFTER).isoformat()
            due = [s for s in due if s.method == "feed" and s.checked < cutoff]
        total = CheckResult(added=0)
        skills = main_skills(store.profile())
        with meter():
            results = scraping.fetch_all(due, skills, store.read_posts())
        unreachable = [s.name for s, result in zip(due, results) if isinstance(result, scraping.Unreachable)]
        if len(unreachable) > 2:  # sites rarely fail together, so it's more likely the connection
            total.errors.append(
                f"Couldn't reach {len(unreachable)} of {len(due)} sites. "
                "There may be a problem with the internet connection, so try again in a few minutes."
            )
        elif unreachable:
            total.errors.append(f"Couldn't reach {' and '.join(unreachable)}. Try again later.")
        for source, result in zip(due, results):
            if isinstance(result, scraping.Unreachable):
                continue
            if isinstance(result, Exception):
                total.errors.append(f"{source.name}: {result}")
                continue
            items = [item.model_copy(update={"source": source.name}) for item in result.items]
            total.added += store.add(items)
            # New skills came in while this was reading, so it still has to be searched for them.
            outdated = source.url.startswith(scraping.HIMALAYAS_SEARCH) and main_skills(store.profile()) != skills
            if not outdated:
                store.mark_checked(source.id)
        store.drop_old()
    return total


app.include_router(auth.router)
app.include_router(showcase.router)
app.include_router(api)
