"""Wording taken from real listings."""

import pytest
from fastapi.testclient import TestClient

from app import scraping, store
from app.config import settings
from app.countries import CODES, covers, people_in, places_in
from app.eligibility import check, extract
from app.main import app
from app.matching import score
from app.schemas import Opportunity, Profile


def access(country="Ethiopia", cities=(), **kw):
    base = dict(id=1, title="Something", kind="job", url="https://example.com/1", source="t")
    return check(Opportunity(**base | kw), country, list(cities)).status


@pytest.mark.parametrize("location, text, expected", [
    ("Remote (Worldwide)", "", "yes"),
    ("Remote (Anywhere in the World)", "", "yes"),
    ("Remote (Albania, Ethiopia, Kenya)", "", "yes"),
    ("Remote (EMEA Only)", "", "yes"),
    ("Remote (USA Only)", "", "no"),
    ("Remote (Asia Only)", "", "no"),
    ("Remote (Worldwide)", "You must be authorized to work in the United States.", "no"),
    ("Remote (Worldwide)", "We are based in the UK and work with teams in Germany.", "yes"),
    ("Remote (Worldwide)", "We need native British English speakers currently residing in the UK for a project.", "no"),
    ("Remote (Worldwide)", "\u2022 Currently residing in Budapest, Hungary", "no"),
    ("Remote (Worldwide)", "\u2022 Based in Latin America or Eastern Europe and able to work remotely", "no"),
    ("Remote (Worldwide)", "We are hiring a remote lead for candidates based in Latin America or the Philippines.", "no"),
    ("Remote (Worldwide)", "\u2022 Based in Kenya or Ethiopia", "yes"),
    ("Remote (Worldwide)", "Below is the annual salary range for candidates located in Canada.", "yes"),
    ("Remote (Worldwide)", "Fully remote, with candidates based in Latin America preferred.", "yes"),
    ("Remote (Worldwide)", "We are unable to consider candidates based in France or Italy.", "yes"),
    ("Remote (Worldwide)", "Based in Portugal, Wire is your IT partner with 18 years of experience.", "yes"),
    ("Remote", "", "unknown"),
    ("Addis Ababa, Ethiopia", "", "yes"),
    ("London", "", "no"),
    ("London", "We offer visa sponsorship and relocation support.", "yes"),
    ("London", "We can't sponsor visas for this role.", "no"),
    ("London", "This role does not support visa sponsorship.", "no"),
])
def test_jobs(location, text, expected):
    assert access(location=location, description=text) == expected


@pytest.mark.parametrize("title, text, expected", [
    ("Trainee Program for young Nigerian Graduates", "", "no"),
    ("Fellowship 2027 for African Professionals", "", "yes"),
    ("Essay Competition for young Africans", "", "yes"),
    ("Fellowship", "Be citizens of any West African country.", "no"),
    ("Fellowship", "\u2022 be a citizen of an African country;", "yes"),
    ("Internship", "Only South African citizens are eligible.", "no"),
    ("Fellowship", "Young people under 35 from a Commonwealth member state", "no"),
    ("Scholarship", "Open to international students from all over the world (outside Europe).", "yes"),
    ("Scholarship", "International students (who are not US citizens or permanent residents)", "yes"),
    ("Internship in Taiwan", "Open to international students. Researchers from abroad work in Taiwan.", "yes"),
    ("Programme", "They send assistants to teach English in 9 destinations around the world.", "unknown"),
    ("Scholarship", "The university is an institute based in Tokyo, Japan.", "unknown"),
    ("Scholarship", "For international students from select countries\nEligible countries: Egypt\nEligible countries: Ghana\nEligible countries: India", "no"),
    ("Internship", "Attracts students from all over the world who want to work in Taiwan.", "yes"),
    ("Prize", "Listed for: Africa, Asia", "yes"),
    ("Prize", "Listed for: Europe", "no"),
    ("Prize", "Listed for: Africa, America, Asia, Europe", "unknown"),
    ("Prize", "", "unknown"),
])
def test_posts(title, text, expected):
    assert access(title=title, kind="scholarship", eligibility=text) == expected


