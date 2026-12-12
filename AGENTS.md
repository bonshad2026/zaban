# Notes for AI coding agents

This file is for any coding agent (Claude, Codex, or others). It states the project rules that are not obvious from the code. At the beginning of every conversation, read `HANDOFF.md` and `README.md`, then the note for the area you touch.

## Project

- Python 3.13+ FastAPI app with SQLAlchemy. SQLite is used in all environments.
- Backend source is in `src/backend/`; frontend HTML, CSS and JavaScript are in `src/frontend/static/`.
- Frontend pages and page scripts are grouped by feature in `static/pages/` and `static/js/`; shared assets remain in their common folders.
- Database connection and migrations-on-startup are in `src/backend/database/connection.py`; models are in `src/backend/database/models.py`.
- Notes by topic live in `docs/`. The website header and adult account menu are described in `docs/accounts/account-menu.md`.
- Test files are grouped by feature under `tests/`; shared fixtures and learner helpers are at the root of `tests/`.
- `docs/overview/site-map.md` is the overview of every page, admin menu group, backend module and main table. Read it before changing the site.

## Commands

- Tests: the user runs them. If editable installation is unavailable, set `$env:PYTHONPATH = "src"` in PowerShell, then run `.venv\Scripts\python.exe -m pytest`; append `tests/<area>/<file>.py` for a single file.
- Docker: `docker compose up -d --build`. The app is at `http://127.0.0.1:8020` on this computer (see `docs/operations/ports.md`).
- Local run on another port: see `docs/operations/ports.md`. Do not use ports 8000 or 8001 for zaban.

## Rules

