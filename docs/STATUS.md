# Status

## Current

- Milestone: **M1 — Scaffold**
- Branch: none yet
- Next step: install `uv` (`sudo pacman -S uv`), then start `chore/scaffold-backend`.

## Milestones

Each milestone ends with a user review checkpoint.

### M0 — Project setup ✅
- [x] Git repository, `CLAUDE.md`, `docs/ARCHITECTURE.md`, `docs/STATUS.md`

### M1 — Scaffold
- [ ] Backend: uv project, FastAPI app, settings, structlog, health endpoint
- [ ] Docker Compose: Postgres, Redis, MinIO
- [ ] SQLAlchemy async + Alembic, schema per module
- [ ] Outbox + arq worker + event dispatch with idempotent consumers
- [ ] Tooling: ruff, mypy strict, import-linter, pre-commit
- [ ] Test infra: pytest, pytest-asyncio, testcontainers
- [ ] Frontend: Vite + React + TS, Tailwind, shadcn/ui, TanStack Query/Router, orval client

### M2 — Documents
- [ ] Upload, MinIO storage, hash dedup
- [ ] List / get / file URL endpoints
- [ ] Status tracking from events + status history
- [ ] SSE stream of status updates
- [ ] Frontend: Inbox (upload + live list), Documents table

### M3 — Extraction
- [ ] `LLMProvider` port + DeepSeek adapter
- [ ] PDF text layer / page images (PyMuPDF)
- [ ] Classification + invoice schema + extraction slice
- [ ] Rerun extraction, LLM call logging (tokens, cost, latency)

### M4 — Validation & counterparties
- [ ] Validation rules (totals, VAT, tax ID checksum, dates, duplicates, amount anomalies)
- [ ] Routing decision (auto / review)
- [ ] Counterparties CRUD + fuzzy match + learn from approvals

### M5 — Review & identity
- [ ] Review queue, approve with corrections, reject
- [ ] Auth: login/logout/me, JWT in httpOnly cookie
- [ ] Frontend: Review screen (PDF + form + issues), Counterparties, Login

### M6 — Export & channels
- [ ] Export to Google Sheets, XLSX/CSV download, webhook
- [ ] Telegram bot: intake + notifications
- [ ] Mailbox polling (IMAP)

### M7 — Evals & analytics
- [ ] Synthetic invoice generator (Jinja2, WeasyPrint, Faker, Augraphy)
- [ ] Eval CLI + results stored in DB
- [ ] Analytics projection + dashboard
- [ ] Frontend: Dashboard, Evals screens

### M8 — Post-MVP
- [ ] GitHub repo, CI (lint, typecheck, tests, quick eval)
- [ ] CD to Azure VM on merge to `main` (Docker Compose + Caddy)
- [ ] Supplier memory (few-shot from approved documents)
- [ ] More document types (act, UPD, waybill), contract analysis

## Decisions

- Python backend (FastAPI), React + TS frontend; no n8n.
- Modular monolith, vertical slices, no repositories, outbox events.
- LLM: DeepSeek (V4.1 Flash, vision-capable) behind `LLMProvider`; verify exact model id in the DeepSeek console.
- Merge regular features without review; review at checkpoints.

## Known issues / environment

- `uv` is not installed yet.

## Notes for next session

- Start M1 with the backend scaffold.
