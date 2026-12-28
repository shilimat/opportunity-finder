# Opportunity Finder

[![CI](https://github.com/shilimat/opportunity-finder/actions/workflows/ci.yml/badge.svg)](https://github.com/shilimat/opportunity-finder/actions/workflows/ci.yml)

**Finds jobs, scholarships and grants that are open to your country, and ranks them by how well they fit you.**

Plenty of "worldwide" listings turn out not to be. Opportunity Finder reads eleven free sites for you, checks who
each listing accepts, compares it with your skills, degree and experience, and helps you follow what you apply to.
It runs on your own computer, and the matching is free: no API key needed.

![Landing page with current listings that are open to the chosen country](docs/screenshots/landing.png)

## What it does

### Ranks listings for you

Each card says why it fits, what you're missing, what it pays and whether your country is accepted.

![The For you page, with matches ranked by fit](docs/screenshots/for-you.png)

### Explains every match

Open a listing to see how it compares with your profile, including the degree and years of experience it asks for.

![One opportunity, with a list of what fits and what doesn't](docs/screenshots/opportunity.png)

### Follows your applications

Save what you like and move it from Saved to Applied to Interview, with your notes and the days left.

![The My applications page, with a stage for each listing](docs/screenshots/applications.png)

<details>
<summary>More screenshots: sign-up, setup and dark mode</summary>

![The sign-up page, asking for an email and a password](docs/screenshots/sign-up.png)

![The first setup step, asking what you are looking for](docs/screenshots/setup.png)

![The For you page in dark mode](docs/screenshots/dark.png)

</details>

With a Claude API key it can also analyze a listing in depth, fill in your profile from a CV, and read listings
from ordinary web pages. See [Claude features](#claude-features).

## Get started

You need [Python 3.11+](https://www.python.org/downloads/) and [Node.js 22+](https://nodejs.org/).

```
git clone https://github.com/shilimat/opportunity-finder.git
cd opportunity-finder
python start.py
```

Use `python3` on macOS and Linux. The first run installs everything into the project folder, which takes a few
minutes. Then open http://localhost:5173 and create an account, which stays on your computer.

### Or with Docker

```
docker compose up --build
```

Open http://localhost:5173. API docs are at http://localhost:8000/docs.

## How it's built

| Part | Built with | What it does |
| --- | --- | --- |
| [`frontend/`](frontend) | React, Vite, Tailwind CSS | The app you see |
| [`backend/`](backend) | FastAPI, SQLite | Reads sites, matches listings, keeps accounts |

Good places to start reading:

- [`matching.py`](backend/app/matching.py) scores each listing against a profile
- [`eligibility.py`](backend/app/eligibility.py) works out which countries a listing accepts
- [`requirements.py`](backend/app/requirements.py) reads the degree and experience it asks for
- [`scraping.py`](backend/app/scraping.py) reads feeds and web pages
- [`catalog.py`](backend/app/catalog.py) lists the skills and topics it recognises

## Development

These reload when you edit the code. Backend (Windows; elsewhere use `.venv/bin/python`):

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

Tests: `.venv\Scripts\python -m pytest` in `backend/`. Lint: `npm run lint` in `frontend/`.

## Your data

Everything is stored in `backend/data/`. To start over, stop the backend and delete that
folder, or run `docker compose down -v` with Docker.

## Accounts

Visitors who aren't signed in see a landing page (`frontend/src/Landing.jsx`). It shows a few current
listings from the built-in sites, kept in `backend/data/public.db`, apart from every account. People sign in with
an email and password or with Google. Each account has its own file, so
profiles, sites and applications stay separate. The first account created takes over
`finder.db`, the data from before accounts existed. Sessions last 30 days.

Forgot a password? No email is sent. (Online, see [Putting it online](#putting-it-online).) On the computer that runs the app, in `backend/`:

```
.venv\Scripts\python -m app.reset_password you@example.com
```

People can delete their account under Settings, Account. That removes their file and their sign-in for good.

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

## Putting it online

You need a server with [Docker](https://docs.docker.com/engine/install/), and a domain name that points to it.
Ports 80 and 443 must be open. On the server:

1. Clone this repository, copy `.env.example` to `.env`, and set `OF_PUBLIC_URL` to your address, such as
   `https://jobs.example.com`, with nothing after it. Add `ANTHROPIC_API_KEY` if you want the Claude features.
2. Start it:

   ```
   docker compose -f docker-compose.prod.yml up -d --build
   ```

3. Open your address and create your own account. The HTTPS certificate is fetched and renewed by itself.

For Google sign-in, also add `https://jobs.example.com/api/auth/google/callback` to the OAuth client.

These limits apply unless you change them in `.env` and run the command from step 2 again:

| Setting | Limit | Unless set |
| --- | --- | --- |
| `OF_MAX_ACCOUNTS` | Accounts in total. Set it to the number you have now to stop new ones | 100 |
| `OF_AI_DAILY_PER_PERSON` | Claude requests a day for one person | 20 |
| `OF_AI_DAILY_TOTAL` | Claude requests a day for everyone together. You pay for these | 100 |

Days are counted in UTC. Set a spending limit in the [Claude Console](https://platform.claude.com/) too.
After 10 wrong passwords for an account, the network they came from has to wait 15 minutes. Other networks don't,
so a stranger can't lock someone out, unless about 100 wrong tries arrive from many networks at once.

- **Update:** `git pull`, then the command from step 2.
- **Forgotten password:** `docker compose -f docker-compose.prod.yml exec backend python -m app.reset_password you@example.com`
- **Back up:** stop the app with `docker compose -f docker-compose.prod.yml stop`, copy the data with
  `docker compose -f docker-compose.prod.yml cp backend:/app/data ./backup`, then start it again as in step 2.

Good to know:

- Run one copy only. The sign-in limits are kept in memory and the data in files.
- If you put a service such as Cloudflare in front, all visitors seem to come from that service's network and
  share its limits. Set `trusted_proxies` and `trusted_proxies_strict` in `frontend/Caddyfile` first.
- Docker may show visitors who use IPv6 as one address, so they can share limits too. Publishing only an
  IPv4 (A) record for your domain avoids that.
- Email addresses aren't confirmed.
- When someone deletes their account, it stays in any backup you made earlier. Delete old backups from time to time.
- Read the terms of the [sites the listings come from](#where-listings-come-from) before you publish them.

## Claude features

These need credentials and send data to Claude: AI analysis (your profile and the
listing), CV import (the PDF), and reading listings from web pages (the page text).
Everything else, including RSS and Atom feeds, works without.

Copy `.env.example` to `.env`, set `ANTHROPIC_API_KEY`, and restart the app. Without Docker you can also
sign in with the [`ant` CLI](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart): `ant auth login`.
Set `OF_AI_MODEL` to use a different Claude model.

## Adding sites

Paste a link under Settings, Sites. Feeds are read directly. On other pages Claude finds
the listings, which is billed on every check. Pages that need a login, block automated
reading (`robots.txt` is respected) or only load in a browser won't work.
Check that a site's terms allow this before you add it.

## Where listings come from

Eleven free sites are connected from the start (`DEFAULT_SITES` in `backend/app/scraping.py`):
Himalayas, We Work Remotely, Remotive, Arbeitnow, UN Careers and the African Union for jobs, and Opportunity Desk,
Opportunities Circle, Opportunities For Africans, Opportunities for Youth and Scholars4Dev for scholarships,
fellowships, internships and grants. They are read when you open the app, at most every
6 hours. Listings you haven't touched are dropped after 45 days. Their `robots.txt` files allow this,
but read their terms before you publish or sell anything built on them.

Choosing your country in the profile adds sites for it (`COUNTRY_SITES`): a Himalayas search for
jobs open to that country, and for Ethiopia also ReliefWeb and NGO Jobs in Ethiopia. The Himalayas
search sends your country and the names of up to six of your skills, nothing else.

The United Nations and African Union readers are in `backend/app/institutions.py`. Jobs that are only
for UN staff are left out, and AU jobs, which are posted in English and French, are shown in English.
The UN list covers the Secretariat and the bodies that recruit with it. Agencies with their own job
sites, such as UNDP and UNICEF, aren't included.

## Who can apply

`backend/app/eligibility.py` compares each listing with your country, using the countries a remote
job allows, visa support for on-site jobs, and what a post says about nationality or residence.
UN and AU jobs follow their own rules: for example, UN National Officers have to be nationals
of the country they work in, and AU professional posts ask for an African passport.
"Not open" listings move to the weak matches. When a listing doesn't say, the app says so. It reads
wording, not intent, so check the official rules before you apply. A short
list there (`CLOSED`) names companies that say they don't accept a country even when their ads say "worldwide".

## Degree and experience

`backend/app/requirements.py` reads which degree and how many years a listing firmly asks for, and
compares them with your profile. "Preferred" and "a plus" are ignored. A listing that needs a higher
degree, or three or more years beyond yours, moves to the weak matches. "Or equivalent experience"
only lowers the score a little. For scholarships it uses the level of study named in the title.

## License

[MIT](LICENSE)
