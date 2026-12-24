# StudyVault

StudyVault is a personal study organizer: put each course in a subject, keep
Markdown notes and course files with it, and track assignments and exams from
one dashboard. Each account has its own data.

This guide is for students using the app. For the technology choices, code
structure, development commands, and production-readiness plan, see the
[Developer README](docs/DEVELOPER_README.md).

## Start the app

### Requirements

- Docker Desktop with Docker Compose v2, running
- Ports `3000`, `5432`, and `8000` available

### First start

From the repository root in PowerShell:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and replace the example `SECRET_KEY` and database password. A local
secret can be generated with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Keep the generated value private; do not paste it into source files or commit
`.env`. Then build and start the services:

```powershell
docker compose up --build
```

When the services are ready:

- **StudyVault:** <http://localhost:3000>
- **API documentation:** <http://localhost:8000/docs>
- **Health check:** <http://localhost:8000/api/v1/health>

The first start builds the web and API images, creates the PostgreSQL database,
and applies database migrations. Leave this terminal open to see service logs.
To stop the app, press `Ctrl+C`, then run `docker compose down`. This keeps your
database and uploaded files. **Do not use `docker compose down -v` unless you
intend to permanently delete those local volumes.**

### Optional monitoring

Prometheus and Grafana are available through the Compose profile:

```powershell
docker compose --profile observability up --build
```

Prometheus is at <http://localhost:9090>; Grafana is at
<http://localhost:3001>. The default Grafana password is for local development
only. Set `GRAFANA_ADMIN_PASSWORD` in `.env` before using the monitoring
services on a network accessible to anyone else.

## Create and use your study space

### 1. Register or sign in

Create an account from the registration page with your name, email, and
password. Choose one or more fields of study to personalize course suggestions.
You can optionally provide your study level, year, institution, and interests.
Passwords must be at least 8 characters and include at least one uppercase
letter and one number. After registration, you are signed in automatically.
Sign in later with the same email and password.

Use the optional **Show** button beside the password field to check what you
typed; select it again to hide the password.

Your browser keeps a short-lived sign-in token and uses a secure, HttpOnly
session cookie to renew it automatically. Refreshing the page or using the app
after the access token expires should not require signing in again. Sessions
expire after 30 days; use **Sign out** on shared computers to revoke the session.

### 2. Add a subject

From the dashboard, enter a subject name such as “Calculus II” and optionally a
course code, then select **Add subject**. Open the subject card to manage it.
You can edit the subject name and code or delete the subject.

Deleting a subject removes it and its associated notes, deadlines, and file
records from your account. The current local/S3 storage implementation does
not automatically purge every stored file when an entire subject is deleted;
see the developer guide's production checklist before storing sensitive files.

### 3. Write notes

Open a subject and use **Add a note**. Note content supports Markdown, for
example:

```markdown
# Integration by parts

The identity is **u dv = uv - v du**.

- Choose `u` and `dv`
- Differentiate `u` to get `du`
- Integrate `dv` to get `v`
```

Save the note to see the formatted version. Use **Edit** to change its title or
content and **Delete** to remove it. Notes are searchable across all of your
subjects from the dashboard.

### 4. Track deadlines

In a subject, enter a title, date/time, and type (assignment, exam, project, or
other), then add the deadline. Use its checkbox to mark it complete or reopen
it. The dashboard summarizes your counts and shows up to five upcoming,
incomplete deadlines.

The date/time is interpreted in your browser's local time and sent to the API
as an ISO timestamp.

### 5. Add course files

Under **Other files**, select a file to upload. Supported file extensions and
declared MIME types are PDF, DOCX, PPTX, PNG, JPEG, and WebP; the maximum size
is 20 MiB by default. Select **Read** to view it in the app: PDFs and images
open in a viewer, while Word documents and PowerPoint files show extracted text
(not their original formatting). Use **Download** to keep the original file or
**Delete** to remove it.

By default, Compose stores uploads in a persistent Docker volume. An AWS S3
bucket can be configured by setting `S3_BUCKET_NAME` and `AWS_REGION` and
providing AWS credentials through the AWS SDK credential chain. The bucket
should remain private; StudyVault does not make uploaded objects public.

### 6. Browse the shared PDF library

Choose **PDF library** in the side navigation to read shared course PDFs in the
app or download them. **My subjects** shows files matched from your subject
names; **My study fields** shows files whose titles match the course catalog;
**All PDFs** lets you browse and search the full collection.

The repository's `ALLSUBJECTS` folder is mounted read-only into the backend.
Adding a PDF there makes it available after refreshing the library; no rebuild
is needed. Include a course name in the filename or put the PDF in a
course-named subfolder for subject matching. Unmatched PDFs remain searchable
in **All PDFs**. Materials in this folder are shared with every signed-in
account, so only put files there that you are allowed to share. AI summaries
are not implemented yet.

