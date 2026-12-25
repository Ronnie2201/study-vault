# StudyVault — Developer README

This document explains how StudyVault is built, why the main technologies were
chosen, how to work on the code, and what remains before a public production
launch.
> **Status:** The repository contains a locally runnable full-stack MVP. It is
> not yet a production deployment. The local Compose stack, optional S3
> integration, Sentry hook, Prometheus metrics, and CI checks are present.
> Terraform for AWS compute/database resources and a deployment pipeline are
> not present; no cloud resources have been provisioned.

## Product scope

StudyVault organizes student knowledge by subject. Users can register, sign in,
edit their study profile, manage their own subjects, create Markdown notes,
record deadlines, upload private subject files, read shared and private PDFs,
and see dashboard summaries.

### Implemented capabilities

- Account registration and password login with short-lived bearer JWTs and
  revocable, database-backed refresh sessions
- Email-based password reset using expiring, one-time hashed tokens and SMTP
  delivery; completing a reset revokes all refresh sessions
- Multiple fields of study, study level/year, institution, and interests stored
  in the user's profile and editable after registration
- A field-tagged starter course catalog with personalized ranking and
  duplicate-safe add-to-subjects actions
- User-scoped subject, note, deadline, and attachment access
- Create/read/update/delete for subjects, notes, and deadlines
- Profile display-name update
- Dashboard subject/note/deadline counts and the next five incomplete deadlines
- PostgreSQL full-text search across note title and content; SQLite substring
  matching for tests
- Paginated subject, note, and deadline lists
- Markdown rendering with GitHub-Flavored Markdown support in the web app
- File upload, listing, authenticated download, and deletion
- A read-only shared PDF library, per-user subject linking, and filename-based
  subject suggestions, SHA-256 duplicate collapse, and one-click bulk linking
- Private PDF inbox uploads with account-scoped hash deduplication and
  filename/course-code/first-pages subject classification
- In-app PDF.js page rendering with source-linked notes, including responsive
  reader-and-notes layout on mobile, page input/keyboard navigation, and
  per-user persisted reading progress
- Page-referenced PDF notes that reopen their source document at the noted page
- PWA manifest and mobile PDF Share Target, with short-lived staged files and
  authenticated import into the private inbox
- Windows watch-folder uploader for private PDFs, using the existing login and
  refresh-session endpoints without persisting credentials
- Local file storage by default; optional S3 object storage using the AWS SDK
- Alembic migrations, API health endpoint, Prometheus metrics, optional Sentry
- Docker Compose local environment and GitHub Actions CI

### Not implemented yet

- Terraform or another IaC module to provision EC2/ECS, RDS, and S3
- Cloud deployment/release workflow, domain, TLS, or managed secrets
- Email verification, account deletion, or login and password-reset rate limiting
- An administrator-managed or user-submitted course catalog; the current
  curated catalog is maintained in code and contains course suggestions, not
  study notes
- Rich-text WYSIWYG editor (notes are Markdown text with rendered preview)
- AI summaries, question answering, and LLM classification
- Automated cleanup of stored file objects when deleting a whole subject
- Upload content sniffing, malware scanning, or S3 lifecycle/retention policies
- Browser end-to-end tests and production PostgreSQL/S3 integration tests

## Technology choices and purpose

