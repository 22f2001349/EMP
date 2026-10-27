# Examination Management Portal V2

IIT Madras **Modern Application Development II** (Sep 2026 term).

The official project statement in `docs/` is **Examination Management Portal - V2**, not Quiz Master. This repository implements EMP so it matches the term document used for evaluation.

This is **Interaction 1**: a working core application. Redis caching, Celery jobs (daily reminders, monthly reports, CSV export), and the full submission audit are planned for Interaction 2.

## What it does

Three roles share one `users` table:

- **Admin** — created automatically on first start. Manages courses, examinations, rubrics, examiners, timelines, search, rescheduling, and result publication.
- **Examiner** — created by admin. Creates slots during the slot-creation window, evaluates booked students using the rubric. Marks are calculated on the backend.
- **Student** — self-registers. Books one slot per examination, cancels before the deadline, views history and published results.

SQLite is created by SQLAlchemy (`backend/instance/emp.db`). You do not create tables by hand.

## Demo accounts (local seed)

Created when `SEED_DEMO=1` in `.env` and the database is empty of courses:

| Role | Email | Password |
| --- | --- | --- |
| Admin | admin@emp.local | Admin@123 |
| Examiner | examiner1@emp.local | Examiner@123 |
| Examiner | examiner2@emp.local | Examiner@123 |
| Student | student1@emp.local | Student@123 |
| Student | student2@emp.local | Student@123 |

Change `ADMIN_PASSWORD` in `.env` before any real submission.

## Start the app

Terminal 1 — API:

```bash
cd /Users/srajeev/Desktop/MAD2_Quiz_Master_V2
source .venv/bin/activate
cd backend
python run.py
```

Terminal 2 — Vue UI (Node 20 is in `.local-tools`):

```bash
export PATH="/Users/srajeev/Desktop/MAD2_Quiz_Master_V2/.local-tools/node/bin:$PATH"
cd /Users/srajeev/Desktop/MAD2_Quiz_Master_V2/frontend
npm run dev
```

Open http://127.0.0.1:5173

The Vite dev server proxies `/api` to Flask on port 5000.

## Environment notes (this Mac)

- Python 3.12 from an existing Anaconda install was used only to create the project `.venv`.
- Node 20.18.3 (Intel x64) is stored in `.local-tools/node` because Homebrew was not available.
- Apple Command Line Tools are broken (`xcrun` missing), so system `git` and Homebrew/Redis install could not be completed in Interaction 1.

## Project layout

```
backend/app/models.py      database tables
backend/app/auth.py        signed login tokens
backend/app/routes/        REST APIs by role
backend/app/services/      booking rules and mark calculation
frontend/src/views/         Vue pages
docs/                       official IITM PDFs
```
