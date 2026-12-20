# CareerPilot

A backend API for running a job search from start to finish: collecting jobs, scoring how well
they fit, tracking applications and preparing for interviews. A person stays in charge of every
step. CareerPilot drafts and recommends, but it never applies to a job or sends anything on
someone's behalf.

> **Status:** the backend API is complete for the scope in [docs/STATUS.md](docs/STATUS.md). The web
> frontend and the browser extension are **not built yet**, so today you use it through the HTTP
> API and its interactive docs at `/docs`.

## Problem

A serious job search spreads across dozens of careers pages, several resume versions, a
spreadsheet of applications, and notes about contacts and interviews. The same job appears on
several sites, listings close without notice, and it's hard to tell which resume or which source
is actually working. CareerPilot keeps all of this in one model:

- Jobs from many sources, with duplicates merged.
- Clear, explainable reasons why a job fits.
- An application history you can analyse.

## Features

**Collecting jobs**
- Adapters for the public job APIs of **Greenhouse, Lever, Ashby and SmartRecruiters**. Any other
  job URL can be pasted; it is fetched politely (`robots.txt` respected, timeouts) and read from
  its JSON-LD structured data.
- **Deduplication** by canonical URL, plus a content hash of the normalized title, company
  (legal suffixes such as Inc or Pvt removed) and location.
- **Leads**: discovery sources (RSS/Atom feeds, and Google Programmable Search behind a feature
  flag with a daily quota and a 24-hour cache) produce leads that move through
  `New → Queued → Captured → Dismissed`.
- **Lifecycle re-checks** on a schedule mark jobs that have closed. Closed jobs are never
  recommended.
- A **bookmarklet** sends the job you're viewing to CareerPilot.

**Matching and ranking**
- **Deterministic match scoring** across skills, experience, education, location, salary, domain
  and notice period, with a reason for each part of the score. No model is involved.
- **Deal-breakers** exclude a job outright.
- **Personalized ranking** nudges the base score toward jobs like the ones where your
  applications got a response (screening, interview, offer). The boost is capped, each
  adjustment is shown, and it can be reset.

**Applications and analytics**
- An **event-sourced application tracker**: each status change is an immutable event, and the
  current state is derived from those events.
- **Funnel and rate analytics** by source, company, role, location, resume version or month, with
  a rejection-reason breakdown and A/B comparison of resume versions. A minimum sample size
  avoids misleading rates.
- **Follow-ups** with snooze and mark-done, a **notification center**, scheduled **alert digests**
  that don't send duplicates, and email delivery through a console or SMTP provider.

**Resumes and writing**
- Resume upload, parsing, versioning, and ATS-safe export to PDF and DOCX.
- An **ATS analyzer** that scores a resume out of 100 against a job and runs a parse test; reports
  are saved as snapshots.
- **Resume tailoring and cover letters** grounded in facts from the resume. You see a diff and
  accept or reject each claim before anything is applied.
- Interview kits, practice feedback against a rubric, a STAR story bank, a contacts CRM, and
  outreach and referral drafts.

**Platform**
- JWT access and refresh tokens, with **Argon2** password hashing.
- **Per-user data isolation**: every user-owned repository filters by `user_id`.
- **Envelope encryption** of personal text such as resumes, contacts and drafts. Each user has their
  own data key, which is wrapped by a master key.
- One **LLM gateway** for every model call, handling retries with backoff, validation of
  structured output with a repair pass, and usage logging. A `mock` provider lets it run and be
  tested without an API key.
- The app refuses to start outside `local`/`test` while the development JWT secret or master key
  is still set.

## Tech stack

| Area | Choice |
|---|---|
| API | Python 3.11+, FastAPI, Pydantic v2 |
| Database | PostgreSQL 16 (pgvector image), SQLAlchemy 2, Alembic |
| Background jobs | Celery worker and Celery beat on Redis |
| Storage | S3-compatible object storage through boto3 (`adobe/s3mock` locally) |
| Documents | pdfplumber, python-docx, ReportLab |
| AI | Provider-agnostic gateway: OpenAI, or a mock provider for development and tests |
| Quality | pytest (316 tests), Ruff, mypy, pip-audit, gitleaks in GitHub Actions |

## Architecture

```mermaid
flowchart LR
    Client["HTTP client / bookmarklet"] --> API["FastAPI<br/>app/api/v1"]
    API --> Services["Services<br/>matching, tracking, analytics, writing"]
    Services --> Repos["Repositories<br/>(scoped by user_id)"]
    Repos --> PG[("PostgreSQL")]
    Services --> S3[("S3 storage<br/>resume files")]
    Services --> GW["LLM gateway"] --> LLM["OpenAI / mock"]
    Services --> Adapters["Job source adapters<br/>Greenhouse, Lever, Ashby,<br/>SmartRecruiters, URL, RSS"]
    Beat["Celery beat"] --> Redis[("Redis")] --> Worker["Celery worker"]
    Worker --> Services
```

Celery beat schedules five recurring tasks: job lifecycle re-checks, alert digests, lead
discovery, notification refresh, and notification email delivery.

The routes are thin. Business logic lives in `services/`, and all data access goes through
`repositories/`. That is where per-user scoping is enforced. The full design, including the ER
diagram and the decisions behind it, is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Folder structure