| Technology                  | Use in StudyVault                        | Why it fits                                                                                                                 |
| --------------------------- | ---------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Python 3.11+                | Backend language                         | Builds on existing Python knowledge and has a broad web ecosystem.                                                          |
| FastAPI                     | REST API and OpenAPI docs                | Typed request/response validation, async-capable routing, and generated API documentation.                                  |
| PostgreSQL 16               | Production-oriented relational database  | Foreign keys and transactions fit users, subjects, notes, deadlines, and attachments; PostgreSQL provides full-text search. |
| SQLAlchemy 2                | ORM and data access                      | Maps relational models and keeps database operations in Python while retaining SQL control.                                 |
| Alembic                     | Schema migrations                        | Tracks database changes as versioned code; containers apply migrations before starting the API.                             |
| Pydantic                    | Request/response validation and settings | Validates API payloads and environment configuration.                                                                       |
| JWT + bcrypt + refresh sessions | Authentication                       | Short-lived signed bearer tokens identify users; opaque refresh sessions are stored as hashes in PostgreSQL and sent only in HttpOnly cookies. |
| Next.js App Router          | Web application                          | React routing and production build support in the selected frontend ecosystem.                                              |
| TypeScript                  | Frontend types                           | Makes API response and form data shapes explicit at compile time.                                                           |
| Tailwind CSS                | Responsive styling                       | Provides utility classes for consistent layouts without a large bespoke CSS framework.                                      |
| TanStack Query              | Server-state caching                     | Fetches and caches API data, exposes loading/error states, and invalidates stale data after mutations.                      |
| React Markdown + remark-gfm | Note rendering                           | Shows Markdown and common GitHub-Flavored Markdown without enabling raw HTML rendering.                                     |
| react-pdf / PDF.js          | In-app PDF rendering                    | Renders pages into the app rather than relying on inconsistent mobile browser PDF viewers.                                  |
| Docker Compose              | Local services                           | Starts PostgreSQL, API, web client, and optional observability tools consistently.                                          |
| GitHub Actions              | Continuous integration                   | Runs backend tests/lint/migrations and frontend lint/type/build/audit on pushes and pull requests.                          |
| Prometheus + Grafana        | Local metrics and dashboards             | Makes API request metrics inspectable locally; compose them with the `observability` profile.                               |
| Sentry SDK                  | Optional exception/performance reporting | Initializes only when `SENTRY_DSN` is configured and disables default PII collection.                                       |
| boto3 / S3                  | Optional object storage                  | Allows attachments to live in S3 when a bucket and AWS credentials are configured.                                          |

### Password reset email configuration

Password reset links are sent by the backend through SMTP. Set these variables
in the backend environment (or the root `.env` used by Docker Compose):

| Variable | Purpose | Local default |
| --- | --- | --- |
| `FRONTEND_URL` | Public origin used to build reset links | `http://localhost:3000` |
| `PASSWORD_RESET_TOKEN_EXPIRE_MINUTES` | Reset-link validity (1-1440 minutes) | `30` |
| `SMTP_HOST` | SMTP server hostname | unset |
| `SMTP_PORT` | SMTP server port; the app uses STARTTLS | `587` |
| `SMTP_USERNAME` | SMTP authentication username | unset |
| `SMTP_PASSWORD` | SMTP authentication password/API key | unset |
| `SMTP_FROM_EMAIL` | Verified sender address | unset |

For a local end-to-end test, configure a real SMTP sandbox/provider and use
`FRONTEND_URL=http://localhost:3000`. In production, set `FRONTEND_URL` to the
deployed HTTPS frontend URL and add the SMTP values as private backend hosting
environment variables; never commit SMTP credentials. Without complete SMTP
configuration, the request endpoint returns `503` and no reset email is sent.

## Architecture and repository map

```text
backend/
  app/
    main.py                 FastAPI application factory, CORS, metrics, routers
    config.py               Environment-backed settings
    database.py             SQLAlchemy engine, session dependency, model base
    deps.py                 Bearer-token authentication dependency
    security.py             bcrypt and JWT helpers
    models/                 User, Subject, Note, Deadline, Attachment, library/private PDFs
    routers/                Auth, subjects, notes, deadlines, search, dashboard,
                            recommendations, attachments, shared/private PDFs, health
    schemas.py              Pydantic request and response models
    course_catalog.py       Supported fields and tagged course suggestions
    pagination.py           Page/page-size handling and response construction
    storage.py              Local filesystem or S3 object storage
    migrations/             Alembic environment and schema revisions
  tests/                    Async HTTP tests using an in-memory SQLite database
frontend/
  src/app/                  App Router pages for auth, dashboard, subject details
  src/components/           Auth/data providers, protected shell, PDF reader
  src/lib/api.ts            Typed API client and endpoint functions
  src/lib/auth.tsx          Browser token state
monitoring/
  prometheus.yml            Scrape config for the API /metrics endpoint
  grafana/                  Provisioned Prometheus datasource
docker-compose.yml          Local PostgreSQL/API/web/optional monitoring services
tools/watch_studyvault_pdfs.py   Optional local folder watcher for private PDFs
.github/workflows/ci.yml   Backend/frontend CI
```

### Data model

- **User** owns many subjects.
- **Subject** belongs to a user and owns notes, deadlines, and attachment
  metadata. Deleting a subject cascades its relational records.
