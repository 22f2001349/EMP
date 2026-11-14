# Examination Management Portal V2

**Course:** Modern Application Development II  
**Institution:** IIT Madras  
**Term:** September 2026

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

## Demo Accounts

Demo data is intended for local development only. Set `SEED_DEMO=1` in the local `.env` file before initializing an empty database. The seed routine skips demo-data creation if a course already exists, so enabling seeding does not automatically populate an existing database.

| Role | Email | Password |
| --- | --- | --- |
| Admin | `admin@emp.local` | Value configured through `ADMIN_PASSWORD` |
| Examiner | `examiner1@emp.local` | `Examiner@123` |
| Examiner | `examiner2@emp.local` | `Examiner@123` |
| Student | `student1@emp.local` | `Student@123` |
| Student | `student2@emp.local` | `Student@123` |

These credentials are for local testing only. Change default passwords before any shared or deployed use. The admin account is initialized separately from the examiner and student demo records.

## Verification

From the project root, activate the project's Python virtual environment and run:

```bash
python backend/scripts/verify_core.py
```

The core verification script automatically creates an isolated temporary SQLite database and seeds its own demo data. It does not use the regular EMP database. The temporary database is removed when the process exits. The script checks authentication, role permissions, examination management, booking restrictions, slot capacity, evaluation, and result publication.

The core API verification suite completed with 32 checks passed and 0 failed.

Additional infrastructure and background-job checks were performed separately:

- Redis connectivity, cache read/write, TTL expiry, and SQLAlchemy after-commit cache invalidation were tested successfully.
- Celery worker connectivity, task registration, task execution, and failure handling were tested.
- The monthly report task executed and generated a report for October 2026.
- A CSV export job completed successfully, and export failure handling was tested.
- The reminder task executed and identified 16 students and 0 examiners. External email and webhook delivery were skipped because those integrations are not configured.

The production Celery Beat dispatch schedule still requires end-to-end verification. Reminder eligibility and delivery, report content edge cases, and additional CSV export edge cases also remain subject to further testing.

## Implementation Status

Development and verification are ongoing. Completed checks and remaining work are tracked in `docs/PROGRESS.md`.

The following areas still require verification or completion before final submission:

- End-to-end dispatch through the configured production Celery Beat schedule.
- Reminder eligibility and external email/webhook delivery.
- Monthly report content and edge cases.
- CSV export edge cases and acceptance checks.
- Backend and frontend validation.
- Required submission documentation and final application audit.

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