@pytest.mark.parametrize("country, location, expected", [
    ("Peru", "Limassol, Cyprus", "no"),
    ("Peru", "Lima", "yes"),
    ("United Kingdom", "London, Ontario, Canada", "no"),
    ("United Kingdom", "London, ON", "no"),
    ("United Kingdom", "London, UK", "yes"),
    ("United Kingdom", "London, Berlin, Germany", "yes"),
    ("France", "Paris, Texas", "no"),
    ("France", "Paris (hybrid)", "yes"),
    ("United States", "Washington, DC", "yes"),
    ("Ethiopia", "Addis Ababa / Nairobi, Kenya", "yes"),
    ("Georgia", "Atlanta, Georgia", "no"),
    ("Georgia", "Tbilisi, Georgia", "yes"),
    ("Mexico", "Santa Fe, New Mexico", "no"),
])
def test_places_that_share_a_name(country, location, expected):
    assert access(country, location=location) == expected


@pytest.mark.parametrize("text, country, expected", [
    ("Applicants must reside in New Mexico.", "Mexico", "no"),
    ("Applicants must reside in New Mexico.", "United States", "yes"),
    ("Applicants must live in Georgia, USA.", "Georgia", "no"),
    ("Applicants must live in Florida or Georgia.", "Georgia", "no"),
    ("Applicants must live in Georgia or Armenia.", "Georgia", "yes"),
    ("Applicants must live in Northern Ireland.", "Ireland", "no"),
])
def test_rules_with_shared_names(text, country, expected):
    assert access(country, location="Remote (Worldwide)", description=text) == expected


def test_own_cities_are_whole_names():
    assert access("Kenya", cities=["Bern"], location="Bernau, Germany") == "no"
    assert access("Kenya", cities=["bern"], location="Bern, Switzerland") == "yes"


def test_country_lists_are_picked_up():
    text = "Available to students from the following countries:\nEgypt\nGhana\nKenya\nHow to apply\nSend a CV."
    found = extract(text)
    assert access(kind="scholarship", eligibility=found) == "no"
    assert access(kind="scholarship", eligibility=found, country="Ghana") == "yes"


def test_places():
    assert places_in("Join us in South Sudan or Niger") == ("South Sudan", "Niger")
    assert people_in("Fluent French skills") == ()
    assert covers(("East Africa",), "Ethiopia") and not covers(("Commonwealth",), "Ethiopia")
    assert len(set(CODES.values())) == len(CODES)


def test_not_open_is_weak_and_no_country_changes_nothing():
    o = Opportunity(id=1, title="Python Developer", kind="job", url="https://e.com/1", source="t", location="Remote (USA Only)")
    skills = [{"name": "Python", "level": "expert"}]
    assert score(o, Profile(skills=skills, country="Ethiopia")).fit == "weak"
    m = score(o, Profile(skills=skills))
    assert (m.fit, m.access) == ("strong", None)


def test_country_connects_its_sites(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", tmp_path / "c.db")
    monkeypatch.setattr(store, "DEFAULT_SITES", [])
    with TestClient(app) as client:
        client.post("/api/auth/sign-up", json={"email": "me@example.com", "password": "correct horse"})
        assert "Ethiopia" in client.get("/api/catalog").json()["countries"]
        names = lambda: [s["name"] for s in client.get("/api/sources").json()]
        client.put("/api/profile", json={"country": "Ethiopia"})
        assert names() == ["Himalayas for Ethiopia", "NGO Jobs in Ethiopia", "ReliefWeb Ethiopia"]
        client.put("/api/profile", json={"country": "Kenya"})
        assert names() == ["Himalayas for Kenya"]


def test_labelled_feed():
    feed = b"""<rss><channel><title>x</title><item><title>Officer</title><link>https://n.test/1</link>
    <description>&lt;p&gt;Location: Bahir Dar, Ethiopia&lt;/p&gt;&lt;p&gt;Organization: SNV&lt;/p&gt;
    &lt;p&gt;Deadline: 4 January 2027&lt;/p&gt;</description></item></channel></rss>"""
    [job] = scraping.parse_feed(feed, "https://www.ethiongojobs.com/feed/").items
    assert (job.organization, job.location, str(job.deadline)) == ("SNV", "Bahir Dar, Ethiopia", "2027-01-04")