- **Note** stores title, Markdown content, and created/updated timestamps.
- **LibraryPDF** indexes a shared file from `ALLSUBJECTS`; a many-to-many table
  links it to user-owned subjects. Shared file bytes remain in the read-only
  library directory. SHA-256 indexing collapses identical files while keeping
  their subject links, source notes, and per-user reading progress.
- **PersonalPDF** stores one user's private file metadata, hash, optional
  assigned/suggested subject, and classification result. File bytes use the
  configured local/S3 storage backend.
- **Note** can optionally reference one shared or personal PDF. The API checks
  that the shared PDF is linked to the note's subject or that the private PDF
  belongs to the same user and subject. A nullable page reference lets a
  subject note jump back to its source page.
- **PDFReadingProgress** stores each user's last page for a shared or private
  PDF; private PDF progress is ownership-checked.
- **Deadline** stores title, due timestamp, type, and completion state.
- **Attachment** stores the original filename, MIME type, byte size, and a
  generated storage key. The actual bytes live on disk or in S3, not in the DB.

Foreign keys use cascade or set-null behavior according to ownership/source
semantics. Deleting a subject cascades its notes, deadlines, and attachment
metadata, but does not remove corresponding attachment bytes from disk/S3; add
reliable cleanup (ideally an outbox/job or retryable lifecycle process) before
production.

## API surface

The base API prefix is `/api/v1`. Protected endpoints use
`Authorization: Bearer <access_token>`.

| Method                   | Path                                    | Purpose                                                                    |
| ------------------------ | --------------------------------------- | -------------------------------------------------------------------------- |
| `POST`                   | `/auth/register`                        | Register with email, full name, and password; returns token and user.      |
| `POST`                   | `/auth/login`                           | OAuth2 form login (`username` is the email); returns token/user and sets the refresh cookie. |
| `POST`                   | `/auth/refresh`                         | Use a valid refresh cookie to renew the access token.                    |
| `POST`                   | `/auth/logout`                          | Revoke the current refresh session and clear its cookie.                  |
| `GET`                    | `/auth/me`                              | Read the signed-in user's profile.                                         |
| `PATCH`                  | `/auth/me`                              | Update the name and study-profile preferences.                             |
| `GET`                    | `/recommendations/fields`               | List supported study fields for signup and profile forms.                 |
| `GET`                    | `/recommendations/courses`               | Rank catalog courses using the signed-in user's profile.                  |
| `POST`                   | `/recommendations/courses/{slug}/add`    | Add a recommended course to subjects; safe to repeat.                     |
| `GET`, `POST`            | `/subjects/`                            | List the current user's paginated subjects or create one.                  |
| `GET`, `PATCH`, `DELETE` | `/subjects/{subject_id}`                | Read, update, or delete an owned subject.                                  |
| `GET`, `POST`            | `/subjects/{subject_id}/notes`          | List or create notes in an owned subject.                                  |
| `GET`, `PATCH`, `DELETE` | `/notes/{note_id}`                      | Read, update, or delete an owned note.                                     |
| `GET`, `POST`            | `/subjects/{subject_id}/deadlines`      | List or create deadlines in an owned subject.                              |
| `GET`, `PATCH`, `DELETE` | `/deadlines/{deadline_id}`              | Read, update, or delete an owned deadline.                                 |
| `GET`                    | `/dashboard/summary`                    | Counts and up to five future, incomplete deadlines.                        |
| `GET`                    | `/search/notes?q=...`                   | Search note title/content; paginated.                                      |
| `GET`, `POST`            | `/subjects/{subject_id}/attachments`    | List or upload a subject attachment (`multipart/form-data`, field `file`). |
| `GET`                    | `/attachments/{attachment_id}/download` | Authenticated file download.                                               |
| `DELETE`                 | `/attachments/{attachment_id}`          | Remove an attachment record and its stored object.                         |
| `GET`                    | `/library/pdfs`                         | Scan the shared PDF directory and return filenames matched to this user's subjects. |
| `GET`                    | `/library/pdfs/{pdf_id}`                | Serve an indexed shared PDF inline to a signed-in user.                    |
| `GET`, `PUT`              | `/library/pdfs/{pdf_id}/progress`       | Read or save the current user's last page.                                 |
| `POST`                   | `/library/link-matched`                 | Link all shared PDFs to subjects matched by their filenames.               |
| `GET`                    | `/library/subjects/{subject_id}/pdfs`   | List shared PDFs linked to or suggested for an owned subject.              |
| `POST`, `DELETE`         | `/library/subjects/{subject_id}/pdfs/{pdf_id}` | Link or unlink a shared PDF from an owned subject.                     |
| `POST`, `GET`            | `/personal-pdfs/inbox`                  | Upload a private PDF or list unmatched private PDFs.                        |
| `GET`                    | `/personal-pdfs/{pdf_id}/content`       | Serve a private PDF inline after checking ownership.                        |
| `GET`, `PUT`              | `/personal-pdfs/{pdf_id}/progress`      | Read or save last page after checking PDF ownership.                       |
| `POST`                   | `/personal-pdfs/{pdf_id}/assign/{subject_id}` | Assign a private PDF to one of the user's subjects.                   |
| `GET`                    | `/subjects/{subject_id}/personal-pdfs`  | List private PDFs assigned to an owned subject.                             |
| `DELETE`                 | `/personal-pdfs/{pdf_id}`               | Delete a private PDF and its stored object.                                 |
| `GET`                    | `/health`                               | Database-aware health response (`503` if the DB is unavailable).           |
| `GET`                    | `/metrics`                              | Prometheus-format API metrics.                                             |

