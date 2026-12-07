# zaban

A one-to-one AI English tutoring service (گفتاریار). Each lesson is one student and one AI tutor. The lesson runs by turns: the student speaks or types and presses Send, then the tutor answers in text (and by voice, when the browser supports speech synthesis), then the student's turn again.

This project is independent and lives in its own git repository. Backend Python code is under `src/backend/`; frontend assets are under `src/frontend/static/`. Both packages are installed together.

Backend routes live in `src/backend/routes/` by area (accounts, admin, billing, integrations, learning and public). Application services live in `src/backend/services/` by area (accounts, billing, integrations, learning, partner and settings). The external conversation API remains in `src/backend/conversation/`, and database code remains in `src/backend/database/`. `main.py` registers the routers; see `docs/overview/site-map.md` for the detailed map.

Frontend pages and page scripts are grouped by feature in `src/frontend/static/pages/` and `src/frontend/static/js/`. Shared styles, common scripts, partials and vendor assets remain in `static/`. Source runs without an editable install need `src` on `PYTHONPATH`.

Documentation is organized by topic under `docs/`; start at `docs/index.md` (readable Persian version: `docs/index.html`). Automated tests are grouped by feature under `tests/`, with shared fixtures and helpers at its root.

## Setup (first time)

1. Copy the example settings file:

   ```bash
   copy .env.example .env
   ```

2. Open `.env` and fill in `SECRET_KEY` with a long random value.
   Generate one with: `python -c "import secrets; print(secrets.token_urlsafe(32))"`

`.env` holds every secret and is never committed to git. The code contains no passwords or keys.

## Run with Docker

```bash
docker compose up --build
```

Then open:

- http://127.0.0.1:8020 — landing page (Persian / English)
- http://127.0.0.1:8020/student — student sign-in
- http://127.0.0.1:8020/login — sign-in (mobile number and password, or an SMS code)

Docker uses SQLite at `/data/zaban/zaban.db` in the persistent `sqlite_data` volume. Avoid `docker compose down -v`, which removes Compose volumes and their data.

To use real Claude replies, enter the API key in the admin panel (AI section). Without a key the app runs in offline mode, which costs nothing.

Docker reads `.env` only when the container is created. After you change a value in `.env` (for example `ADMIN_PASSWORD`), recreate the app container:

```bash
docker compose up -d --force-recreate app
```

The app is then at http://127.0.0.1:8020 (or the port set by `ZABAN_PORT`).

### Testing without an AI key

Without an AI key the app runs in **offline mode**, so the whole flow can be tested for free. The `mode` field in the API shows `live` or `offline`. Configure the AI key in the admin panel to switch to live replies.

## Accounts

- **Adults** are the only website users. They sign in with a mobile number and a password (SMS codes are used to sign up and to reset the password). An adult learns for themself, and only they can see their own reports.
- **Learners created through a customer's API key** sign in with a username and a password. After 3 wrong passwords the login pauses for 15 minutes.
- **SMS**: enter the Kavenegar key and an approved template name (one token for the code) in the admin panel (SMS section). Without a key, development uses an in-memory sender and nothing is sent. In production, codes cannot be sent until the key is entered.
- An adult can also be created from the command line. Replace the placeholders with real values:

```bash
docker compose exec app python -m backend.cli adult --phone 09121234567 --name "<full name>"
```

- **Customer sites (tenants)** are created the same way. The API key is shown once:

```bash
docker compose exec app python -m backend.cli tenant "Customer Name" --quota 1000000 --days 30
```

## Conversation partner (گفتاریار)

Lessons and free conversation use the conversation partner, described in `docs/partner/conversation-partner.md` (built in phases 0 to 7; status in section 15.11). Free conversation is in the header menu (`/student?free=1`).

- The partner answers in JSON. A valid answer is shown and logged; an invalid one is shown as plain text and logs nothing.
- Speech recognition runs through the browser; the application server receives the transcript, not microphone audio. The browser's recognition provider may receive audio; no outside pronunciation-scoring service is used.
- Tutor speech uses the browser's available voices. Voice selection and speed are saved on that browser, not in the account database; see `docs/learning/browser-voices.md` for online voices and fallback.
- When a lesson's time runs out the learner decides: go on without a time limit, or end it. The end routine (summary, five criteria, notebook) runs at the end or at the next lesson.
- The administrator sets the numbers, rules, level policy, rhythm, the content library and the notebook rule in the «مجموعه پرامپت» group of the admin panel.
- The learner's notebook is never shown to the learner.

## Lesson rules

- Consent is required before a lesson can start. A website adult accepts the terms at sign-up, and that is stored as their consent when their learner profile is created. Customer sites record consent with `POST /students/{id}/consent`.
- Only one lesson can run per student at a time.
- The server keeps the timer. When time runs out, the learner chooses to go on without a time limit or to end the lesson.
- The student cannot speak while the tutor is answering. Send is the only way to submit a turn.
- Links, email addresses, long numbers, and private or technical words are blocked before they reach the model.

## Website sign-in

The website uses one HttpOnly cookie, `zaban_student`. Every website user is a student: the adult signs in once and their own learning uses the same cookie. The browser never holds an API key on these pages.

## Public API (for customer sites)

Customer sites call the API from their own server with `X-API-Key`. Routes are under `/v1`:

