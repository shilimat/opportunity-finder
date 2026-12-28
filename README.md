# Opportunity Finder

- `frontend/`: Vite + React app
- `backend/`: FastAPI, with matching, site reading and AI features

## Run with Docker

```
docker compose up --build
```

Open http://localhost:5173. API docs are at http://localhost:8000/docs.

## Run without Docker

Backend (Windows; elsewhere use `.venv/bin/python`):

```
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Frontend, in a second terminal:

```
cd frontend
npm install
npm run dev
```

Tests: `.venv\Scripts\python -m pytest` in `backend/`.

## How it works

1. **Setup** asks what you want, what you know, and which sites to read.
2. **For you** ranks listings with keyword matching (`backend/app/matching.py`), which is free.
3. **My applications** follows what you save, from Saved to Closed.
4. **Settings** changes your profile and sites. Changes save automatically.

Everything is stored in `backend/data/`. To start over, stop the backend and delete that
folder, or run `docker compose down -v` with Docker.

The skills and topics it recognises are in `backend/app/catalog.py`.

## Accounts

Visitors who aren't signed in see a landing page (`frontend/src/Landing.jsx`). It shows a few current
listings from the built-in sites, kept in `backend/data/public.db`, apart from every account. People sign in with
an email and password or with Google. Each account has its own file, so
profiles, sites and applications stay separate. The first account created takes over
`finder.db`, the data from before accounts existed. Sessions last 30 days.

Forgot a password? No email is sent. On the computer that runs the app, in `backend/`:

```
.venv\Scripts\python -m app.reset_password you@example.com
```

### Turn on "Continue with Google"

1. Open https://console.cloud.google.com/auth/overview, create a project and fill in the app name
   and your email. Choose **External** as the audience.
2. Under **Clients**, create an OAuth client of type **Web application**. Add this exact
   authorized redirect URI: `http://localhost:5173/api/auth/google/callback`
3. Copy `.env.example` to `.env` and set `OF_GOOGLE_CLIENT_ID` and `OF_GOOGLE_CLIENT_SECRET`.
   Keep the secret out of chats and Git (`.env` is ignored).
4. Restart the backend and open http://localhost:5173 (not 127.0.0.1).

While the Google app is in testing mode, only the test users you list under **Audience** can sign in.
If someone signed up with a Gmail address and a password and later uses Google, Google takes over:
the old password stops working, because sign-up doesn't check who owns an address.

### Before putting it online

This is still a development setup. You need HTTPS, `OF_PUBLIC_URL` set to the real address (and its
callback added at Google), and a decision on who may sign up: every account's AI features and
page reading are billed to your Claude credentials.

## Claude features

These need credentials and send data to Claude: AI analysis (your profile and the
listing), CV import (the PDF), and reading listings from web pages (the page text).
Everything else, including RSS and Atom feeds, works without. Without Docker:

```
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

With Docker, copy `.env.example` to `.env` and set `ANTHROPIC_API_KEY`.
Set `OF_AI_MODEL` to use a different Claude model.

## Adding sites

Paste a link under Settings, Sites. Feeds are read directly. On other pages Claude finds
the listings, which is billed on every check. Pages that need a login, block automated
reading (`robots.txt` is respected) or only load in a browser won't work.
Check that a site's terms allow this before you add it.

## Where listings come from

Nine free sites are connected from the start (`DEFAULT_SITES` in `backend/app/scraping.py`):
Himalayas, We Work Remotely, Remotive and Arbeitnow for jobs, and Opportunity Desk,
Opportunities Circle, Opportunities For Africans, Opportunities for Youth and Scholars4Dev for scholarships,
fellowships, internships and grants. They are read when you open the app, at most every
6 hours. Listings you haven't touched are dropped after 45 days. Their `robots.txt` files allow this,
but read their terms before you publish or sell anything built on them.

Choosing your country in the profile adds sites for it (`COUNTRY_SITES`): a Himalayas search for
jobs open to that country, and for Ethiopia also ReliefWeb and NGO Jobs in Ethiopia. The Himalayas
search sends your country and the names of up to six of your skills, nothing else.

## Who can apply

`backend/app/eligibility.py` compares each listing with your country, using the countries a remote
job allows, visa support for on-site jobs, and what a post says about nationality or residence.
"Not open" listings move to the weak matches. When a listing doesn't say, the app says so. It reads
wording, not intent, so check the official rules before you apply. A short
list there (`CLOSED`) names companies that say they don't accept a country even when their ads say "worldwide".

## Degree and experience

`backend/app/requirements.py` reads which degree and how many years a listing firmly asks for, and
compares them with your profile. "Preferred" and "a plus" are ignored. A listing that needs a higher
degree, or three or more years beyond yours, moves to the weak matches. "Or equivalent experience"
only lowers the score a little. For scholarships it uses the level of study named in the title.
