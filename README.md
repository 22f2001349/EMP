# Examination Management Portal V2

**Course:** Modern Application Development II  
**Institution:** IIT Madras  
**Term:** September 2026

## GitHub milestone tracking

The private repository is `22f2001349/EMP`. The course collaborator `MADII-cs2006` has write access. Confirm the repository registration through the IIT Madras Git Tracker.

## Overview

The Examination Management Portal (EMP) is a web application for managing examinations, scheduling examination slots, booking student appointments, evaluating student performance, and publishing results.

The application uses a role-based architecture with three user roles: Administrator, Examiner, and Student. The backend provides REST APIs, while the frontend provides separate interfaces for each role.

The implementation follows the official **Examination Management Portal – V2** project statement provided for the course.

## Technology Stack

- **Backend:** Python, Flask
- **Frontend:** Vue.js
- **Database:** SQLite
- **ORM:** SQLAlchemy
- **Frontend development server:** Vite
- **Caching and background processing:** Redis and Celery

## Application Features

### Administrator

- Manage courses and examinations.
- Configure examination rubrics and timelines.
- Create and manage examiner accounts.
- View and manage examination bookings.
- Search and filter examination records.
- Handle rescheduling and examiner reassignment.
- Manage result publication and examination records.

### Examiner

- View assigned examinations.
- Create examination slots within the permitted scheduling window.
- View students booked into assigned slots.
- Evaluate eligible students using the configured rubric.
- Submit evaluations for backend processing of marks.

### Student

- Register for an account and sign in.
- Browse available examinations.
- Book an examination slot, subject to the applicable rules.
- Cancel bookings within the permitted cancellation period.
- View examination history and published results.
- Access available examination-related information.

### Scheduling and Evaluation Rules

The application is designed to enforce the following rules through backend validation:

- Students cannot book multiple slots for the same examination.
- Slot capacity must not be exceeded.
- Booking and slot creation must follow the configured time windows.
- Examiners may evaluate only eligible students assigned to their slots.
- Marks are calculated by the backend using the applicable rubric.
- Examination and evaluation records are maintained for historical reference.

## Database

The application uses SQLite with SQLAlchemy to manage database models and relationships.

The default database location is:

`backend/instance/emp.db`

The application initializes its database through its backend setup process. Manual table creation should not be necessary when initialization is configured correctly.

## Project Structure

```text
EMP/
├── backend/
│   ├── app/
│   │   ├── routes/
│   │   ├── services/
│   │   ├── tasks/
│   │   ├── models.py
│   │   ├── auth.py
│   │   ├── cache.py
│   │   └── seed.py
│   ├── scripts/
│   │   └── verify_core.py
│   ├── celery_app.py
│   ├── config.py
│   └── run.py
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── views/
│   │   ├── App.vue
│   │   ├── api.js
│   │   └── router.js
│   ├── package.json
│   └── vite.config.js
├── docs/
│   ├── PROGRESS.md
│   ├── Project_Document.pdf
│   └── Project_Statement.pdf
├── scripts/
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Prerequisites

Install or configure the following before running the application:

- Python 3.12 or a compatible version supported by the project dependencies.
- Node.js 20 or a compatible version supported by the frontend dependencies.
- Redis, if using caching or background jobs.
- A terminal and Git for working with the project.

## Setup and Installation

Run the commands from the project root directory.

### 1. Create and activate a Python virtual environment

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
```

### 2. Install backend dependencies

```bash
python -m pip install -r requirements.txt
```

### 3. Configure environment variables

Create a local `.env` file using `.env.example` as a reference. Configure the required database, authentication, demo-seeding, Redis, and Celery settings according to the application's configuration.

For the examiner invitation and scheduled report workflows, configure a STARTTLS SMTP server and `SMTP_FROM`, set `ADMIN_NOTIFY_EMAIL` to the reporting inbox, and set `EXAMINER_SETUP_URL` to the frontend's `/examiner/setup` URL. Use HTTPS for a shared frontend. The examiner follows the emailed one-time link and sets their password. In **Admin → People**, select **Approve** to enable access. Existing active accounts continue to work. `ALLOW_MANUAL_EXAMINERS=1` enables the legacy manual API for local testing only.

Do not commit secrets or your local `.env` file to the repository.

### 4. Start the backend

```bash
cd backend
python run.py
```

Keep this terminal running.

### 5. Install frontend dependencies

Open a second terminal at the project root:

```bash
cd frontend
npm ci
```

### 6. Start the frontend

```bash
npm run dev
```

Open the local URL printed by Vite, normally:

`http://127.0.0.1:5173`

The Vite development server is configured to proxy API requests to the Flask backend. Confirm that the backend is running on the configured API port.

## Start background jobs

With Redis running at `REDIS_URL`, start both processes in separate terminals from `backend/`:

```bash
celery -A celery_app:celery worker --loglevel=info
celery -A celery_app:celery beat --loglevel=info
```

Run both with the same `.env` settings as Flask. The API and worker need access to the same SQLite database and export/report directories.

## Demo Accounts

Demo data is intended for local development only. Set `SEED_DEMO=1` in the local `.env` file before initializing an empty database. The seed routine skips demo-data creation if a course already exists, so enabling seeding does not automatically populate an existing database.

The application seeds the administrator from local configuration. The development seeder creates the sample examiner and student accounts. Use that data only in an isolated development database.

## Verification

From the project root, activate the project's Python virtual environment and run:

```bash
python backend/scripts/verify_core.py
```

The core verification script automatically creates an isolated temporary SQLite database and seeds its own demo data. It does not use the regular EMP database. The temporary database is removed when the process exits. The script checks authentication, role permissions, examination management, booking restrictions, slot capacity, evaluation, and result publication.

The core API verification suite completed with 32 checks passed and 0 failed.

The mandatory workflows were checked with isolated SQLite, a Vue production build, and a live Redis broker, Celery worker and SMTP inbox. The real worker processed reminder, monthly HTML report, and CSV export jobs. A short test schedule verified Beat dispatch; the application schedule remains configured for daily reminders and the first-of-month report in Asia/Kolkata.

## Implementation Status

The code and evidence for the mandatory milestones are documented in `docs/PROGRESS.md`. The course Git Tracker registration, the external inbox configuration, and the final project submission are checked separately through the student account and local setup.

Refer to `docs/PROGRESS.md` for the current development status and remaining tasks.

## Security and Configuration

- Keep local environment variables and secrets outside version control.
- Use non-default credentials for any shared environment.
- Enforce authentication and role-based authorization on protected APIs.
- Validate user input on both the frontend and backend.
- Do not expose development credentials or debugging configuration in a deployed application.

## Project Documentation

The `docs/` directory contains the official project statement and supporting project documentation. These documents should be used to verify the scope and requirements of the implementation.

Before submission, ensure that the project report, database ER diagram, API documentation, and other required deliverables are complete and consistent with the submitted code.
