from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, HttpUrl

Kind = Literal["job", "internship", "grant", "scholarship", "other"]
Level = Literal["learning", "good", "expert"]
Degree = Literal["", "school", "diploma", "bachelor", "master", "phd"]
Workplace = Literal["remote", "hybrid", "onsite"]
Weight = Literal["low", "medium", "high"]
Stage = Literal["new", "saved", "applied", "interview", "closed", "dismissed"]
Fit = Literal["strong", "good", "weak"]
Term = Annotated[str, Field(min_length=1, max_length=80)]


class OpportunityIn(BaseModel):
    title: str
    organization: str = ""
    kind: Kind = "other"
    location: str = ""
    description: str = ""
    deadline: date | None = None
    eligibility: str = ""  # what the post says about who can apply
    pay: str = ""
    url: HttpUrl  # rejects javascript: and other non-web links
    source: str


class Opportunity(OpportunityIn):
    id: int
    stage: Stage = "new"
    notes: str = ""


class OpportunityUpdate(BaseModel):
    stage: Stage | None = None
    notes: str | None = Field(default=None, max_length=5000)


class Skill(BaseModel):
    name: Term
    level: Level = "good"


class AccountDeletion(BaseModel):
    proof: str = Field(max_length=254)  # the password, or the email without one


class Weights(BaseModel):
    skills: Weight = "high"
    interests: Weight = "medium"
    location: Weight = "low"


class Profile(BaseModel):
    kinds: list[Kind] = Field(default=[], max_length=10)
    degree: Degree = ""  # highest finished
    years: int | None = Field(default=None, ge=0, le=60)  # of work experience
    country: str = Field(default="", max_length=80)
    skills: list[Skill] = Field(default=[], max_length=60)
    interests: list[Term] = Field(default=[], max_length=40)
    workplaces: list[Workplace] = Field(default=[], max_length=3)
    cities: list[Term] = Field(default=[], max_length=20)
    weights: Weights = Weights()
    hidden: list[Term] = Field(default=[], max_length=50)
    note: str = Field(default="", max_length=5000)
    onboarded: bool = False


class Check(BaseModel):
    ok: bool
    text: str


class Need(BaseModel):
    """A degree or length of experience the listing asks for."""

    kind: Literal["degree", "years"]
    text: str
    ok: bool | None  # None until the profile says


class Match(BaseModel):
    opportunity: Opportunity
    fit: Fit | None  # None until the profile says something to compare with
    score: int
    why: str
    checks: list[Check]
    missing: list[str]
    access: Literal["yes", "no", "unknown"] | None = None  # can someone from their country apply
    needs: list[Need] = []
    where: Literal["remote", "home", "abroad", ""] = ""  # home is the country in the profile, empty if not stated
    years: int | None = None  # of experience it asks for
    excluded: bool  # wrong type, hidden word or past its deadline


class Showcased(BaseModel):
    """What signed-out visitors see of a listing. The rest needs an account."""

    id: int
    title: str
    kind: Kind
    source: str
    deadline: date | None
    access: Literal["yes", "no", "unknown"] | None


class Showcase(BaseModel):
    listings: list[Showcased]
    countries: list[str]


class Preview(BaseModel):
    strong: int
    good: int
    weak: int
    top: Match | None
    suggested_skills: list[str]


class ProfileState(BaseModel):
    profile: Profile
    preview: Preview


class Catalog(BaseModel):
    skills: list[str]
    interests: list[str]
    countries: list[str]


class SourceIn(BaseModel):
    url: HttpUrl


class Source(BaseModel):
    id: int
    name: str
    url: str
    method: Literal["feed", "page"]
    checked: str = ""  # when it was last read


class CheckResult(BaseModel):
    added: int
    errors: list[str] = []


class Analysis(BaseModel):
    """Shape Claude must return for one listing."""

    fit: Literal["strong", "possible", "weak"]
    summary: str
    strengths: list[str]
    gaps: list[str]
    next_step: str


class CvSuggestions(BaseModel):
    skills: list[Skill]
    interests: list[str]
    degree: Degree = Field(description="Highest finished degree, or empty if the CV doesn't say")
    years: int | None = Field(description="Whole years of work experience, or null if unclear")


class PageListing(BaseModel):
    title: str
    organization: str
    kind: Kind
    location: str
    description: str
    deadline: str = Field(description="YYYY-MM-DD, or empty if not stated")
    link: int = Field(description="Number of the [link] that opens this listing")


class PageListings(BaseModel):
    listings: list[PageListing]