Subject, note, and deadline lists use `page` (default `1`) and `page_size`
(default `20`, capped at `100`). Unsupported file extensions or declared MIME
types return `415`; oversized files return `413`; the default max is 20 MiB.

## Local development

### Preferred: Docker Compose

From the repository root:

```powershell
Copy-Item .env.example .env
# Edit .env: replace the sample SECRET_KEY and database password.
docker compose up --build
```

Compose starts PostgreSQL, applies `alembic upgrade head`, starts FastAPI, then
starts the Next.js web service. Local endpoints are listed in the top-level
[README](../README.md). The `postgres_data` and `uploads_data` volumes survive
`docker compose down`; `docker compose down -v` deletes them.

Optional Prometheus/Grafana:

```powershell
docker compose --profile observability up --build
```

### Run backend/frontend separately

Use PostgreSQL locally and set a host-resolvable `DATABASE_URL`. The `.env`
sample is aimed at Compose (`db` is the service hostname); from the host, use
`localhost` instead.

```powershell
cd backend
python -m pip install -r requirements.txt
$env:DATABASE_URL = "postgresql://studyuser:<password>@localhost:5432/studyvault"
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

In another terminal, with Node.js 20.9+:

```powershell
cd frontend
Copy-Item .env.local.example .env.local
npm ci
npm run dev
```

The web API URL is `NEXT_PUBLIC_API_URL` in `frontend/.env.local`; it defaults
to `http://localhost:8000/api/v1`.

### Environment configuration

| Variable                      | Meaning                                 | Current default/notes                                                              |
| ----------------------------- | --------------------------------------- | ---------------------------------------------------------------------------------- |
| `DATABASE_URL`                | SQLAlchemy PostgreSQL connection URL    | Compose uses service host `db`; local host execution should use `localhost`.       |
| `SECRET_KEY`                  | HMAC signing key for JWTs               | Code has a development-only fallback. Always replace it outside local development. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Bearer-token lifetime                   | 30 minutes.                                                                        |
| `REFRESH_TOKEN_EXPIRE_DAYS`   | Maximum browser-session lifetime       | 30 days; sign in again after expiry.                                               |
| `REFRESH_COOKIE_SECURE`       | Require HTTPS for refresh cookie        | `false` locally; set `true` behind HTTPS in production.                            |
| `CORS_ORIGINS`                | Comma-separated allowed browser origins | `http://localhost:3000` locally. Set exact production origins.                     |
| `UPLOADS_DIRECTORY`           | Local attachment directory              | `uploads` in a direct run; `/app/uploads` in Compose.                              |
| `SHARED_PDFS_DIRECTORY`       | Read-only shared PDF library            | Defaults to repository `ALLSUBJECTS`; Compose mounts it at `/app/shared_pdfs`.    |
| `MAX_UPLOAD_SIZE_BYTES`       | API upload size limit                   | 20 MiB.                                                                            |
| `S3_BUCKET_NAME`              | Enables S3 storage when non-empty       | Omit for local filesystem storage.                                                 |
| `S3_ENDPOINT_URL`              | S3-compatible endpoint                  | Set to the Cloudflare R2 account endpoint when using R2.                           |
| `AWS_ACCESS_KEY_ID`            | S3-compatible access key                 | Keep secret; use an R2 token scoped to the bucket.                                |
| `AWS_SECRET_ACCESS_KEY`        | S3-compatible secret key                 | Keep secret; never expose it to the frontend.                                     |
| `AWS_REGION`                   | S3 region                               | `auto` for Cloudflare R2.                                                         |
| `SENTRY_DSN`                  | Enables Sentry SDK if set               | Optional. Do not commit a real DSN if it is treated as a secret.                   |
| `SENTRY_TRACES_SAMPLE_RATE`   | Sentry transaction sampling             | `0.1` by default.                                                                  |
| `GRAFANA_ADMIN_PASSWORD`      | Local Grafana admin password            | Change before sharing the monitoring service.                                      |

