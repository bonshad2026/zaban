# Deployment

This is the guide for whoever deploys zaban (Liara or another server). Read it before the first start of a new version.

## 0. Deployment routine (at a glance)

Run these in order from the project root. Each step is explained in the sections below.

1. Check the server environment: `ENVIRONMENT`, `SECRET_KEY`, `DATABASE_URL`, `BASE_URL`,
   `ADMIN_PASSWORD` (see section 1).
2. Back up the database (section 5).
3. Build the image: `docker compose build app`.
4. Recreate the container: `docker compose up -d --force-recreate app`.
5. Watch the startup log: `docker compose logs --tail 50 app`.
6. Check `/health` returns `200`, then open the site and go through the checks in section 4.
7. On a new database, fill the admin panel sections from section 2.
8. Keep the previous image so you can roll back.

Static files are baked into the image, so a change under `src/frontend/static/` needs steps 3 and 4
as well. For the local Docker runbook, see `docs/operations/docker.md`. For the shared staging
release flow (tag, GitHub release, `devops-stage`), see section 7.

Existing databases can retain obsolete voice tables after this release. Their optional manual cleanup, backup and rollback precautions are in `docs/operations/legacy-voice-cleanup.md`; application startup does not delete them.

## 1. What the server needs

Set these as environment variables on the server (Liara: the app's environment settings).

| Variable | Value | Note |
|---|---|---|
| `ENVIRONMENT` | `production` | Required. The app refuses to start without `SECRET_KEY` in production. |
| `SECRET_KEY` | long random text | Required. Keep it: changing it signs everyone out. |
| `DATABASE_URL` | SQLite file URL | Required for shared staging; use persistent storage. |
| `BASE_URL` | `https://<domain>` or `https://<domain>/zaban` | The full public address, including the path when needed; also used for payment returns. If unset, the code defaults to `http://127.0.0.1:8020`; set it explicitly on servers. |
| `ADMIN_PASSWORD` | strong password | Without it nobody can sign in to `/admin`. |
| `OTP_TTL_SECONDS` | `60` | How long an SMS code is valid, as a positive integer in seconds. |
| `SESSION_TOKEN_TTL`, `WEB_SESSION_TTL` | `900`, `43200` | Session lengths as positive integers in seconds. |
| `ZABAN_PORT` | `8020` | Only for Docker Compose. |
| `CONVERSATION_ALLOWED_ORIGINS` | comma-separated HTTP(S) origins | Only if another website calls the conversation API from a browser; origins cannot include paths. |

`ENVIRONMENT` accepts `development` or `production`.

Docker Compose overrides `DATABASE_URL` from `.env` with its persistent SQLite volume path. For direct local execution, set `BASE_URL` to the actual public address and port, for example `http://127.0.0.1:8010`; `.env` is loaded by Compose, not automatically by a direct Python run.

The microphone (browser speech recognition and `getUserMedia`) only works on a secure page. Serve Zaban over HTTPS and set `BASE_URL` to the `https://` address. On plain `http` Chrome blocks the microphone without showing a permission prompt; the learner then sees the in-page guide instead. The `/app` frame carries `allow="microphone"`, so member pages can ask inside it.

## 2. Service settings (SMS, payment, AI, prices, contact)

These are **not** environment variables any more. They are kept in the database and set in the admin panel at `/admin` (sections: SMS, Payment, AI model, System settings).

The panel starts empty on a new database, so fill in every section after the first start. Do not put these values in the server's environment: nothing reads them from there.

Values that the panel needs: the SMS key and template, the payment provider and merchant ID, the AI provider, key, and model, the token prices, and the contact phone and email.

## 3. Build and run with Docker

```bash
docker compose build app
docker compose up -d --force-recreate app
docker compose logs --tail 50 app
```

- The packages are a separate cached layer. A normal `docker compose build app` rebuilds only the project, so there is no need for `--no-cache`.
- Static files (HTML, CSS, JavaScript) are part of the image. After any change to them, rebuild the image.
- The app listens on port 8000 inside the container. Docker publishes it on `ZABAN_PORT` (default 8020).

## 4. Check after the deployment

Open the site and check each of these:

- [ ] The home page and the sign-in page open.
- [ ] `/admin` opens and signs in with `ADMIN_PASSWORD`.
- [ ] **SMS:** the SMS section shows the provider as Kavenegar and a key marked as set. Request a sign-in code on a test number.
- [ ] **Payment:** the payment section shows ZarinPal and a merchant ID marked as set. The callback address in the panel uses `BASE_URL`.
- [ ] **AI:** the AI section shows the provider, the model and a key marked as set. A lesson reply comes back (not the offline reply).
- [ ] **Prices and contact:** the token prices are filled, and the contact page shows the details you set.
- [ ] The header on a computer and a phone: sign-in and sign-up for a visitor, and the profile for a signed-in user.

If a panel value is empty, that feature does not work and the user sees a plain message (for example "The SMS could not be sent"). No user is shown anything about settings.

## 5. Before you deploy

- Back up the database; for SQLite, use its backup API or stop the app before copying it.
- Keep the previous image, so you can go back to it if needed.

To go back: start the previous image again. The database is shared, so any settings changed in the panel stay as they are.

## 6. Local development

For a local run, copy `.env.example` to `.env`, fill in `SECRET_KEY`, and use `ENVIRONMENT=development`. The development SMS sender and the fake payment gateway are used when the panel is empty.

## 7. Shared staging releases

The `Release and request staging deployment` GitHub Actions workflow runs when a tag such as `v1.2.3` is pushed. It publishes a GitHub release containing `zaban-v1.2.3.tar.gz` and its SHA-256 checksum, then sends a `release` repository dispatch to `bonshad2026/devops-stage` for project `zaban`. The tag must use the version format accepted by that repository. The archive contains the application source and package metadata, not `.env` or database data.

Set the `DEVOPS_STAGE_TOKEN` Actions secret in this repository to a token permitted to dispatch workflows to `devops-stage`. The workflow only requests deployment; a successful dispatch does not mean that deployment succeeded. Check the deploy workflow in `devops-stage` for the result. If dispatch fails after the release is published, rerun the deployment from `devops-stage` with project `zaban` and the tag version.

The shared stage must first include the Zaban integration: Python 3.13 support, its app configuration, and persistent storage. For SQLite, create a persistent `zaban` disk mounted at `/data/zaban` and set `ZABAN__DATABASE_URL=sqlite:////data/zaban/zaban.db`. Run only one Zaban process against this database. The app runs `uvicorn backend.main:app --host 127.0.0.1 --port <app-port>`, with `/zaban` stripped by the proxy and `BASE_URL` set to the full public URL ending in `/zaban`. The stage app config `apps/zaban/app.json` must keep `entry` at `backend.main:app`; a stale `zaban.main:app` makes the Zaban child process crash and `/zaban` return 502. Set production secrets and the database URL in the stage environment, never in the release archive. The stage records the version in `deploy.lock.json` after its first successful deployment.

Configure and verify the stage integration before pushing the first release tag; publishing a tag alone cannot add Python support or provision persistent storage.
