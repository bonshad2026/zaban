# Handoff: Zaban staging deployment

Date: 2026-12-01

## User preferences

- Communicate in Persian and guide the user one step at a time when configuring services.
- Never commit, push, create a tag, or deploy without the user's explicit permission for that action. The user most recently emphasized that changes should stay local until they authorize a commit.
- Follow `AGENTS.md`: read `README.md` and relevant topic notes, use feature branches, preserve unrelated work, and do not expose secrets.

## Repositories and local state

- Zaban repository: `C:\My Job\zaban`, GitHub `bonshad2026/zaban`.
- DevOps Stage is a separate Git repository cloned at `C:\My Job\zaban\devops-stage-local`, GitHub `bonshad2026/devops-stage`. It appears as an untracked directory in Zaban; never add it to the Zaban repository.
- Zaban local `main`, remote `main`, and remote `develop` were at `8057dff` when this handoff was written. Check current status and remote refs before further work.
- DevOps local `main` was clean; its remote deploy workflow updates `deploy.lock.json` after a successful deployment, so fetch and inspect before changing it.

## Deployment

- Liara app `bstage` runs content-creator and Zaban together behind Nginx; Zaban is routed under `/zaban`.
- DevOps supports Python 3.13 and the user merged its Zaban and SQLite integration to `main`. The user created a persistent Liara disk named `zaban`, configured `ZABAN__ENVIRONMENT`, `ZABAN__DATABASE_URL=sqlite:////data/zaban/zaban.db`, `ZABAN__BASE_URL`, `ZABAN__SECRET_KEY`, and `ZABAN__ADMIN_PASSWORD`, and added the `DEVOPS_STAGE_TOKEN` GitHub Actions secret to the Zaban repository. Do not print or request secret values.
- Zaban release workflow `.github/workflows/release.yml` packages a tagged release and dispatches deployment to DevOps. Tag `v0.1.1` was pushed; the Zaban release workflow succeeded and DevOps deployment run 46620683337 completed successfully. The user reported the page loads.
- SQLite data is on the persistent disk; it should be backed up consistently, and the staging setup runs a single Zaban process. Do not migrate or delete data without explicit authorization.

## Current issue and uncommitted fix

- The user reported a broken page layout after deployment; the screenshot indicated Bootstrap was not applied.
- Root cause identified in code: HTML served with base path `/zaban` correctly prefixes the `href`, but `common.js` switches the stylesheet using unprefixed `data-rtl` / `data-ltr`, causing the browser to request Bootstrap from the wrong path.
- Local uncommitted changes in `src/zaban/base.py` add those two attributes to the HTML prefixing regex. `tests/test_base_path.py` has matching checks for both a base path and no base path. The user was told the related tests passed; verify the test result independently before relying on it if needed.
- These changes are only local, on `main`, and have not been committed or deployed. Before further changes, inspect `git status` and diffs, preserve the user's work, and work through an appropriate feature branch. After explicit approval, integrate, tag a new version, and verify both release/deploy actions and the real browser behavior.
- The fix touches backend code rather than static files; no static asset version bump is needed for this specific patch. Test the language switch for both Persian and English under `/zaban` after deployment.

## Reminder

This file is a local handoff, not automatic persistent memory. The user should ask the next conversation to read `HANDOFF.md`. Do not commit this file unless explicitly requested.