Pydantic Settings reads environment variables and `.env`. In Compose, the
project-root `.env` is also used for Compose interpolation. Access tokens are
kept in browser local storage and expire after 30 minutes. Refresh tokens are
opaque, stored only as hashes in `auth_sessions`, and sent in an HttpOnly,
SameSite=Lax cookie; the frontend renews access tokens after an authorization
failure and retries the request once. Sign out revokes the server-side session.
For production, use HTTPS and set `REFRESH_COOKIE_SECURE=true`.

### Render deployment

Deploy the API and Next.js frontend as separate Docker web services. For the
API, use `backend` as the root directory, `Dockerfile` as the Dockerfile, and
`/api/v1/health` as the health-check path. The image runs Alembic migrations
before starting Uvicorn and binds to Render's `PORT`.

Set these API service variables in Render:

- `DATABASE_URL`: the Supabase transaction-pooler URL using port `6543`;
  percent-encode reserved password characters (for example, `$` as `%24`).
- `SECRET_KEY`: generate a strong value in Render; do not use the development
  fallback or commit this value.
- `S3_BUCKET_NAME`, `S3_ENDPOINT_URL`, `AWS_ACCESS_KEY_ID`,
  `AWS_SECRET_ACCESS_KEY`, and `AWS_REGION=auto` for Cloudflare R2.
- `CORS_ORIGINS`: the exact HTTPS origin of the frontend service.
- `REFRESH_COOKIE_SECURE=true`.

For the frontend service, use `frontend` as the root directory and
`Dockerfile` as the Dockerfile. Set `NEXT_PUBLIC_API_URL` to the API's public
HTTPS URL ending in `/api/v1`; Next.js embeds this value during the Docker
build, so redeploy the frontend after changing it.

StudyVault currently uses its own JWT/refresh-session authentication; the
Supabase Auth API keys are not used. Do not expose a Supabase secret key to the
frontend. R2 access is server-to-server through the API, so browser CORS rules
on the R2 bucket are not needed for current upload/download flows.

The backend Docker build context does not include the repository-level
`ALLSUBJECTS` folder. Personal uploads work through R2, but the shared PDF
library will need a separate deployment strategy before it is available on
Render.

### Shared PDF library

Compose bind-mounts `./ALLSUBJECTS` to `/app/shared_pdfs` as read-only. The API
scans this directory when listing PDFs, so adding a file and refreshing the
library does not require rebuilding the image. The index is derived from the
current filenames, relative subfolder names, and SHA-256 checksums. Byte-identical
files appear once even if their filenames differ. Subject matching is exact after
normalizing case, punctuation, and common course-number suffixes. The curated
course catalog is also used to infer study-field matches. The API returns a
stable opaque ID rather than a filesystem path and only serves PDFs found under
the configured root. This is a shared library available to all signed-in users, not a replacement
for private uploads. Subject linking is stored in PostgreSQL, while match
suggestions are recalculated from relative filenames. A single bulk-link API
action applies all current filename matches for the signed-in user's subjects.
Removing a shared file
from the folder removes its index/links on the next scan; source-linked notes
remain but lose the PDF reference. Do not place material in the folder unless
you are authorized to share it.

### Private PDF inbox and watch folder