On a subject page, **Course PDFs** lists filename matches as suggestions.
Choose **Link to subject** to save that relationship, or use **Link all matched**
in the library to confirm all filename matches in one action. A shared PDF can
be linked to more than one subject; use **Edit links** on a linked card to add
or remove relationships. Byte-identical shared files are collapsed to one
library entry when refreshed, regardless of filename suffixes such as `(1)`.

Linked shared PDFs and personal PDFs open in the in-app page reader, with a note
editor beside the pages on larger screens and below them on phones. Enter a page
number or use the left/right arrow keys to navigate. StudyVault remembers your
last page per account and PDF. Notes made in the reader are tagged with their
page; click a `p. 9` tag in the subject's notes to reopen that page.

### 7. Upload private PDFs from your phone or laptop

Use **PDF library → Upload a PDF** to add a document from the current device.
These uploads belong only to your account. The app suggests a subject from the
filename/course code first, then extracted text from the first two PDF pages;
uncertain matches stay in **Your PDF inbox** until you choose a subject. You
can also upload from a subject's **Personal PDFs** panel, which assigns the
file to that subject. Suggested subjects are preselected for one-tap
confirmation. A repeated upload of the same PDF to your account is
deduplicated by SHA-256 even when the filenames differ.

On Windows, the optional watch-folder script can send PDFs automatically from
your laptop to your private inbox. It uses only Python's standard library,
prompts for your password without saving it, and moves successful uploads into
an `Uploaded` subfolder:

```powershell
python tools\watch_studyvault_pdfs.py
```

By default it watches `Documents\StudyVault\Incoming` and uploads to
`http://localhost:8000/api/v1`. If the API is on another host, use its HTTPS
URL (credentials must not be sent over plain HTTP):

```powershell
python tools\watch_studyvault_pdfs.py --api-url https://YOUR-STUDYVAULT-HOST/api/v1
```

The script does not silently read the entire machine: only PDFs placed directly
in the chosen incoming folder are considered. Stop it with `Ctrl+C`.

On Android, StudyVault can also receive a single PDF from the system share
sheet. This requires serving the app over **HTTPS** and installing StudyVault
from the browser's install menu; the current `http://10.1.2.77:3000` LAN URL
does not meet the browser's secure-context requirement. The API must also be
available over HTTPS, with `NEXT_PUBLIC_API_URL`, `CORS_ORIGINS`, and
`REFRESH_COOKIE_SECURE=true` configured for the production origins. After choosing
**StudyVault** from Share, sign in if asked; the PDF is routed into your private
inbox and uses the same filename/course-code/text subject matcher. Temporary
share staging expires after 10 minutes, and the existing 20 MiB upload limit
still applies. The in-app file picker remains available on HTTP/local networks.

### 8. Manage your profile and course suggestions

Open **Profile** from the side navigation to change your display name, fields
of study, study level/year, institution, and interests. Your email is shown for
reference and is not currently editable.

The **Suggested courses** list uses a curated starter catalog and matches
courses to your selected fields, study level, year, and interests. Choose **Add
to my subjects** to add a suggestion to your own subject list; existing subjects
are never hidden or replaced. Recommendations are course names and descriptions
only—the catalog does not provide course notes or materials yet.

## Planned ideas

AI features are future work, not part of the current app. A later version may
summarize notes and course documents or answer questions using a student's own
study material. Those features will need clear privacy controls and citations
to the source notes/files.

## Troubleshooting

**The browser cannot connect:** Confirm Docker Desktop is running, then check
service status with `docker compose ps`. Look at logs with:

```powershell
docker compose logs --tail=100 backend
docker compose logs --tail=100 db
docker compose logs --tail=100 web
```

**A port is already in use:** Stop the other service using port `3000`, `5432`,
or `8000`, then retry. PostgreSQL commonly uses `5432` on developer machines.

**The backend is unhealthy:** The API health check requires a working database
connection. Check the `db` logs and verify `DATABASE_URL`, `POSTGRES_USER`,
`POSTGRES_PASSWORD`, and `POSTGRES_DB` in `.env` agree.

**Changes to Compose environment variables have no effect:** Recreate the
containers after changing `.env`:

```powershell
docker compose down
docker compose up --build
```

This does not remove named volumes. Avoid `-v` unless you want to erase local
data.

**A file does not upload:** Check its extension, browser-reported file type,
and size. Subject attachments validate extension and declared content type;
PDF uploads also check the PDF signature. Neither path performs antivirus
scanning or comprehensive content inspection.

## Data and privacy

The local stack stores account and study data in PostgreSQL and files in a
Docker volume (or a configured S3 bucket). Anyone with access to the Docker
host, database, or S3 credentials can access that stored data. Use a strong
secret, secure your machine, and do not upload confidential course or personal
documents to an untrusted deployment.

The included Compose stack is a development setup, not a hardened public
hosting configuration. The [Developer README](docs/DEVELOPER_README.md)
describes what is implemented today and what must be completed before a
production launch.