```text
careerpilot/
├── backend/
│   ├── app/
│   │   ├── api/v1/          28 route modules (auth, jobs, matches, applications, analytics, ...)
│   │   ├── services/        business logic
│   │   ├── repositories/    data access, scoped by user_id
│   │   ├── models/          SQLAlchemy models (32 tables)
│   │   ├── schemas/         request and response models
│   │   ├── adapters/        job source adapters, robots.txt handling, JSON-LD parsing
│   │   ├── gateway/         LLM gateway and providers
│   │   ├── email/           email providers (console, SMTP)
│   │   ├── integrations/    inbox and calendar providers
│   │   ├── workers/         Celery app and scheduled tasks
│   │   └── core/            config, security, encryption, storage, logging
│   ├── alembic/             migrations
│   ├── tests/
│   ├── Dockerfile
│   └── pyproject.toml
├── infra/docker-compose.yml PostgreSQL, Redis and S3 mock for local development
└── docs/                    ARCHITECTURE.md, STATUS.md, data retention and processing notes
```

## Database design

The main entities. The full ER diagram is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#c-er-diagram-mermaid).

```mermaid
erDiagram
    users ||--o{ resume_versions : owns
    users ||--o{ applications : tracks
    users ||--o{ matches : has
    companies ||--o{ jobs : posts
    jobs ||--o{ job_sources : "found at"
    jobs ||--o| job_analysis : "analyzed as"
    jobs ||--o{ matches : "scored in"
    jobs ||--o{ applications : "applied via"
    applications ||--o{ application_events : "history"
    discovery_sources ||--o{ leads : produces
    users ||--o{ contacts : knows
```

## API

The full, interactive reference is at `http://localhost:8000/docs` while the API is running.
Everything is under `/api/v1` and needs a bearer token, except health checks and registration and
login.

| Area | Main endpoints |
|---|---|
| System | `GET /health`, `GET /ready` |
| Auth | `POST /auth/register`, `/auth/login`, `/auth/refresh`, `GET /auth/me` |
| Profile | `GET/PUT /profile`, `/career-goals`, `/deal-breakers` |
| Resumes | `POST/GET /resumes`, `GET /resumes/{id}/export?format=pdf\|docx`, `POST /resumes/{id}/tailor`, `/resumes/{id}/ats-report` |
| Jobs | `POST /jobs` (paste a URL), `POST /jobs/capture`, `GET /jobs`, `POST /jobs/{id}/refresh`, `/analyze`, `/match` |
| Discovery | `POST/GET /discovery-sources`, `POST /discovery-sources/{id}/run`, `GET /leads`, `POST /leads/{id}/capture`, `/dismiss` |
| Matching | `GET /matches`, `POST /matches/recompute`, `GET /ranking`, `POST /ranking/reset` |
| Applications | `POST/GET /applications`, `POST/GET /applications/{id}/events` |
| Analytics | `GET /analytics/funnel`, `/rates`, `/rejections`, `/rejection-reasons`, `/ab-test` |
| Writing | `/cover-letters`, `/tailor-runs`, `/outreach-drafts` (each with decisions and apply steps) |
| Interview | `/interview-kits`, `/practice-sessions`, `/star-stories` |
| Planning | `GET /skill-gap`, `/learning-roadmap`, `/daily-plan`, `/weekly-review`, `/command-center` |
| CRM and alerts | `/contacts`, `/follow-ups`, `/alerts`, `/notifications`, `/integrations`, `/emails`, `/calendar-suggestions` |

## Running it locally

Requirements: Docker and Python 3.11+.

```bash
# 1. PostgreSQL, Redis and the S3 mock
docker compose -f infra/docker-compose.yml up -d

# 2. The API
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload      # http://localhost:8000/docs

# 3. Background jobs (optional, separate terminals)
celery -A app.workers.celery_app worker --loglevel=info
celery -A app.workers.celery_app beat --loglevel=info
```

`curl http://localhost:8000/health` returns `{"status":"ok"}`.

## Configuration

Settings are environment variables with the `CAREERPILOT_` prefix. They're read from
`backend/.env`, and [backend/.env.example](backend/.env.example) lists them all. The most
important ones:

| Variable | Purpose |
|---|---|
| `CAREERPILOT_ENVIRONMENT` | `local` / `test` allow the development secrets; anything else requires real ones |
| `CAREERPILOT_DATABASE_URL`, `CAREERPILOT_REDIS_URL` | PostgreSQL and Redis connections |
| `CAREERPILOT_JWT_SECRET_KEY`, `CAREERPILOT_MASTER_KEY` | Token signing key and encryption master key |
| `CAREERPILOT_S3_*` | Object storage for uploaded resumes |
| `CAREERPILOT_LLM_PROVIDER` | `mock` (no key needed) or `openai` with `CAREERPILOT_OPENAI_API_KEY` |
| `CAREERPILOT_EMAIL_PROVIDER` | `console` (logs only) or `smtp` |
| `CAREERPILOT_ENABLE_*` | Feature flags for URL ingestion, ATS adapters, RSS and Google discovery |

## Tests

```bash
cd backend
pytest                  # 316 tests; in-memory SQLite and the mock LLM, no Docker needed
ruff check . && ruff format --check .
mypy app
```

CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs lint, the format check, mypy, the
tests, `pip-audit` for vulnerable dependencies and `gitleaks` for committed secrets on every push.

## Future improvements

- A web frontend (Next.js) and a browser extension, both planned and not started.
- Semantic matching with embeddings in pgvector, deferred until the deterministic scorer has a
  labelled set to compare against.
- Read-only Gmail OAuth for the inbox integration, which is behind a flag that stays off until
  then.
- A legal review of the data retention and processing notes in `docs/`.
