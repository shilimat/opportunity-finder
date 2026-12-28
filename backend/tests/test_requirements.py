import pytest

from app.matching import score
from app.requirements import degree_for, years_for
from app.schemas import Opportunity, Profile


def job(description="", **kw):
    base = dict(id=1, title="Python developer", kind="job", url="https://example.com/1", source="t")
    return Opportunity(**base | {"description": description} | kw)


@pytest.mark.parametrize(("text", "level", "flexible"), [
    ("Master's degree in public health or related field", "master", False),
    ("Master’s degree required; PhD strongly preferred in Mathematics", "master", False),
    ("Bachelor's or Master's degree in Engineering", "bachelor", False),
    ("Bachelor’s degree in a technical field, Master’s degree preferred", "bachelor", False),
    ("BS degree in Computer Science, or equivalent experience", "bachelor", True),
    ("Ph.D. in Physics required", "phd", False),
    ("An advanced university degree in economics", "master", False),
    ("Abgeschlossenes Studium der Informatik oder vergleichbare Ausbildung", "bachelor", True),
    ("High school diploma required", "school", False),
])
def test_degree(text, level, flexible):
    assert degree_for(job(text))[:2] == (level, flexible)


@pytest.mark.parametrize("text", [
    "Bachelor's degree in business, sales, or a related field preferred",
    "A PhD is a plus",
    "You don’t need a technical degree or marketing background",
    "Certified Scrum Master in an agile team",
    "Work with a high degree of autonomy",
    "Experience with MS Office and master data",
    "Currently enrolled in a Master’s degree programme",
    "Practical experience counts, with or without a degree\nA master's or PhD, or published work",
])
def test_no_firm_degree(text):
    assert degree_for(job(text)) is None


@pytest.mark.parametrize(("text", "years"), [
    ("5+ years of experience with React", 5),
    ("3-5 years in sales", 3),
    ("At least six (6) years of relevant experience", 6),
    ("Mindestens 5 Jahre Erfahrung mit Kubernetes", 5),
    ("We are looking for a Data Scientist with 2 to 5 years of experience", 2),
    ("2+ years with Next.js\n7+ years of software engineering", 7),
    ("3+ years of Python experience preferred", None),
    ("Great Place to Work 10 years in a row, with experience in AI", None),
    ("Over the past 5 years, we have gained experience with drugs", None),
    ("Experience in client onboarding within the last three years", None),
    ("7 years in data roles, including at least 3 years as a lead, with experience in SQL", 7),
    ("6 years of experience with a master's, or 8 years with a bachelor's", 6),
    ("Your data may be retained for 2 years", None),
    ("You must be at least 18 years old", None),
    ("A 13 year vintage SaaS on the back of great service experience", None),
])
def test_years(text, years):
    assert years_for(job(text)) == years


def match(o, **profile):
    return score(o, Profile(skills=[{"name": "Python"}], **profile))


def test_degree_you_lack_makes_a_weak_match():
    o = job("Master's degree in statistics required")
    assert match(o, degree="bachelor").fit == "weak"
    assert match(o, degree="bachelor").needs[0].ok is False
    assert match(o, degree="master").fit == "good"
    unset = match(o)
    assert unset.fit == "good" and unset.needs[0].ok is None


def test_equivalent_experience_keeps_the_match():
    found = match(job("Bachelor's degree or equivalent experience"), degree="school")
    assert found.fit != "weak" and found.needs[0].text == "Bachelor's degree or experience"


def test_years_you_lack():
    o = job("5+ years of experience")
    points = [match(o, years=y).score for y in (5, 4, 3, 1)]
    assert points == sorted(points, reverse=True) and len(set(points)) == 4
    assert match(o, years=1).fit == "weak" and match(o, years=4).fit != "weak"


def test_scholarship_levels():
    msc = job(title="Masters scholarships in Japan", kind="scholarship")
    both = job(title="MSc and PhD scholarships", kind="scholarship")
    first = job(title="Undergraduate scholarships", kind="scholarship")
    assert degree_for(msc).level == "bachelor" and degree_for(first).level == "school"
    ok = {name: [n.ok for n in match(o, degree="bachelor").needs] for name, o in
          (("msc", msc), ("first", first), ("both", both))}
    assert ok == {"msc": [True], "first": [False], "both": [True]}
    assert match(both, degree="master").needs[0].ok is True


def test_old_profiles_still_load():
    assert Profile.model_validate({"experience": "mid", "country": "Ethiopia"}).years is None
