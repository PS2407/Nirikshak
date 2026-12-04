# Changelog

Each phase of Nirikshak is released as a version and tagged in git (`v0.1.0`, `v0.2.0`, …).

## v0.1.1 — Setup and upload fixes (2026-12-04)

### Fixed
- **Excel upload works with CDAC's own sheets.** Columns are recognised by their words, so headings like
  "Student PRN", "Student Name", "Contact Number" and "Student Email Address (cmaug26 one)" work without
  renaming. With two email columns, the institute email is used rather than the personal one; columns about
  a parent or guardian are ignored. The check shows which columns were used, and a missing column lists the
  headings that were found.
- **Database passwords may contain any character.** The backend now receives the database settings as
  separate parts, so `@`, `#` or `/` in `POSTGRES_PASSWORD` no longer break the connection.
- **A weak `OWNER_PASSWORD` no longer stops the backend.** It logs a clear error and keeps running.
- **Clearer startup error** when `JWT_SECRET` is too short (it states the current length).
- The backend gets 60 seconds to start (migrations) before Docker marks it unhealthy.

## v0.1.0 — Phase 1: Foundation (2026-12-03)

### Added
- **Accounts and login**: sign in with email or PRN; bcrypt-hashed passwords; session in an HttpOnly cookie;
  temporary passwords that must be changed at first sign-in; lockout for 15 minutes after 5 failed attempts;
  signing out other devices on password change, reset or deactivation.
- **Roles with scopes**: owner (whole platform), director (a centre), module lead (one course at a centre,
  only one per course), faculty (a centre, teaches assigned modules), student (enrolled batches).
  One person can hold several roles, e.g. module lead and faculty.
- **Organisation structure**: centres, a central course catalogue with modules, batches (online or offline)
  with each module's own dates, and faculty assigned per module.
- **Students**: added one at a time or from an Excel sheet by the owner or the course's module lead, with a
  check-first preview, row-level error messages, re-use of existing accounts, and a one-time CSV of temporary
  passwords. Students can be withdrawn and re-enrolled.
- **Dashboards** for every role: counts, modules without faculty, modules taught, and a student's modules.
- **Audit log** of account, role, batch and upload actions.
- Docker Compose setup, database migrations (Alembic), backend test suite (34 tests), CI workflow.
