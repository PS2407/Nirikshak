# Nirikshak (निरीक्षक)

A learning and exam integrity platform for CDAC Mumbai's PGCP courses: classes, assessments, exam monitoring,
automatic evaluation, and checks for copied or AI-generated work.

**Current version: v0.1.1 — Phase 1 (Foundation).** See [CHANGELOG.md](CHANGELOG.md).

## Roles

| Role | Scope | Can |
| --- | --- | --- |
| Owner | Whole platform | Create centres, courses, modules and staff accounts; manage everything |
| Director | A centre | See every course, batch, faculty member and student at the centre |
| Module lead | One course at a centre (one lead per course) | Create batches of the course, set module dates, assign faculty, add students |
| Faculty | A centre | See the batches and students of the modules they teach |
| Student | Their batch | See their modules, dates and faculty |

One account can hold several roles, for example a module lead who also teaches a module.

## How the data is organised

```
Centre (CDAC Mumbai)
└── Course, from the central catalogue (PGCP-AC, PGCP-BDA, PGCP-AI, PGCP-HPC)
    └── Batch (e.g. PGCP-AC Feb 2026), online or offline
        ├── Students
        └── Modules of the course, each with its own dates and faculty
```

## Run it with Docker

Requirements: Docker with Compose.

```bash
cp .env.example .env        # then edit every value marked CHANGE
docker compose up -d --build
docker compose exec backend python -m app.cli seed-catalogue   # adds CDAC Mumbai and the 4 PGCP courses
```

Open http://localhost:3000 and sign in with `OWNER_EMAIL` / `OWNER_PASSWORD` from `.env`.
After the first sign-in, remove `OWNER_PASSWORD` from `.env`.

`JWT_SECRET` must be at least 32 characters and `OWNER_PASSWORD` at least 8, with letters and numbers.

To update to a newer version later:

```bash
git pull
docker compose up -d --build
```

### Uploading students from Excel

The sheet needs columns for the PRN, the student's name and email; a phone column is optional. Headings are
matched by their words, so CDAC's usual headings ("Student PRN", "Student Name", "Contact Number",
"Student Email Address …") work as they are. When there are two email columns, the institute email is used
rather than a personal one. Only the first sheet of the workbook is read.

Creating an owner without putting a password in `.env`:

```bash
docker compose exec backend python -m app.cli create-owner --email you@cdac.in --name "Your Name"
```

## Develop without Docker

Requirements: Python 3.12+, Node.js 22+, PostgreSQL 16.

```bash
# database
createuser -P nirikshak            # password: nirikshak
createdb -O nirikshak nirikshak
createdb -O nirikshak nirikshak_test

# backend (http://localhost:8000, API docs at /api/docs)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
python -m app.cli seed-catalogue
OWNER_EMAIL=you@example.com OWNER_PASSWORD=ChangeMe123 uvicorn app.main:app --reload

# frontend (http://localhost:3000), in another terminal
cd frontend
npm install
npm run dev
```

The frontend forwards `/api/*` to the backend (set `BACKEND_URL` if it is not on `localhost:8000`).

## Tests

```bash
cd backend && pytest                 # needs the nirikshak_test database
cd frontend && npm run lint && npm run build   # the build also type-checks
```

GitHub Actions runs both on every push and pull request.

## Project layout

```
backend/
  app/
    api/routes/     auth, catalogue (centres, courses, modules), batches, users, dashboard
    core/           settings, security (passwords, tokens), the logged-in principal and its scopes
    models/         database tables
    services/       access rules, accounts, student uploads, audit log, first-run setup
    cli.py          create-owner, seed-catalogue
  alembic/          database migrations
  tests/
frontend/
  src/app/          pages: login, change-password, dashboard, batches, courses, people, centres
  src/components/   app shell and shared UI
  src/lib/          API client, auth context, types
docker-compose.yml
```

## Security notes

- Passwords are hashed with bcrypt; temporary passwords must be changed at first sign-in.
- Sessions use an HttpOnly, SameSite=Lax cookie. Set `COOKIE_SECURE=true` once the site runs on HTTPS
  (HTTPS is also required for webcam features in later phases).
- Five failed sign-ins lock an account for 15 minutes.
- The database is not exposed outside the Docker network.
- Every user sees only data inside their role's scope; requests outside it return "not found".
- Account, role, batch and upload actions are recorded in the audit log.

## Roadmap

1. **Foundation** (this release): accounts, roles, centres, courses, batches, students
2. Teaching basics: syllabus coverage, assignments, practice questions, faculty tasks, notifications
3. MCQ quizzes and question bank, with exam mode (fullscreen, monitoring, auto-submit, re-attempts)
4. Coding lab exams: in-browser editor, Judge0 code execution, test-case grading
5. Integrity: plagiarism checks that allow for code taught in class, external uploads, AI-use detection
6. Online classes: meeting room, attendance, attention tracking, warnings, spoofing checks
7. Emotion estimates, dashboards, and plain-English reports
