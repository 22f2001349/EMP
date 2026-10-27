# EMP V2 — Roadmap Progress

This file is the session memory. Update after every completed roadmap step.

## CURRENT STEP

Step 2 — audit and complete the core application (live API verification).

## Roadmap checklist

- [x] STEP 1 — CREATE/VERIFY PROJECT PROGRESS SYSTEM
- [ ] STEP 2 — AUDIT AND COMPLETE THE CORE APPLICATION
- [ ] STEP 3 — REDIS CACHING
- [ ] STEP 4 — CELERY BACKGROUND JOB SYSTEM
- [ ] STEP 5 — DAILY REMINDER SYSTEM
- [ ] STEP 6 — MONTHLY ACTIVITY REPORT
- [ ] STEP 7 — ASYNCHRONOUS CSV EXPORT
- [ ] STEP 8 — SECURITY / VALIDATION / EDGE-CASE AUDIT
- [ ] STEP 9 — FULL TEST + DOCUMENTATION + VIVA
- [ ] STEP 10 — FINAL IIT MADRAS SUBMISSION AUDIT

## Completed steps

- **Step 1** — `docs/PROGRESS.md` exists and was corrected after inspecting the repository (not taken as complete from older notes).

## Partially completed steps

None.

## Pending steps

Steps 2–10.

## Important files already present (Interaction 1)

- `backend/app/__init__.py` — Flask factory, SQLite `create_all`, admin bootstrap
- `backend/app/models.py` — users, courses, examinations, rubrics, slots, bookings, evaluations
- `backend/app/auth.py` — itsdangerous tokens, `login_required`, `roles_required`
- `backend/app/routes/admin.py`, `examiner.py`, `student.py`, `auth.py`
- `backend/app/services/booking_service.py`, `evaluation_service.py`, `rules.py`
- `frontend/src/` — Vue 3 + Vue Router + Bootstrap 5
- `requirements.txt` lists Flask, SQLAlchemy, redis, celery (packages installed in `.venv`; application wiring for Redis/Celery not implemented)
- `backend/app/tasks/__init__.py` is a placeholder only
- Official PDFs: `docs/Project_Statement.pdf`, `docs/Project_Document.pdf` (image-heavy; `strings` failed because system `xcrun`/CLT is broken)

## Tests performed

- Inspected models, auth, admin/examiner/student routes, booking and evaluation services, Vue router, `.env`.
- Confirmed `.venv` has Flask 3, SQLAlchemy, redis 5.1.1, celery 5.4.0, Python 3.12.7.
- Confirmed `backend/instance/emp.db` exists.
- `redis-server` / `redis-cli` / Docker / Homebrew were **not** on PATH at Step 1 time.

## Known bugs

Not yet re-verified against running APIs (Step 2).

## Current blockers

- Homebrew unavailable
- Apple Command Line Tools broken (`xcrun` missing) — system `git`/`strings` wrappers fail
- `redis-server` / `redis-cli` not on PATH (conda-forge `redis-server` install planned for Step 3, not Homebrew)
- Docker not found

## Exact next step

Run Flask test-client / live API checks for Admin, Examiner, and Student core flows. Fix only genuine bugs. Do not rewrite working core.