The inbox stores each file under the signed-in user's ownership. Uploads are
deduplicated by SHA-256 per account. Matching prioritizes exact filename
course-code/subject-name matches, then extracts at most the first two pages
with `pypdf`; a confidence of at least `0.9` auto-assigns the PDF, while
ambiguous/lower-confidence documents remain unassigned with a suggested subject.
This is local heuristic matching, not an LLM classifier. PDF text extraction
may fail for encrypted or image-only PDFs; those remain in the inbox for manual
assignment.

`tools/watch_studyvault_pdfs.py` uses only Python's standard library. It prompts
for credentials, keeps the refresh cookie in memory, watches PDFs directly in
`Documents/StudyVault/Incoming`, and moves a successful upload into the
`Uploaded` subfolder. It should run on a trusted machine only. Phone uploads
are supported by the in-app file picker; PWA share-target support requires
HTTPS and an installed PWA. The share target accepts one PDF (maximum 20 MiB),
stages it under a random 256-bit token for up to 10 minutes, and only imports
it into the private inbox after the signed-in client claims it. The web
container's temporary staging directory is ephemeral; expired files are
removed on later share requests. Local HTTP on a phone/LAN is not a secure
context, so share-sheet installation should be tested after HTTPS is configured.
The frontend and API must both use HTTPS; set `NEXT_PUBLIC_API_URL` to the
HTTPS API origin, allow the frontend's exact HTTPS origin in `CORS_ORIGINS`,
and set `REFRESH_COOKIE_SECURE=true`.

## Database changes

The migration chain starts with the initial users/subjects/notes/deadlines
schema, adds attachments and a PostgreSQL GIN expression index for full-text
note search, adds revocable refresh-session storage and study-profile fields,
then adds shared/private PDF records, PDF reading progress, SHA-256 shared-file
indexing, and optional source/page references on notes.
Existing users keep their data; their study fields start empty unless already
set.

```powershell
cd backend
python -m alembic upgrade head
python -m alembic current
```

For a schema change, update the SQLAlchemy model and add/review a migration:

```powershell
python -m alembic revision --autogenerate -m "describe the schema change"
```

Autogenerated migrations are drafts: review their SQL, constraints, indexes,
and downgrade behavior before merging. Back up production data before applying
migrations. Do not use `create_all()` as a production migration strategy.

## Search and file storage details

- PostgreSQL search uses English `to_tsvector`/`plainto_tsquery` and ranks
  results; a GIN index is added by Alembic. The SQLite test fallback uses
  case-insensitive substring matching and does not test PostgreSQL ranking.
- Uploads are restricted by extension plus the browser/client-declared MIME
  type and byte limit. These checks are not content sniffing or malware
  scanning.
- Local storage writes under `UPLOADS_DIRECTORY` using random storage keys.
- S3 storage uses `boto3` and the default AWS credential chain. In production,
  prefer an instance/task IAM role over static access keys. The code does not
  create or secure the bucket; configure block-public-access, encryption,
  lifecycle, versioning, and least-privilege IAM separately.

## Quality checks and CI

Backend:

```powershell
cd backend
python -m pytest -q
ruff check .
python -m alembic upgrade head --sql
```

Frontend:

```powershell
cd frontend
npm ci
npm run lint
npm run typecheck
npm run build
npm audit --omit=dev --audit-level=moderate
```

GitHub Actions runs backend tests and Ruff, applies migrations against a
PostgreSQL service, then installs the frontend from its lockfile and runs lint,
typecheck, production build, and production-dependency audit.

The API tests use in-memory SQLite and exercise route behavior, authorization,
validation, dashboard/search, and local file handling. They now cover shared
PDF suggestions/linking and private PDF matching, deduplication, source-note
ownership, and user isolation. Keep adding tests for PostgreSQL-only search,
S3 behavior, failure/retry paths, and browser workflows as those features move
toward production.

## Production-readiness plan

Do not expose the current Compose setup directly to the public internet. It is
a development stack: the API container mounts source code and runs Uvicorn with
`--reload`, default settings are development-oriented, storage cleanup is
incomplete, and no cloud deployment automation exists.

### 1. Decide and provision infrastructure

Before creating AWS resources, choose the region, domain, hosting model (EC2 or
ECS), expected traffic, data-retention requirements, and a monthly budget. Add
AWS billing alerts/budgets first. “Free tier” eligibility depends on account
age, region, and current AWS terms; RDS, storage, networking, logs, and data
transfer can still incur charges.

