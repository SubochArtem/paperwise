# Paperwise

**English** · [Русский](docs/README.ru.md)

AI-powered processing of incoming business documents. Invoices, acts, UPDs and waybills arrive by upload, email or Telegram. An LLM extracts the data, rule-based checks validate it, and a person reviews only what looks wrong. Approved documents are exported to a spreadsheet, a webhook or Google Sheets.

**Live demo:** https://vashsait.duckdns.org. Sign in with any Google account to get 20 demo documents. Demo data is visible only to you.

![Inbox](docs/screenshots/en/01-inbox.png)

## How it works

```
intake (upload · email · Telegram)
  → extraction (LLM reads the PDF text layer or page images)
  → validation (totals, VAT, tax IDs, dates, duplicates, amount anomalies, counterparty registry)
  → automatic approval, or human review
  → export (webhook · Google Sheets · XLSX/CSV)
```

## Features

### Sign-in

Staff sign in with a password. Anyone can try the demo with Google. Demo users get a document quota, see only their own data and cannot reach the administration pages.

![Login](docs/screenshots/en/00-login.png)

### Inbox and documents

Drop PDF, PNG or JPEG files, or paste them with Ctrl+V. Statuses update live (server-sent events). A file uploaded twice is recognized by its hash and does not create a second document.

![Documents](docs/screenshots/en/02-documents.png)

The document page shows the file, its metadata, the full status history and the export jobs.

![Document](docs/screenshots/en/03-document.png)

### Review

Documents with validation errors go to the review queue.

![Review queue](docs/screenshots/en/04-review-queue.png)

The review screen puts the original next to the extracted data. Issues are highlighted on the fields they refer to. The reviewer fixes the values, links the counterparty, then approves or rejects. Corrections are stored as a field diff.

![Review](docs/screenshots/en/05-review.png)

### Counterparties

The registry of suppliers learns from approvals: new suppliers, aliases and missing tax IDs. Incoming documents are matched by tax ID, then by fuzzy name. An unknown supplier or a tax ID mismatch sends the document to review.

![Counterparties](docs/screenshots/en/06-counterparties.png)

![Counterparty](docs/screenshots/en/07-counterparty.png)

### Exports

Every approved document is delivered to each enabled target: an HMAC-signed webhook or Google Sheets. Delivery is retried, and failed jobs can be resent by hand. Approved invoices can also be downloaded as XLSX or CSV for a date range.

![Exports](docs/screenshots/en/08-exports.png)

### Dashboard

The dashboard shows volume, straight-through rate, LLM cost per document, median processing time and the most frequent validation issues.

![Dashboard](docs/screenshots/en/09-dashboard.png)

### Email intake

Mailboxes are added on the Settings page. They are polled over IMAP every minute and opened read-only. Invoice attachments from new emails become documents with the source "Email".

![Document received by email](docs/screenshots/en/15-email-document.png)

### Telegram bot

Link a chat from Settings with a one-time link, then send invoices to the bot as files or photos. The bot replies to each document with its outcome. It also notifies linked users when a document needs review or fails to process.

![Telegram bot](docs/screenshots/telegram-bot.png)

### Settings

Settings cover supplier memory, Telegram, mailboxes and export targets. Supplier memory re-reads a document from a known supplier with that supplier's previously approved invoices as examples.

![Settings](docs/screenshots/en/13-settings.png)

### Evals

Extraction quality is measured on synthetic and real datasets with ground truth. Each run reports field accuracy, exact matches, straight-through rate, unsafe auto-approvals, cost and latency. Two runs can be compared side by side. Runs are started from the CLI.

![Eval runs](docs/screenshots/en/10-evals.png)

![Eval run](docs/screenshots/en/11-eval-run.png)

![Run comparison](docs/screenshots/en/12-eval-compare.png)

### Themes and languages

The UI comes in light and dark themes, in English and Russian.

![Dark theme](docs/screenshots/en/14-dark-theme.png)

## Tech stack

- **Backend:** Python 3.14, FastAPI, SQLAlchemy (async) + Alembic, PostgreSQL, Redis + arq (outbox workers), SeaweedFS (S3), PyMuPDF, aiogram.
- **LLM:** DeepSeek behind an `LLMProvider` port, so it can be swapped for another provider.
- **Frontend:** React, TypeScript, Vite, TanStack Router and Query, Tailwind, shadcn/ui, orval (generated API client), i18next.
- **Architecture:** modular monolith with vertical slices and events through a transactional outbox. Module boundaries are enforced by import-linter. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
- **Delivery:** GitHub Actions CI (lint, typecheck, tests). CD builds images into GHCR and deploys them with Docker Compose behind Caddy to an Azure VM.

## Running locally

Requirements: Docker, [uv](https://docs.astral.sh/uv/), Node.js.

```bash
# infrastructure: Postgres, Redis, S3
cd src/deploy && docker compose up -d --wait

# backend
cd src/backend
cp .env.example .env               # set DEEPSEEK_API_KEY
uv sync
uv run alembic upgrade head
uv run python -m app.modules.identity.cli create-user you@example.com --role admin
uv run uvicorn app.main:app --reload --timeout-graceful-shutdown 3
uv run arq app.worker.WorkerSettings   # in another terminal
uv run python -m app.bot               # optional, needs TELEGRAM_BOT_TOKEN

# frontend
cd src/frontend
npm install
npm run dev                        # http://localhost:5173
```

Tests and checks:

```bash
cd src/backend && uv run ruff check . && uv run mypy app tests migrations conftest.py && uv run pytest && uv run lint-imports
cd src/frontend && npm run check
```

## Repository layout

```
docs/            architecture, status, screenshots
src/backend/     FastAPI app, modules, worker, Telegram bot
src/frontend/    React app
src/evals/       synthetic dataset generator and datasets
src/deploy/      Docker Compose (dev and prod), Caddyfile
```
