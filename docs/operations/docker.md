# Docker runbook (zaban)

Short, ordered commands for running zaban with Docker Compose on this computer.
For the server and the shared staging release, see `docs/operations/deployment.md`; for port
numbers see `docs/operations/ports.md`.

## What you need first

- `.env` next to `docker-compose.yml`, with at least `SECRET_KEY` filled in. Copy `.env.example`
  the first time. `.env` is never committed.
- Docker Desktop running.

Compose publishes the app on `ZABAN_PORT` (default `8020`) and keeps SQLite at
`/data/zaban/zaban.db` inside the `sqlite_data` volume.

## Routine: bring the latest changes up

Run these in the project root, in order.

PowerShell:

```powershell
docker compose build app
docker compose up -d --force-recreate app
docker compose logs --tail 50 app
```

bash:

```bash
docker compose build app
docker compose up -d --force-recreate app
docker compose logs --tail 50 app
```

- The dependencies are a separate cached layer, so a normal `docker compose build app` rebuilds
  only the project. Do not use `--no-cache`.
- Static files (HTML, CSS, JavaScript) are baked into the image. After any change under
  `src/frontend/static/`, run the same two steps (`build` then `up -d --force-recreate`).
- `up -d` alone does not pick up new code or new static files; the image must be rebuilt first.

## Check it is up

```powershell
docker compose ps
curl.exe -s -o NUL -w "%{http_code}`n" http://127.0.0.1:8020/health
```

Expect `200`, then open <http://127.0.0.1:8020>.

## Does the build download anything?

Not normally. `python:3.13-slim` is already local and the dependency layer is cached, so only the
code and static layers are rebuilt. A Docker build can still reach the network if the base image
or a cached layer is missing, so it is not guaranteed to be offline.

To see what happens, build with plain output and watch for `Pulling` or `Downloading`:

```powershell
docker compose build app --progress=plain
```

To guarantee no download, build with the network off. If everything is cached the build succeeds;
if something would need the network, pip stops with an error:

```powershell
docker build --network=none -t zaban-app .
docker compose up -d --force-recreate app
```

`zaban-app` is the image name Compose uses for a project folder named `zaban`. If your folder has
another name, use the image name Compose shows (usually `<folder>-app`).

## Change the port

Set `ZABAN_PORT` in `.env` (for example `ZABAN_PORT=8030`) and recreate the container:

```powershell
docker compose up -d --force-recreate app
```

## Data and rollback

- The database lives in the `sqlite_data` volume. Never run `docker compose down -v`; `-v`
  deletes the volume and the data.
- Before an update, back up the database: use the SQLite backup API, or stop the app before
  copying the file.
- Keep the previous image to roll back. Start it again to go back; panel settings live in the
  database, so they stay as they are.
