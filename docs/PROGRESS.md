# EMP V2 — Roadmap Progress

This file is the session memory. Update after every completed roadmap step.

## CURRENT STEP

Step 4 — Celery background job system.

## Roadmap checklist

- [x] STEP 1 — CREATE/VERIFY PROJECT PROGRESS SYSTEM
- [x] STEP 2 — AUDIT AND COMPLETE THE CORE APPLICATION
- [x] STEP 3 — REDIS CACHING
- [ ] STEP 4 — CELERY BACKGROUND JOB SYSTEM
- [ ] STEP 5 — DAILY REMINDER SYSTEM
- [ ] STEP 6 — MONTHLY ACTIVITY REPORT
- [ ] STEP 7 — ASYNCHRONOUS CSV EXPORT
- [ ] STEP 8 — SECURITY / VALIDATION / EDGE-CASE AUDIT
- [ ] STEP 9 — FULL TEST + DOCUMENTATION + VIVA
- [ ] STEP 10 — FINAL IIT MADRAS SUBMISSION AUDIT

## Completed steps

- **Step 1** — `docs/PROGRESS.md` exists and was corrected after inspecting the repository (not taken as complete from older notes).
- **Step 2** — Core API verification: 31 passed, 0 failed, covering authentication, role permissions, bookings, evaluations, results, and rescheduling.
- **Step 3** — Redis caching: connection, read/write, TTL, commit-triggered invalidation, admin dashboard cache lifecycle, and student examination cache lifecycle verified.

## Partially completed steps

- **Step 4 (partial)** — Celery worker connectivity, all four task registrations, Beat startup, and ping execution verified. A controlled ping task returned the expected result; temporary 10-second schedule configuration passed. Monthly report, reminder, and CSV export lifecycles were verified, and queue-failure tests passed 4/4, including persistence of failed export status. CSV export job 5 completed and downloaded successfully after fixing a detached SQLAlchemy instance error. Actual Beat-triggered dispatch and remaining acceptance checks are still pending.
- **Steps 5–7 (partial)** — Reminder task and monthly report have executed; recipient eligibility, report contents, delivery integration, and export edge cases still need broader verification.

## Pending steps

Steps 2–10.

## Important files already present (Interaction 1)

- `backend/app/__init__.py` — Flask factory, SQLite `create_all`, admin bootstrap
- `backend/app/models.py` — users, courses, examinations, rubrics, slots, bookings, evaluations
- `backend/app/auth.py` — itsdangerous tokens, `login_required`, `roles_required`
- `backend/app/routes/admin.py`, `examiner.py`, `student.py`, `auth.py`
- `backend/app/services/booking_service.py`, `evaluation_service.py`, `rules.py`
- `frontend/src/` — Vue 3 + Vue Router + Bootstrap 5
- `requirements.txt` lists Flask, SQLAlchemy, Redis, and Celery; Redis caching and Celery task wiring have been implemented and are under verification
- `backend/app/tasks/jobs.py` contains Celery background tasks for monthly reports, reminders, CSV exports, and worker ping
- Official PDFs: `docs/Project_Statement.pdf`, `docs/Project_Document.pdf` (image-heavy; `strings` failed because system `xcrun`/CLT is broken)

## Tests performed

- Inspected models, auth, admin/examiner/student routes, booking and evaluation services, Vue router, `.env`.
- Confirmed `.venv` has Flask 3, SQLAlchemy, redis 5.1.1, celery 5.4.0, Python 3.12.7.
- Confirmed `backend/instance/emp.db` exists.
- `redis-server` / `redis-cli` / Docker / Homebrew were **not** on PATH at Step 1 time.

## Known bugs

- Student examination cache entries include time-dependent booking availability; the 120-second TTL limits, but does not completely eliminate, possible stale results between database commits.
- Reminder selection returned 16 eligible students in the current test dataset; broader eligibility and exclusion cases remain unverified.

## Current blockers

- Full acceptance testing for Celery failure handling, reminder eligibility/exclusions, report contents, and CSV export edge cases remains outstanding.
- External email and webhook delivery have not been verified because SMTP and webhook configuration are not set up.
- Continue using the project-local Redis binaries through `scripts/start_redis.sh`.
- Docker not found

## Exact next step

Complete Step 4 — Celery background-job acceptance testing. Verify worker connectivity, task execution, task failure handling, and relevant API behavior without resetting the database. Then complete Steps 5–7 and update this document after each verified step.