- **Handoff and docs:** Every fix ends with the docs updated in the same change: a new entry at the top of `HANDOFF.md`, plus this file and the relevant topic doc when decisions, behavior, paths, or test status change. Record unfinished work and unverified checks accurately. Keep documentation concise and avoid duplicating facts across files.
- **Digits:** Persian, Arabic-Indic and ASCII digits are the same in a phone number, password, SMS code and learner username, so a typed value does not depend on the keyboard. Letters keep their case. `src/backend/services/accounts/digits.py` (`normalize_digits`) is the one place that maps them.
- **Architecture:** Keep frontend, backend, database and deployment responsibilities discoverable and group code by feature as the staged refactor proceeds. Give shared rules and configurable values a clear source of truth; avoid needless duplication and abstraction.
- **No static configuration in code:** Do not define configurable values as static literals in the source. Server values come from the environment and are listed in `docs/operations/deployment.md`; service values are set in the admin panel and stored in `AppSetting`. When a value must be shared, define it once in the layer that owns it instead of duplicating it.
- **Git and tests:** The user runs Git commands and tests unless explicitly authorizing a particular action for one occasion. Never include the separate DevOps deployment repository (`bonshad2026/devops-stage`) in this repository; clone it outside this tree. Only commit, push, merge or deploy when explicitly requested for that action.
- **Regression tests:** Every requested change, however small, must include relevant automated tests for its behavior and affected contracts. If automation is not reasonably possible, document why and what manual verification is needed. The owner runs the tests.
- **Docker and dependencies:** The user runs Docker commands themselves. Prefer existing local images and build cache; do not pull or download images, packages, or dependencies to solve a build problem. Docker builds can still access the network when an image or cached layer is missing, so do not describe a normal build as guaranteed offline. Ask the user to share errors and inspect locally available images when needed.
- **Static files are baked into the image.** After any change under `src/frontend/static/`, rebuild with `docker compose build app` (not `--no-cache`: the Dockerfile keeps the packages in their own cached layer, so only the project is rebuilt), then `docker compose up -d --force-recreate app`. Check the new text with curl afterwards.
- **Front end: Bootstrap first.** The pages use the local Bootstrap 5.3.3 files under `static/vendor/bootstrap/` (`#bsCss` in each page's head). `common.js` swaps the RTL build for the LTR build when the language changes. Use Bootstrap's own classes (`d-flex`, `gap-*`, `btn`, `nav-link`, `dropdown-*`, `order-*`) wherever they exist. Keep custom classes to a minimum. `css/app.css` holds only the site palette (Bootstrap variables are mapped to the theme's `--bg`, `--card`, `--text`, `--accent`, `--border`) and the few things Bootstrap does not cover.
- **Header and menus.** The header is `partials/header.html`. The order of its items is set by `order-*` rules in `css/app.css`: Persian (sidebar on the right) and English (sidebar on the left) are mirrors. On a phone the public links and their ☰ button are hidden. Signed in, the language switch is the first row of the profile menu; guests keep the header switch. The profile menu and the language list open from the side of their button (`data-side`, set in `common.js`), and close on a tap outside, including a tap inside the framed member page. Do not add a second header markup.
- **Owner decisions and regression tests:** Do not make unrequested visual or product decisions or override previously approved behavior; ask the owner when such a choice is needed. Add meaningful regression tests for requested changes, including responsive visibility, menu placement and interaction when applicable. The owner runs the tests.
- **Member pages.** Every learner section starts with an accent title inside its first card, the same text as its menu item. A new learner section follows that pattern.
- **Drop-down lists.** Every `<select>` is drawn with a Bootstrap menu by `common.js`. The native `select` stays in the page and holds the value, so scripts keep reading and setting `select.value`.
- **Service settings live in the admin panel.** Keys for SMS, payment, AI, token prices and the contact details are stored in the database (`AppSetting`) and set in `/admin`. Nothing reads them from the environment. Server variables are listed in `docs/operations/deployment.md` and `.env.example`. Missing panel values fall back to the defaults in `services/settings/settings_store.py`. The site address comes from `BASE_URL` only.
- **Navigation:** member pages (`/student`, `/plan`, `/learning-info`, `/level`, `/students`, `/payments`, `/requests`, `/referrals`) open inside the shell page `/app`, which keeps the header and the side menu in place. In JavaScript, navigate with `Z.go(path)` (or `Z.go(path, true)` to replace), never with `location.href` or `location.replace`, so a page inside the frame moves the whole window. Member lists live in `MEMBER_PATHS` in `common.js`; add a new member page to that list.
- **Base path:** the site can run under `BASE_URL` (for example `https://example.com/zaban`). On the server, write links with `with_base()` from `backend/base.py`, and set cookies with `cookie_path()`. In JavaScript, write addresses with `Z.url()`. Never write a root-relative address (`href="/..."`) that the browser will follow without the base path.
- **Static cache:** the server sends `Cache-Control: no-cache` for `/static/`, so the browser revalidates every asset and picks up a rebuild without editing pages. Do not add or bump `?v=` query strings for cache busting; the legacy ones are harmless.
- **Git:** work on a feature branch. Do not commit to `develop` directly. Develop only moves forward with `git merge --ff-only`. Never force-push or reset a shared branch. Do not push unless the user asks.
- **Secrets:** `.env` is never committed. Do not print or copy its values.
- **Adults only:** the product serves adults only. Every learner is an adult who learns for themself (`self_owner_id`), or a learner created through a customer's API key. Do not add child (under 18) account types, age bands other than `adult`, parent-managed learners, or school-grade fields. On 2026-11-15 the owner removed all child logic (code, curriculum rows for bands K, J, T, S, the `purge-children` command, child demo data), and the test data with under-18 records was deleted. If a request seems to need child support, ask the owner first. Report counts only, never names.
- **Persian UI:** public pages are bilingual through `data-fa` and `data-en` attributes and the `ERROR_TEXT` tables in `common.js`. A new server error message needs an entry in both English and Persian tables.
- **Element IDs:** page scripts use short generic IDs such as `infoForm`. Header dialogs use the `acc` prefix so they do not clash with those IDs.

## Where to look

| Topic | Start here |
|---|---|
| Sign-in and accounts | `README.md` (Accounts, Website sign-in), `src/backend/routes/accounts/web.py`, `src/backend/routes/accounts/account.py`, sign-in page `static/pages/accounts/login.html` (`/login`) |
| Website header, profile menu and the shell (`/app`) | `docs/accounts/account-menu.md` |
| Curriculum | `docs/learning/curriculum.md`, `src/backend/curriculum_data.py` |
| Conversation partner (modes, learner profile, level policy, output contract, teacher notebook, build plan) | `docs/partner/conversation-partner.md` v0.7 (design v0.7, built in phases 0 to 7; status per phase in section 15, open checks in section 15.11), sample prompts in `docs/partner/prompt-example.html`. The lesson/talk clock starts with `POST /v1/sessions/{id}/start` when the learner presses «شروع کنیم», not at session creation. Test plan for a tester: `docs/testing/po-test-plan.md` |
| Browser voice, speed, local storage and fallback | `docs/learning/browser-voices.md`, `src/frontend/static/js/learning/accents.js` and `student.js` |
| Removing old accent and recorded-voice tables | `docs/operations/legacy-voice-cleanup.md` (manual cleanup after backup; never automatic at startup) |
| Pending database cleanup after code removal | `docs/operations/pending-database-cleanup.md` (track completion per environment) |
| Database columns added after first release | `ADDED_COLUMNS` in `src/backend/database/connection.py` |
| Service settings (SMS, payment, AI, prices, contact) | `src/backend/services/settings/settings_store.py`, admin panel `static/pages/admin/admin.html` and `static/js/admin/admin.js`, endpoints in `src/backend/routes/admin/admin_ops.py` |
| Sign-up, monthly plan, plan reservation, token top-up and usage reports | `docs/billing/registration-plan-and-topup.md` (readable copy: `docs/billing/registration-plan-and-topup.html`), `src/backend/services/billing/payments.py`, `src/backend/services/accounts/tenants.py`, `src/backend/routes/billing/billing.py` |
| Index of every documentation file | `docs/index.md` (readable copy: `docs/index.html`) |
| Docker runbook (build, recreate, offline build, rollback) | `docs/operations/docker.md` |
| Deployment and server variables | `docs/operations/deployment.md` |
| Header, profile menu, language and theme | `static/partials/header.html`, `static/css/app.css` (end of file), `static/js/common.js` (`initSiteHeader`, `initLang`, `initTheme`) |
| Port usage on this computer | `docs/operations/ports.md` |
| Pages, admin menu, data and open items | `docs/overview/site-map.md` |
| Prompts (lesson and self-test) | `src/backend/services/learning/prompt_template.py`, `src/backend/services/learning/self_test_prompt.py` |
| Help content tags and filters | `src/backend/services/learning/help_content.py`, `src/backend/routes/learning/learning_aids.py` |
