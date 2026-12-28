from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import AfterValidator, BaseModel, Field

from . import google
from .accounts import SESSION_SECONDS, AccountError, Accounts, Full
from .config import settings

SESSION = "of_session"
PENDING = "of_google"  # held while the user is at Google

router = APIRouter(prefix="/api/auth")


def _email(value: str) -> str:
    value = value.strip().lower()
    name, _, domain = value.partition("@")
    if not name or "." not in domain.strip(".") or "@" in domain or any(c.isspace() for c in value):
        raise ValueError("not an email address")
    return value


Email = Annotated[str, Field(max_length=254), AfterValidator(_email)]
NewPassword = Annotated[str, Field(min_length=8, max_length=200)]


class SignUp(BaseModel):
    email: Email
    password: NewPassword


class SignIn(BaseModel):
    email: Email
    password: str = Field(max_length=200)


class PasswordChange(BaseModel):
    current: str = Field(default="", max_length=200)
    new: NewPassword


class User(BaseModel):
    id: int
    email: str
    has_password: bool
    has_google: bool


class Me(BaseModel):
    user: User | None
    google: bool  # set up on this server
    open: bool  # taking new accounts
    keeps_data: bool  # the first account takes over what was collected before accounts existed


def get_accounts(request: Request) -> Accounts:
    return request.app.state.accounts


AccountsDep = Annotated[Accounts, Depends(get_accounts)]


def optional_user(request: Request, accounts: AccountsDep) -> User | None:
    token = request.cookies.get(SESSION)
    row = accounts.user_for(token) if token else None
    if not row:
        return None
    return User(id=row["id"], email=row["email"], has_password=bool(row["password"]), has_google=bool(row["google_id"]))


def current_user(user: Annotated[User | None, Depends(optional_user)]) -> User:
    if not user:
        raise HTTPException(401, "Sign in to continue.")
    return user


UserDep = Annotated[User, Depends(current_user)]


def _set_cookie(response: Response, name: str, value: str, seconds: int) -> None:
    secure = settings.public_url.startswith("https://")
    response.set_cookie(name, value, max_age=seconds, path="/", httponly=True, samesite="lax", secure=secure)


def _sign_in(response: Response, accounts: Accounts, user_id: int) -> None:
    _set_cookie(response, SESSION, accounts.start_session(user_id), SESSION_SECONDS)


@router.get("/me")
def me(user: Annotated[User | None, Depends(optional_user)], accounts: AccountsDep) -> Me:
    return Me(
        user=user,
        google=google.enabled(),
        open=not accounts.full(),
        keeps_data=accounts.empty() and settings.db_path.exists(),
    )


def _address(request: Request) -> str:
    """The visitor's own address, also behind the web server in docker-compose.prod.yml."""
    return request.client.host if request.client else ""


@router.post("/sign-up", status_code=204)
def sign_up(body: SignUp, request: Request, response: Response, accounts: AccountsDep) -> None:
    _sign_in(response, accounts, accounts.sign_up(body.email, body.password, _address(request)))


@router.post("/sign-in", status_code=204)
def sign_in(body: SignIn, request: Request, response: Response, accounts: AccountsDep) -> None:
    try:
        user_id = accounts.check(body.email, body.password, _address(request))
    except AccountError as e:
        if e.status == 401 and google.enabled():
            raise AccountError(f"{e} If you joined with Google, use that button.", 401) from e
        raise
    _sign_in(response, accounts, user_id)


@router.post("/sign-out", status_code=204)
def sign_out(request: Request, response: Response, accounts: AccountsDep) -> None:
    accounts.end_session(request.cookies.get(SESSION, ""))
    response.delete_cookie(SESSION, path="/")


@router.post("/password", status_code=204)
def change_password(body: PasswordChange, user: UserDep, response: Response, accounts: AccountsDep) -> None:
    accounts.change_password(user.id, body.current, body.new)
    _sign_in(response, accounts, user.id)


@router.get("/google")
def google_start() -> RedirectResponse:
    if not google.enabled():
        return _back("unavailable")
    url, pending = google.start()
    response = RedirectResponse(url, 303)
    _set_cookie(response, PENDING, pending, 600)
    return response


@router.get("/google/callback")
def google_finish(
    request: Request, accounts: AccountsDep, code: str = "", state: str = "", error: str = ""
) -> RedirectResponse:
    if error or not code or not google.enabled():
        return _back("cancelled" if error == "access_denied" else "failed")
    try:
        found = google.finish(code, state, request.cookies.get(PENDING, ""))
        user_id = accounts.with_google(*found)
    except google.GoogleError:
        return _back("failed")
    except Full:
        return _back("full")
    except AccountError:
        return _back("exists")
    response = _back()
    _sign_in(response, accounts, user_id)
    return response


def _back(problem: Literal["", "cancelled", "failed", "exists", "full", "unavailable"] = "") -> RedirectResponse:
    query = f"?google={problem}" if problem else ""
    response = RedirectResponse(f"{settings.public_url.rstrip('/')}/{query}", 303)
    response.delete_cookie(PENDING, path="/")
    return response
