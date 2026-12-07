# Documentation index

Entry point for every note under `docs/`. Read `AGENTS.md` for the project rules and `README.md`
for setup first. The `.md` files are the source of truth; where a Persian, clickable rendering
exists it is linked as **HTML**. A Persian version of this index is `docs/index.html`.

## Overview

| Document | What it covers |
|---|---|
| [overview/site-map.md](overview/site-map.md) · [HTML](overview/site-map.html) | Every page, admin menu group, backend module and main table |
| [overview/architecture-phase-1.md](overview/architecture-phase-1.md) | Current map, confirmed contradictions, risks, folder boundaries and staged work |

## Operations (Docker and deployment)

| Document | What it covers |
|---|---|
| [operations/docker.md](operations/docker.md) | Docker runbook: build, recreate, checks, offline build, port and rollback |
| [operations/deployment.md](operations/deployment.md) | Server variables, deployment routine, staging releases, first-start checks |
| [operations/ports.md](operations/ports.md) | Port usage on this computer |
| [operations/legacy-voice-cleanup.md](operations/legacy-voice-cleanup.md) | Backed-up, manual removal of obsolete voice tables |
| [operations/pending-database-cleanup.md](operations/pending-database-cleanup.md) | Outstanding database cleanup, tracked per environment |

## Accounts

| Document | What it covers |
|---|---|
| [accounts/account-menu.md](accounts/account-menu.md) | Website header, profile menu, language and theme |

## Learning

| Document | What it covers |
|---|---|
| [learning/curriculum.md](learning/curriculum.md) · [HTML](learning/curriculum.html) | Curriculum data and levels |
| [learning/browser-voices.md](learning/browser-voices.md) | Device voices, speech speed, storage, fallback and verification |

## Billing

| Document | What it covers |
|---|---|
| [billing/registration-plan-and-topup.md](billing/registration-plan-and-topup.md) · [HTML](billing/registration-plan-and-topup.html) | Sign-up, monthly plan, plan reservation, token top-up and usage reports |

## Conversation partner

| Document | What it covers |
|---|---|
| [partner/conversation-partner.md](partner/conversation-partner.md) · [HTML](partner/conversation-partner.html) | Modes, learner profile, level policy, output contract, teacher notebook and build plan |
| [partner/start-prompt-sample.md](partner/start-prompt-sample.md) | Sample start prompt |
| [partner/prompt-example.html](partner/prompt-example.html) | Sample prompts (readable) |

## Testing

| Document | What it covers |
|---|---|
| [testing/po-test-plan.md](testing/po-test-plan.md) · [HTML](testing/po-test-plan.html) | Tester checklist |

## Conventions

- Add new notes under `docs/<topic>/` and link them from this index.
- Keep `HANDOFF.md`, `AGENTS.md` and the topic notes current when behavior, paths or decisions change.