| Method | Path | Who |
|---|---|---|
| POST | `/students` | tenant key only |
| GET | `/students` | tenant key only |
| GET / PATCH / DELETE | `/students/{id}` | tenant key only (GET also: the student) |
| POST | `/students/{id}/password` | tenant key only |
| POST | `/students/{id}/consent` | tenant key only |
| POST | `/students/{id}/placement` | tenant key only |
| POST | `/students/{id}/plans` | tenant key only (consent required) |
| GET | `/students/{id}/usage` | tenant key or the student |
| POST | `/auth/student-token` | tenant key only |
| POST | `/students/{id}/sessions` | tenant key or the student (consent required) |
| GET | `/students/{id}/sessions/active` | tenant key or the student |
| GET | `/sessions/{id}` | tenant key or the student |
| POST | `/sessions/{id}/messages` | tenant key or the student |
| POST | `/sessions/{id}/end` | tenant key or the student |
| GET | `/students/{id}/reports/progress` | tenant key or the student |
| GET | `/students/{id}/reports/summary` | tenant key only  |
| GET | `/tenant/usage` | tenant key only |

Website sign-in endpoints: `POST /v1/web/user/otp/request` (send a code), `POST /v1/web/user/otp/verify` (sign in, or create the adult account with `full_name`), `POST /v1/web/user/self` (learn for yourself), `POST /v1/web/user/logout-all`, `POST /v1/web/logout`, `GET /v1/web/me`. The adult's profile (name, email, age, gender, photo) is at `GET` and `PUT /v1/web/user/profile`, and the password change is `POST /v1/web/user/password`. The header menu that uses them is described in [docs/accounts/account-menu.md](docs/accounts/account-menu.md). Agents working in this repo should also read [AGENTS.md](AGENTS.md).

## Run locally without Docker

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
uvicorn backend.main:app --reload
```

Local runs use SQLite (`zaban.db`); `DATABASE_URL` can specify a different SQLite file.

## Tests

```powershell
$env:PYTHONPATH = "src"
.venv\Scripts\python.exe -m pytest
```

The owner runs tests; see `HANDOFF.md` for the latest reported status.

## Production

- Set `ENVIRONMENT=production` and a real `SECRET_KEY`. The app refuses to start without it.
- Use HTTPS, so cookies are sent only over secure connections.
- Fill `ADMIN_PASSWORD` and `BASE_URL` (the https address, with the path if the site is not at the root of its domain) in `.env`. Then enter the SMS key, the payment gateway (zarinpal) with its merchant ID, and the AI key in the admin panel. The full list is in `.env.example`.
- Save `.env` as UTF-8 without a BOM. The tests set their own values.

## Running under a path on a shared domain

The app always runs at the root of its own server. To publish it under a path such as `https://example.com/zaban`, do two things:

1. Set `BASE_URL=https://example.com/zaban` in `.env`. The app writes this path into every link, script address and cookie.
2. Let the reverse proxy remove the path before it reaches the app. Nginx:

```nginx
location /zaban/ {
    proxy_pass http://127.0.0.1:8020/;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
}
```

Caddy:

```caddy
handle_path /zaban/* {
    reverse_proxy 127.0.0.1:8020
}
```

The trailing slash in `proxy_pass` is what removes `/zaban`. Without it the app receives paths it does not know.

## Changing the database schema

The database tables are created on startup, and selected added columns are handled by `ADDED_COLUMNS` in `src/backend/database/connection.py`. Other schema changes require a migration. Back up the database before migrating; do not delete Docker volumes to apply schema changes.

## Current limits (MVP)

- **Placement** takes a score from the customer's own test (0 to 100) and maps it to CEFR.
- **Lesson score** is the five-criteria summary (range, accuracy, fluency, interaction, coherence) written at the end of each lesson (`services/partner/partner_end.py`). The level rules are in `services/partner/partner_levels.py`. Check them against real learners before selling.
- **Topic guard** is rule-based, not a full classifier.
- **Quota** is checked before each call and updated after it, without reserving tokens in advance.
- **Prices** in the config are placeholders.
- **Login limits** are stored in the database: SMS codes allow 1 request per minute, 5 per phone and 20 per IP per hour, and 5 tries per code. Passwords lock for 15 minutes after 3 wrong tries. Under several server instances these still work, because the counts are in the database.
- **Not built yet**: a backup code or a way to change a lost mobile number, and a sharing option that lets an adult give someone else access to their own reports.
- **Voice** uses browser speech recognition and synthesis. Recognition or a selected synthesis voice may use an external provider; availability depends on the device and browser. See `docs/learning/browser-voices.md`. Use headphones so the tutor's voice is not picked up by the microphone. The microphone only works on an `https` page (or `localhost`); on plain `http` the browser blocks it without a prompt, so the page shows a guide. The member pages run in the `/app` frame, which is allowed to use the microphone.
- **Background image** is a built-in SVG under a dark overlay. Replace it with a photo only after confirming its license.
- **Passwords and codes**: passwords are hashed with PBKDF2. SMS codes are stored only as HMAC hashes, expire after 5 minutes, and allow 5 tries. A learner's password can be changed by the tenant (customer) that created the learner. Persian, Arabic-Indic and ASCII digits are the same in a phone number, password, SMS code and learner username (letters keep their case), through `normalize_digits` in `src/backend/services/accounts/digits.py`.
- **Adult accounts** registered on the website use the internal platform tenant. API customers retain their own tenants.

## Deployment

The steps for whoever deploys the site, with the variables and the checks, are in [docs/operations/deployment.md](docs/operations/deployment.md).