Terraform for EC2/ECS and RDS is **not in this repository yet**. Do not run
`terraform apply` expecting this project to provision production resources.
Implement and review IaC that creates, at minimum:

- Private networking for PostgreSQL, with inbound DB access only from the app
- RDS PostgreSQL with encryption, automated backups, retention, and restore plan
- Private S3 bucket with public access blocked, encryption, lifecycle/retention,
  and a narrow app IAM role
- App compute (EC2 or ECS), IAM role, health checks, and secure secrets delivery
- HTTPS termination (ALB/ACM or an equivalent), DNS, and restricted security
  groups
- Encrypted/locked Terraform state with access control and state backups

Do not place database passwords or signing keys in source, user data, container
images, or an unprotected Terraform state file. Use Secrets Manager/SSM or an
equivalent and workload identity.

### 2. Harden authentication and application boundaries

- Replace the development signing key with a randomly generated secret stored
  in a secrets manager; rotate it using a planned token invalidation strategy.
- Consider moving access tokens out of JavaScript-readable local storage into
  a backend-for-frontend or carefully designed cookie flow; the current
  short-lived access token is still exposed to same-origin script compromise.
  Add CSRF protection if changing to cookie-authenticated API requests.
- Add email verification; rate-limit registration, login, and password-reset
  requests, add abuse monitoring, and define account deletion/export behavior.
- Require HTTPS, set exact `CORS_ORIGINS`, add security headers/CSP, and put
  request/body limits and rate limits at the edge and API.
- Decide how health and metrics endpoints are protected or network-restricted.

### 3. Harden database and attachment handling

- Use private RDS networking, TLS-verified DB connections, least privilege, and
  a documented backup-and-restore drill. Monitor connection-pool capacity.
- Keep S3 private and use IAM roles. Add file signature/content validation,
  malware scanning, and upload limits at the reverse proxy as well as the API.
- Implement retryable cleanup for stored objects on subject/account deletion.
  Test failed uploads, failed DB commits, failed S3 operations, and cleanup
  retries.
- Test migrations on a production-like PostgreSQL version and data volume.
  Apply reviewed migrations as a release step with a backup and rollback plan.

### 4. Complete delivery and operations

- Add a staging deployment and GitHub Actions release workflow using AWS OIDC
  rather than long-lived AWS keys. Require approval for production.
- Build immutable tagged images, run migrations as a controlled one-off task,
  wait for health checks, run smoke tests, and retain a rollback image.
- Configure Sentry DSN/environment/release, secure Prometheus/Grafana access,
  alerts for errors/latency/database/disk/storage, and log retention.
- Add Playwright or equivalent end-to-end coverage for registration, login,
  subject/note/deadline CRUD, search, upload/download/delete, and mobile layouts.
- Perform dependency/container scans, accessibility review, load testing, and
  a privacy/security review before onboarding real users.
- Write incident, backup restoration, key rotation, and data deletion runbooks.

### Suggested next development sequence

1. Finish manual MVP acceptance: upload/download/delete each supported type,
   reject a too-large file, verify one user cannot see another user's data, and
   test sign-out/sign-in.
2. Add the missing attachment cleanup and PostgreSQL/S3 integration tests.
3. Choose AWS region, budget, domain, and EC2-vs-ECS; then implement and review
   Terraform before applying any infrastructure.
4. Add HTTPS, managed secrets, private database networking, auth hardening, and
   production deployment workflow.
5. Complete staging smoke tests, monitoring alerts, backup restore, and
   security sign-off before calling the app production-ready.

## Known production gaps

- No Terraform, EC2/ECS/RDS provisioning, deployment workflow, domain, or TLS
  configuration.
- The default JWT key and local Grafana password are development fallbacks.
- The short-lived access token is in local storage; refresh sessions are
  revocable and stored as hashes, but the access-token storage remains exposed
  to same-origin script compromise.
- No email verification, authentication rate limiting, or account deletion.
- Upload validation trusts declared MIME plus extension and has no malware scan.
- Deleting a whole subject can leave orphaned bytes in local/S3 storage.
- No automated PostgreSQL full-text, real S3, browser E2E, load, or recovery
  tests yet.
- Compose exposes development services and uses source mounts/reload; it must
  not be treated as the production deployment.
