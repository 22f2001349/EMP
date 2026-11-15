# EMP V2 — Project Progress Tracker

This document is the project's progress record and session handover.
It maintains two separate but connected trackers:

1. Official IIT Madras professor milestones (primary academic tracker).
2. Internal engineering roadmap (implementation and testing tracker).

Do not mark a milestone complete merely because related code exists.
Completion requires checking its requirements and retaining test evidence.

---

# PART A — OFFICIAL PROFESSOR MILESTONES

The following milestone names and weights follow the professor-provided
project milestone instructions.

| Milestone | Official area | Weight | Current status |
|---|---|---:|---|
| M0 | GitHub Repository Setup | 5% | Repository verified; Git Tracker confirmation pending |
| M1 | Database Models and Schema | 15% | Complete |
| M2 | Authentication and RBAC | 10% | Complete |
| M3 | Admin Dashboard and Examination Management | 15% | Complete (verified) |
| M4 | Examiner Dashboard and Slot Management | 15% | Complete (verified) |
| M5 | Student Dashboard and Slot Booking | 13% | Complete (verified) |
| M6 | Booking History and Evaluation Tracking | 12% | Complete (verified) |
| M7 | Backend Jobs: Celery + Redis | 10% | Complete (verified in isolated runtime) |
| M8 | API Performance Optimization and Redis Caching | 5% | Complete (verified) |

**Status convention**

- [x] Complete: requirements checked and evidence recorded.
- [~] Partial: implementation or testing exists, but acceptance criteria
      or remaining work still need verification.
- [ ] Pending: work has not yet been verified.
- [!] Blocked: progress depends on an unresolved external issue.

## Milestone acceptance, 15 November 2026

The previous engineering checkpoints below record the state at their own dates. This section reflects the code reviewed against the official milestone brief and project statement.

| Milestone | Evidence |
|---|---|
| M0 | Private repository `22f2001349/EMP`; README, optional `.gitignore`, and published setup verified. GitHub reports write access for `MADII-cs2006`. The course Git Tracker registration still needs confirmation in the student account. |
| M1 | SQLAlchemy schema covers the required tables and relationships. The examiner profile has a dedicated one-to-one table linked to `User`, which stores name and contact data. Flask startup seeds the configured administrator, creates the profile table, and backfills existing examiners. A disposable database verified the backfill. |
| M2 | Student registration assigns only the student role. Administrators are seeded and examiner onboarding is administrator-controlled. JWT authentication, role restrictions, inactive-account handling, and role dashboard routing were verified. `verify_jwt_auth.py` has 30 checks. |
| M3 | Dashboard has six totals, including all booking records. The admin can manage courses, exams, rubrics, examiners, students and slots, set exam windows and phases, search by name or ID, view historical records, reschedule bookings and reassign examiners. Admin slot edits and cancellations are limited to the pre-booking phase. Cancellation preserves the original slot and booking records. `verify_admin_m3.py` has 77 checks. |
| M4 | An admin sends a one-time password setup link via email and approves the account after setup. The examiner dashboard shows assigned exams, created slots, bookings and pending evaluations. Examiner slot creation, edits, cancellation, roster access and evaluation are limited by ownership, exam phase and timing rules. `verify_examiner_invitation.py`, `verify_slot_validation.py`, and `verify_m4_m6_acceptance.py` provide regression evidence. |
| M5 | Students can register, sign in, edit their profile, browse and filter exams, view slots, book and cancel, see upcoming exams and their schedule, and view history, published results and feedback. Full slots, duplicates and closed booking windows are rejected. Broader student coverage is in `verify_core.py` and `verify_m4_m6_acceptance.py`. |
| M6 | Exam and booking states, complete per-student history, seat capacity, role-specific record access, rescheduling and reassignment, and persisted evaluations and remarks are covered by `verify_m4_m6_acceptance.py` (115 checks). The seat reservation also rejects concurrent last-seat and duplicate requests. |
| M7 | A real Redis broker and Celery worker ran reminder, monthly HTML report and CSV export jobs. A local STARTTLS SMTP inbox received the examiner setup link, student reminder and admin report. A short-interval live Beat test verified broker dispatch, and the configured daily and first-of-month schedules were checked. Student export reached completion and downloaded through the normal endpoint. Fresh installs need the Redis transport dependencies in `requirements.txt`. A real external inbox still requires local SMTP credentials and a delivery check. |
| M8 | Real Redis verified cache hits, TTL and write invalidation for admin totals, student schedules and examiner rubrics. `verify_cache_freshness.py` covers freshness of the time-dependent catalog flags. |

The Vue production build passed. The built dashboard pages and the new admin slot and approval controls were exercised in a DOM runtime. Functional SMTP checks used an isolated inbox; configure the actual deployment inbox before a live demonstration.

The final submission additionally requires the source ZIP, a 3–5 page report including the student's AI-use declaration, a 3–10 minute video with an accessible Google Drive link in the report, and the Viva portal submission.

## Earlier milestone notes

The notes below record earlier implementation stages. The acceptance table above gives the current status.

## M0 — GitHub Repository Setup (5%)

**Status: [x] Complete — repository setup verified**

Evidence:
- Git repository and `main` branch are present.
- Repository is private.
- Required collaborator `MADII-cs2006` was invited/added.
- README and `.gitignore` are present.
- Initial project changes have been committed and pushed.
- The repository has an established commit history on `main`.
- Latest pushed commit before the current JWT work:
  `686291b feat: validate admin examiner and student updates`
- Local `main` was synchronized with `origin/main` before the current JWT changes.

Remaining:
- Maintain clear, milestone-specific commits for future completed milestones.

Note:
The existing commit is valid project history. It combines related work and
must not be misrepresented as a separate completion commit for every
professor milestone.

## M1 — Database Models and Schema (15%)

**Status: [x] Complete — implementation and schema verified**

Implementation:
- SQLAlchemy models are defined in `backend/app/models.py`.
- Core entities include User, Course, Examination, Rubric, ExamSlot and Booking.
- Supporting entities include ExamAssignment, Evaluation, EvaluationItem and ExportJob.
- Examiner profile capabilities are implemented through the shared `User`
  model, using the examiner role and fields such as phone and department.
- Examiner creation, listing and updating are supported by admin routes.
- Examiner self-profile updates are supported by `PUT /api/auth/profile`.

Database initialization:
- `db.init_app(app)` initializes the database integration.
- `db.create_all()` creates missing tables during application initialization.
- `ensure_admin()` programmatically creates an Admin when one does not exist.
- Passwords are stored using Werkzeug password hashing through `set_password()`.

Verification evidence:
- Read-only inspection of `backend/instance/emp.db` confirmed 10 tables.
- All six required relationship groups have corresponding foreign keys.
- The database contained 1 Admin, 2 Examiners and 26 Students at inspection time.
- Unique indexes were observed for user email, course code, examiner assignment
  per examination and evaluation booking.
- `PRAGMA foreign_key_check` reported no foreign-key violations.
- Existing database records were preserved during verification.

Design clarification:
- There is no separate `ExaminerProfile` table. Examiner profile information
  is maintained in the shared `users` table, differentiated by role.
- This satisfies the implemented profile functionality. A separate profile
  table should be added only if the professor explicitly requires a dedicated
  ExaminerProfile model/table.

Verification was read-only; no database reset or schema modification was
performed during this audit.

## M2 — Authentication and RBAC (10%)

**Status: [x] Complete — authentication and RBAC requirements verified**

Implementation:
- JWT-based authentication is implemented in `backend/app/auth.py`.
- Tokens are signed using HS256 and include subject, role, issued-at and
  expiry claims.
- Token validation checks the signature and expiry, then loads the user
  from the database and rejects missing or inactive accounts.
- `login_required` and `roles_required` protect authenticated routes.
- Public registration creates Student accounts only; clients cannot select
  the Admin or Examiner role.
- Admin accounts are provisioned by application initialization; public
  Admin registration is not provided.
- Examiners are created through an Admin-protected endpoint.
- Frontend login redirects users to their role-specific dashboards.

Verification evidence:
- Isolated JWT and RBAC verification:
  **30 passed, 0 failed**.
- Tests cover Admin, Examiner and Student login; JWT claims; valid,
  missing, invalid, tampered and expired tokens; inactive accounts;
  role restrictions; and public registration restrictions.
- Examiner creation tests verify Admin access and reject Student,
  Examiner and unauthenticated requests.
- Registration validation tests reject malformed types and blank values.
- Earlier core API verification: 31 passed, 0 failed.
- Focused admin validation regression tests: 15 passed, 0 failed.

The JWT verification suite uses a temporary isolated SQLite database.
It does not reset or modify the project's existing database.

Remaining:
- Continue the broader security and edge-case audit under engineering Step 8.
- Configure a strong environment-based secret before deployment.
- Retain the test script and evidence for future regression checks.

## M3 — Admin Dashboard and Examination Management (15%)

**Status: [~] Partial**

Evidence:
- Admin routes and dashboard-related functionality are present.
- Core API tests cover admin dashboard, courses, examinations, rubrics,
  examiners, search and rescheduling.

Relevant code:
- `backend/app/routes/admin.py`

Remaining:
- Audit every official M3 requirement, including expected validation and
  error-handling behavior.
- Verify frontend integration wherever required.
- Retain test evidence for each acceptance criterion.

## M4 — Examiner Dashboard and Slot Management (15%)

**Status: [~] Partial**

Evidence:
- Examiner routes and dashboard functionality are present.
- Core API tests cover examiner dashboard, assigned examinations, slots
  and booked students.
- Evaluation-related behavior is also covered in the core verification.

Relevant code:
- `backend/app/routes/examiner.py`

Remaining:
- Audit all official M4 requirements.
- Verify slot creation, availability, assignment and access restrictions
  against the professor's exact criteria.
- Record any missing frontend or edge-case tests.

## M5 — Student Dashboard and Slot Booking (13%)

**Status: [~] Partial**

Evidence:
- Student routes and booking services are present.
- Core API tests cover examination browsing/details, registration,
  slot booking, cancellation and booking restrictions.
- One-slot-per-examination behavior is included in verification.

Relevant code:
- `backend/app/routes/student.py`
- `backend/app/services/booking_service.py`

Remaining:
- Audit the official student dashboard and booking requirements.
- Verify all specified validation, availability and error cases.
- Check frontend integration and record evidence.

## M6 — Booking History and Evaluation Tracking (12%)

**Status: [~] Partial**

Evidence:
- Booking history and evaluation-related functionality are implemented.
- Core API tests cover booking history, cancellation, rebooking,
  examiner evaluation, marks, result publication and admin rescheduling.

Relevant code:
- `backend/app/services/evaluation_service.py`
- `backend/app/services/booking_service.py`

Remaining:
- Audit the official M6 requirements individually.
- Verify status transitions, evaluation visibility and result tracking.
- Test relevant edge cases and record evidence.

## M7 — Backend Jobs: Celery + Redis (10%)

**Status: [~] Partial**

Implemented and tested:
- Celery task wiring and worker connectivity.
- Four registered tasks:
  - `app.tasks.jobs.generate_monthly_report`
  - `app.tasks.jobs.ping`
  - `app.tasks.jobs.run_csv_export`
  - `app.tasks.jobs.send_daily_reminders`
- Controlled ping task execution.
- Monthly report task execution.
- Reminder task execution.
- CSV export job 5 completed and downloaded successfully.
- Queue-failure tests passed 4/4, including failed export status persistence.
- CSV export serialization was corrected to avoid detached SQLAlchemy
  instance errors by serializing job attributes inside the Flask app context.
- Celery Beat schedule configuration exists:
  - Daily reminders: 18:00 IST.
  - Monthly report: first day of the month, 08:00 IST.
- A temporary isolated 10-second scheduler test passed.

Remaining:
- Verify actual Beat-triggered task dispatch in the intended runtime.
- Complete the remaining Celery acceptance checks.
- Broaden reminder eligibility and exclusion tests.
- Verify monthly report content and edge cases.
- Broaden CSV export edge-case testing.
- Verify delivery integration when SMTP/webhook configuration is available.

External delivery:
- SMTP email and webhook delivery have not been verified because their
  configuration is not currently set up.

## M8 — API Performance Optimization and Redis Caching (5%)

**Status: [~] Partial**

Evidence:
- Redis connection verified.
- Cache read/write verified.
- TTL behavior verified.
- Commit-triggered cache invalidation verified.
- Admin dashboard cache lifecycle verified.
- Student examination cache lifecycle verified.
- Project-local Redis binaries are used through `scripts/start_redis.sh`.

Remaining:
- Compare the implementation against every official M8 requirement.
- Verify the expected API performance behavior and cache invalidation cases.
- Review time-dependent booking availability and stale-cache behavior.
- Record final acceptance evidence before marking complete.

Known limitation:
Student examination cache entries include time-dependent booking availability.
The 120-second TTL limits stale results but does not completely eliminate
possible stale results between database commits.

---

# PART B — INTERNAL ENGINEERING ROADMAP

This roadmap tracks implementation and verification work. Its step numbers
are independent of the official professor milestone numbers.

## Current engineering focus

Step 4 — Celery background job system acceptance testing.

## Roadmap checklist

- [x] STEP 1 — CREATE/VERIFY PROJECT PROGRESS SYSTEM
- [x] STEP 2 — AUDIT AND COMPLETE THE CORE APPLICATION
- [x] STEP 3 — REDIS CACHING IMPLEMENTATION AND CORE VERIFICATION
- [~] STEP 4 — CELERY BACKGROUND JOB SYSTEM
- [~] STEP 5 — DAILY REMINDER SYSTEM
- [~] STEP 6 — MONTHLY ACTIVITY REPORT
- [~] STEP 7 — ASYNCHRONOUS CSV EXPORT
- [ ] STEP 8 — SECURITY / VALIDATION / EDGE-CASE AUDIT
- [ ] STEP 9 — FULL TEST + DOCUMENTATION + VIVA
- [ ] STEP 10 — FINAL IIT MADRAS SUBMISSION AUDIT

## Completed engineering work

### Step 1 — Progress system
- `docs/PROGRESS.md` created and maintained as a project handover record.
- This document now also tracks the official professor milestones.

### Step 2 — Core application verification
- Core API verification: 31 passed, 0 failed.
- Coverage includes health, authentication, role permissions, admin,
  examiner and student functionality, bookings, evaluations, results
  and rescheduling.
- The test flow was corrected to avoid selecting a slot already filled
  earlier in the same test.
- No business rule was weakened to make the tests pass.

### Step 3 — Redis caching
- Redis connection, read/write and TTL verified.
- Commit-triggered invalidation verified.
- Admin dashboard and student examination cache lifecycles verified.
- Project-local Redis startup script checked with `bash -n`.

## Partially completed engineering work

### Step 4 — Celery background jobs
- Worker connectivity and task registration verified.
- Ping task executed successfully.
- Beat startup and temporary isolated scheduler test verified.
- Actual Beat-triggered dispatch remains pending.
- Remaining acceptance checks are outstanding.

### Step 5 — Daily reminders
- Reminder task executed.
- Current test dataset returned 16 eligible students and 0 examiners.
- Broader eligibility and exclusion testing remains pending.
- External delivery is not verified.

### Step 6 — Monthly activity report
- Monthly report task executed.
- Generated report:
  `backend/instance/reports/monthly-2026-10.html`
- Report content and edge-case verification remain pending.

### Step 7 — Asynchronous CSV export
- CSV export job 5 completed and downloaded successfully.
- Detached SQLAlchemy instance issue was fixed.
- Queue-failure tests passed 4/4, including failed export status persistence.
- More export edge-case testing remains pending.

## Step 8 — Security, validation and edge-case audit

Status: Partial — initial admin validation audit completed.

Completed:
- Added validation for admin examiner creation and updates.
- Added validation for admin student updates.
- Added regression tests in `backend/scripts/verify_admin_validation.py`.
- Focused validation tests: 15 passed, 0 failed.
- Core API verification: 31 passed, 0 failed.
- Migrated authentication from itsdangerous tokens to JWT.
- Added isolated JWT and RBAC regression tests in
  `backend/scripts/verify_jwt_auth.py`.
- JWT verification: 30 passed, 0 failed.
- Verified public registration cannot create Admin or Examiner accounts.
- Verified only Admin can create Examiner accounts.

Remaining:
- Authentication and authorization edge cases.
- Booking and slot concurrency/availability cases.
- Evaluation and result-state validation.
- Error responses and failure handling.
- Cache consistency and task failure behavior.

## Step 9 — Full testing, documentation and viva

Pending:
- Run the final relevant test suites.
- Record reproducible test commands and results.
- Update technical documentation.
- Prepare architecture, database, API, Redis and Celery explanations.
- Prepare a truthful AI-usage declaration as required by the professor.

## Step 10 — Final IIT Madras submission audit

Pending:
- Compare the complete project against the professor's submission checklist.
- Check source code and repository state.
- Prepare the required code ZIP.
- Prepare the 3–5 page project report.
- Prepare the project demonstration video.
- Include the mandatory AI usage declaration.
- Verify all required submission materials before final submission.

---

# PART C — IMPORTANT PROJECT FILES

## Backend
- `backend/app/__init__.py` — Flask application factory and initialization.
- `backend/app/models.py` — database models.
- `backend/app/auth.py` — authentication tokens and role protection.
- `backend/app/routes/admin.py` — admin routes.
- `backend/app/routes/examiner.py` — examiner routes.
- `backend/app/routes/student.py` — student routes.
- `backend/app/routes/auth.py` — authentication routes.
- `backend/app/services/booking_service.py` — booking logic.
- `backend/app/services/evaluation_service.py` — evaluation logic.
- `backend/app/services/rules.py` — application rules.
- `backend/app/tasks/jobs.py` — Celery background tasks.

## Frontend
- `frontend/src/` — Vue 3, Vue Router and Bootstrap 5 application.

## Infrastructure and scripts
- `scripts/start_redis.sh` — project-local Redis startup script.
- `requirements.txt` — Python dependencies.
- `.gitignore` — excludes virtual environments and local runtime artifacts.

## Project data and reports
- `backend/instance/emp.db` — existing SQLite database.
- `backend/instance/reports/` — generated report output.

## Official project documents
- `docs/Project_Statement.pdf`
- `docs/Project_Document.pdf`
- Professor-provided milestone instructions PDF.

---

# PART D — ENVIRONMENT AND KNOWN ISSUES

## Python environment
- Python 3.12.7.
- Correct project virtual environment: `.venv.emp`.
- Activate using:
  `source .venv.emp/bin/activate`
- Verify using:
  `which python`
- The older `.venv` points to another project and must not be used for EMP.

## Historical environment inspection

During the initial project inspection:
- Models, authentication, admin/examiner/student routes, booking and
  evaluation services, Vue Router and `.env` were inspected.
- Python 3.12.7 was confirmed.
- The earlier environment inspection recorded Flask 3, SQLAlchemy,
  Redis 5.1.1 and Celery 5.4.0.
- The existing SQLite database was found at `backend/instance/emp.db`.
- At that time, Redis binaries, Docker and Homebrew were not available
  on the system PATH. Redis was subsequently configured using
  project-local binaries.
- An attempt to inspect image-heavy official PDFs using `strings`
  was unsuccessful because the system Xcode Command Line Tools
  (`xcrun`) were not working.

## Redis and Celery
- Redis project-local binaries are used through `scripts/start_redis.sh`.
- Redis runs locally on port 6379 when started.
- Docker was not found during the earlier environment inspection.
- Celery emits a broker retry deprecation warning; this was non-fatal
  during the earlier tests.

## Known issues and limitations
1. Student examination cache contains time-dependent booking availability.
   The 120-second TTL reduces but does not eliminate possible staleness
   between database commits.
2. Reminder eligibility and exclusion cases need broader tests.
3. SMTP and webhook delivery are not configured or verified.
4. Actual Celery Beat-triggered dispatch still needs verification.
5. Report content and CSV export edge cases need further tests.
6. Earlier test runs emitted non-fatal deprecation warnings for
   `datetime.utcnow()` and SQLAlchemy `Query.get()`.

Do not treat these known limitations as resolved until tested.

---

# PART E — GIT AND CHANGE MANAGEMENT

Latest pushed commit before the current JWT changes:

`686291b feat: validate admin examiner and student updates`

Current Git position:
- Branch: `main`
- At the start of the JWT work, local `main` matched `origin/main`.
- JWT authentication, registration validation, dependency and test-script
  changes are currently uncommitted.
- Progress documentation is being updated to record verified work.
- Backup files are being retained and must not be staged.

Rules for future work:
1. Inspect `git status` before changing files.
2. Do not reset or delete the existing database.
3. Do not use destructive Git commands to repair ordinary issues.
4. Stage only reviewed files; avoid broad `git add .`.
5. Run relevant tests after each meaningful change.
6. Review `git diff --check` and the actual diff before committing.
7. Use clear, unique commit messages for completed professor milestones.
8. Push only after reviewing the commit and confirming the intended files.
9. Update this document after verified work, not before.

---

# PART F — OPTIONAL ENHANCEMENTS

The professor's instructions also identify recommended/optional enhancements:
- UI/UX and PWA features.
- Reports, charts and analytics.

These should not be represented as completed core milestones unless their
requirements have actually been implemented and tested.

---

# PART G — FINAL SUBMISSION CHECKLIST

- [ ] Official M0–M8 requirements individually audited.
- [ ] Required milestone commits and GitHub pushes verified.
- [ ] Database and application behavior tested.
- [ ] Authentication and role permissions tested.
- [ ] Admin functionality tested.
- [ ] Examiner functionality tested.
- [ ] Student booking functionality tested.
- [ ] Booking history and evaluation tracking tested.
- [ ] Celery and Redis acceptance tests completed.
- [ ] Security and edge-case audit completed.
- [ ] Final documentation prepared.
- [ ] Code ZIP prepared.
- [ ] 3–5 page project report prepared.
- [ ] Demonstration video prepared.
- [ ] Mandatory AI usage declaration prepared.
- [ ] Final repository and submission audit completed.

---

# EXACT NEXT ACTION

Continue with Step 4: complete Celery background-job acceptance testing.

Verify actual Beat-triggered dispatch, worker connectivity, task execution,
failure handling and relevant API behavior without resetting the database.

After that, complete the remaining reminder, monthly report and CSV export
acceptance checks. Update the corresponding official milestones only when
their professor-defined requirements have been verified.

## Milestone 7: Background Jobs Acceptance (2026-11-04)

### Implemented
- Redis broker and Celery worker integration.
- Celery Beat daily reminder and monthly report schedules.
- Student-triggered asynchronous examination-history CSV exports.
- Student-specific CSV authorization and dashboard completion notification.
- Recovery of the latest export across dashboard refresh/navigation.
- Upcoming booked-examination reminders for active students, including
  examination date, time, examiner, and instructions.
- Individual student reminder emails through configured SMTP.
- Monthly HTML reports with conducted examinations, distinct student
  participants, and distinct examiners involved.
- Monthly administrator report email delivery through configured SMTP.
- Delivery statuses for successful, skipped, and failed email attempts.

### Acceptance evidence
- Real Celery Beat -> Redis -> worker dispatch verified for both
  reminders and monthly reports using isolated test resources.
- Reminder eligibility and individual email construction tested.
- Monthly report statistics, HTML escaping, and email MIME content tested.
- Student CSV export tested with a real Celery worker and in the browser.
- Browser refresh recovery, navigation recovery, and actual booking
  CSV download verified.
- Final regression suite: 116 passed, 0 failed:
  background jobs 23, JWT authentication 30, admin validation 15,
  and admin milestone 3 tests 48.
- Python syntax and git diff whitespace checks passed.

### Configuration and remaining limitations
- SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM,
  and ADMIN_NOTIFY_EMAIL require valid deployment configuration.
- Real external SMTP inbox delivery has not been verified.
  Email delivery tests used mocked SMTP connections.
- With no SMTP_HOST, email delivery is explicitly skipped;
  it must not be reported as successful.
- The tested Beat schedules use Asia/Kolkata timezone; normal
  schedule configuration was unchanged during integration testing.
- A JWT signing-key length warning was observed in an isolated
  admin validation test; review signing-secret strength before deployment.
- Temporary acceptance databases and files were isolated from
  the existing EMP production-like database.

## Milestones 4 and 6: Combined Backend Acceptance (2026-11-04)

### Acceptance results
- Combined examiner, booking, and evaluation API suite:
  69 passed, 0 failed.
- Post-fix regression suites:
  - Background jobs: 23 passed, 0 failed.
  - JWT authentication: 30 passed, 0 failed.
  - Admin validation: 15 passed, 0 failed.
  - Admin M3 acceptance: 48 passed, 0 failed.
- Total across these suites: 185 passed, 0 failed.
- The combined acceptance script is maintained at
  backend/scripts/verify_m4_m6_acceptance.py.

### Verified workflows
- Role-based access to examiner APIs and dashboards.
- Examiner examination assignments and slot management.
- Slot-creation and editing restrictions.
- Examiner ownership and authorization checks.
- Student booking, cancellation, and valid rebooking.
- Automatic closure of full examination slots.
- Duplicate active booking prevention.
- Capacity restoration after cancellation.
- Examiner access to booked students and rubrics.
- Rubric-based evaluation and weighted marks calculation.
- Rejection of unauthorized or invalid evaluations.
- Completion status and examination history.
- Confidentiality of results before publication.
- Administrator result publication.
- Student-specific published results and feedback.

### Defect identified and resolved
- Original failure: a student could book the same examination
  again after their previous booking was completed.
- Root cause: duplicate-booking validation checked only
  bookings with status "booked".
- Fix: duplicate validation now considers both "booked"
  and "completed" statuses.
- Cancelled bookings remain eligible for legitimate rebooking
  while the booking window is open.
- The original failing assertion passed after the fix.

### Test safety
- Tests used temporary SQLite databases.
- Redis, Celery, and outgoing email were disabled.
- The existing EMP database was not modified.
- Temporary acceptance databases were removed.
- Existing backup files were preserved.

### Remaining acceptance work
- Browser-level examiner and student workflow verification.
- Actual examiner credential email-delivery verification.
- Additional edge-case testing for slot dates, invalid
  time ranges, and premature slot completion.
- Final requirement-by-requirement viva readiness review.

Backend/API acceptance has passed. This section does not
constitute full frontend or deployment acceptance.

## M4 + M6 Manual Browser Acceptance (2026-11-04)

### Test environment
- Vue frontend: local Vite development server.
- Flask backend: local isolated test instance.
- Temporary SQLite database and disposable test accounts.
- Redis and outgoing email disabled.
- Chrome manual testing performed by the project developer.
- Temporary test servers stopped after testing.

### Reported browser results
- Examiner slot management: 4 passed, 0 failed.
  - Existing slot displayed with Edit and Cancel actions.
  - Slot time edited and saved successfully.
  - Updated values persisted after page refresh.
  - New slot created and cancelled successfully.
- Student booking: 6 reported passed, 0 failed.
  - Available examination and slot displayed.
  - Booking created successfully.
  - Booking appeared in student history.
  - Duplicate-booking check reported passed;
    a second-slot browser scenario was not independently
    established by the single-bookable-slot fixture.
  - Booking cancellation succeeded.
  - Rebooking after cancellation succeeded.
- Examiner evaluation: 5 passed, 0 failed.
  - Booked student and rubric criteria displayed.
  - Theory 32/40 and Practical 48/60 submitted.
  - Total of 80/100 persisted after refresh.
  - Unpublished detailed marks remained hidden.
- Administrator publication: 5 passed, 0 failed.
  - Administrator located the examination.
  - Result publication succeeded.
  - Student opened the published results page.
  - Student saw 80/100 and both rubric scores.
  - Examiner remarks were visible.

### Summary
- 20 manual browser checks reported as passed.
- The previously completed automated backend suites
  contained 185 passed checks and 0 failures.
- The Vue production build passed after the slot UI update.
- These are separate test categories, not one automated suite.

### Verified frontend change
- frontend/src/views/examiner/ExaminerSlots.vue
- Added slot editing and cancellation actions.
- Preserved existing slot creation workflow.
- Existing backend authorization and booking-window
  restrictions remain in place.

### Remaining work
- Validate slot dates and start/end time ranges.
- Prevent inappropriate early evaluation and slot completion.
- Review whether results can be published prematurely.
- Implement secure examiner credential delivery.
- Verify the remaining milestone requirements before
  declaring full acceptance.

Browser workflow acceptance does not imply that every
business-rule, email-delivery, or deployment requirement
has been completed.

## M4 Slot Validation Regression (2026-11-04)

### Problem identified
An isolated API audit found seven input-validation gaps:
- Reversed slot start/end times accepted during creation.
- Equal slot start/end times accepted during creation.
- Malformed dates produced HTTP 500.
- Malformed times produced HTTP 500.
- Past slot dates accepted during creation.
- Reversed times accepted during updates.
- Malformed update times produced HTTP 500.

### Correction implemented
- Updated backend/app/routes/examiner.py.
- Added strict date and time parsing.
- Added shared create/update schedule validation.
- Rejected equal and reversed time ranges.
- Rejected slot dates before the server's current date.
- Returned HTTP 400 for malformed schedule inputs.
- Validated updates before modifying slot fields.
- Added capacity validation for malformed input.

### Isolated regression verification
New test:
backend/scripts/verify_slot_validation.py

Results:
- Original seven invalid-input cases: all rejected.
- Invalid creations did not persist.
- Invalid update capacity rejected before changes.
- Rejected updates preserved original slot data.
- Valid slot creation continued to work.
- Valid slot editing continued to work.

Slot-validation regression: 12 passed, 0 failed.

### Complete automated regression results
- M4 + M6 acceptance: 69 passed.
- Slot-validation regression: 12 passed.
- JWT authentication: 30 passed.
- Admin validation: 15 passed.
- M3 admin acceptance: 48 passed.
- Background-job acceptance: 23 passed.

Total: 197 passed, 0 failed.

The isolated tests used temporary SQLite databases
and did not require production Redis, Celery or SMTP
services. Successful mock or isolated tests do not
constitute live deployment verification.

### Remaining work
- Define and enforce appropriate evaluation timing.
- Prevent premature slot completion.
- Define restrictions for early result publication.
- Review server-local versus UTC date handling.
- Implement secure examiner credential delivery.
- Complete remaining deployment and integration checks.

This validation acceptance does not constitute
final acceptance of all examination business rules.

## M4 + M6 Premature Slot Completion Guard (2026-11-04)

### Problem identified
The examiner completion endpoint previously allowed an
examiner to mark a future examination slot completed
before its scheduled end time.

### Correction implemented
- Updated backend/app/routes/examiner.py.
- Examiner ownership validation remains in place.
- The endpoint compares the current UTC time against
  the slot's stored date and end time.
- Premature completion is rejected with HTTP 400.
- Rejected completion leaves the slot status unchanged.
- Completion is still permitted after the scheduled end time.

### Regression testing
Updated backend/scripts/verify_m4_m6_acceptance.py.

Additional checks:
- Future slot completion is rejected with HTTP 400.
- Rejected early completion preserves slot status.

The isolated acceptance fixture changes the temporary
slot date to simulate an examination that has occurred,
then verifies that completion succeeds.

### Automated test results
- M4 + M6 acceptance: 71 passed.
- Slot validation: 12 passed.
- JWT authentication: 30 passed.
- Admin validation: 15 passed.
- M3 admin acceptance: 48 passed.
- Background jobs: 23 passed.

Total: 199 passed, 0 failed.

Tests were run using isolated test environments.
This is not live deployment verification.

### Remaining examination lifecycle work
- Prevent inappropriate evaluation before an exam occurs.
- Define and enforce result-publication prerequisites.
- Determine whether completing a slot must require
  evaluation of every non-cancelled booking.
- Standardize slot timezone and date interpretation.
- Implement secure examiner credential email delivery.

The completion guard assumes stored slot date/time
values represent UTC. A consistent timezone policy
has not yet been established.

This checkpoint does not constitute full M4 + M6
milestone sign-off.

## M4 + M6 Premature Evaluation Guard (2026-11-04)

### Problem identified
The examiner evaluation service previously allowed marks
to be submitted before the student's scheduled
examination slot had ended.

### Correction implemented
- Updated backend/app/services/evaluation_service.py.
- Preserved existing examiner ownership checks.
- Preserved cancelled-booking protection.
- Added a scheduled slot end-time check.
- Evaluation before the scheduled end is rejected
  with HTTP 400.
- Rejected evaluation creates no evaluation record.
- Rejected evaluation preserves the booking status.
- Valid evaluation remains available after the slot ends.

### Regression testing
Updated backend/scripts/verify_m4_m6_acceptance.py.

New checks:
- Future examination evaluation rejected.
- Rejected submission creates no evaluation record.
- Rejected submission preserves booked status.

The acceptance fixture simulates a completed examination
by changing the slot date in its isolated temporary
SQLite database before exercising the existing
rubric-based evaluation workflow.

The earlier premature slot-completion regression
remains active and passes.

### Complete automated verification
- M4 + M6 acceptance: 74 passed.
- Slot-validation regression: 12 passed.
- JWT authentication: 30 passed.
- Admin validation: 15 passed.
- M3 admin acceptance: 48 passed.
- Background-job acceptance: 23 passed.

Total: 202 passed, 0 failed.

Tests used isolated environments. These results
do not constitute production deployment verification.

### Remaining requirements
- Define and enforce appropriate result-publication
  prerequisites.
- Determine whether all active bookings must be
  evaluated before a slot is completed.
- Standardize timezone handling for examination slots.
- Implement secure examiner credential email delivery.
- Complete final integration and deployment checks.

The evaluation and completion guards currently interpret
stored slot date/time values as UTC without timezone
information. This convention requires review.

Full M4 + M6 milestone acceptance remains pending.

## M3 + M4/M6 Result Publication Safeguard (2026-11-04)

### Problem identified
The administrator publication endpoint previously
allowed results to be published without validating
whether examination slots had ended or whether any
submitted evaluations existed.

### Correction implemented
Updated backend/app/routes/admin.py.

- Administrator-only authorization remains in place.
- Publication requires at least one non-cancelled slot.
- All non-cancelled examination slots must have
  reached their scheduled end time.
- Publication requires at least one submitted
  evaluation belonging to a non-cancelled booking
  in a non-cancelled slot for that examination.
- Invalid publication attempts return HTTP 400.
- Rejected requests leave results_published unchanged.
- Eligible publication continues to succeed.

### Regression testing
Updated:
- backend/scripts/verify_admin_m3.py
- backend/scripts/verify_m4_m6_acceptance.py

M3 now verifies:
- Future-slot publication is rejected.
- Rejected publication preserves unpublished state.
- Publication without submitted evaluations is rejected.
- Empty-publication rejection preserves unpublished state.
- Valid publication succeeds using an evaluation
  created in the temporary acceptance database.

M4/M6 now verifies:
- Publication is rejected while another examination
  slot is still scheduled for the future.
- Rejected publication preserves unpublished state.
- Publication succeeds after the remaining slot
  is moved into the past in the disposable test fixture.

The M3 fixture removes its temporary evaluation after
the successful-publication assertion to preserve the
existing deletion-test sequence.

### Complete automated verification
- M3 admin acceptance: 52 passed.
- M4 + M6 acceptance: 76 passed.
- Slot validation: 12 passed.
- JWT authentication: 30 passed.
- Admin validation: 15 passed.
- Background jobs: 23 passed.

Total: 208 passed, 0 failed.

All six suites were executed successfully in their
previously verified isolated test environments.
This is not live deployment verification.

### Remaining publication and lifecycle decisions
- Determine whether every non-cancelled booking must
  be evaluated before results can be published.
- Decide whether evaluations must become immutable
  after publication.
- Define behavior for repeated publication attempts.
- Determine whether slot completion requires all
  applicable student evaluations.
- Standardize slot timezone and date interpretation.
- Implement secure examiner credential email delivery.
- Complete final integration and deployment checks.

The current publication rule permits partial results
provided that all non-cancelled slots have ended and
at least one eligible submitted evaluation exists.

The timing comparisons currently interpret stored
slot date/time values as naive UTC values.
A consistent timezone policy remains outstanding.

This checkpoint does not constitute complete
M4 + M6 milestone sign-off.

## M4 + M6 Published Evaluation Integrity Guard (2026-11-04)

### Problem identified
Previously, an examiner could resubmit an existing
evaluation after examination results had been published.

This could overwrite marks, remarks and rubric items
that were already visible to students.

### Correction implemented
Updated backend/app/services/evaluation_service.py.

- Preserved examiner ownership validation.
- Preserved cancelled-booking protection.
- Preserved examination end-time validation.
- Existing evaluations can be corrected while
  results remain unpublished.
- Existing evaluations cannot be modified after
  their examination results are published.
- Rejected modifications return HTTP 400.
- Rejected modifications do not overwrite marks,
  remarks, rubric items or booking status.

The current guard locks existing evaluations only.
Creating an initial evaluation after partial publication
remains permitted and requires a separate policy decision.

### Regression testing
Updated backend/scripts/verify_m4_m6_acceptance.py.

Six new checks:
- Unpublished evaluation correction accepted.
- Corrected unpublished evaluation persisted.
- Original unpublished evaluation restored.
- Restored evaluation persisted.
- Published evaluation correction rejected.
- Published marks, remarks, rubric items and
  booking status remained unchanged.

The tests use an isolated temporary SQLite database.

### Complete automated verification
- M4 + M6 acceptance: 82 passed.
- M3 admin acceptance: 52 passed.
- Slot validation: 12 passed.
- JWT authentication: 30 passed.
- Admin validation: 15 passed.
- Background jobs: 23 passed.

Total: 214 passed, 0 failed.

All six isolated backend suites passed.
These checks do not constitute live deployment verification.

### Remaining result-integrity work
- Define whether previously unevaluated students may
  receive initial evaluations after publication.
- Prevent inappropriate rubric creation, modification
  or deletion after results are published.
- Decide whether every non-cancelled booking must
  be evaluated before publication.
- Define repeated publication behavior.
- Decide whether slot completion requires all
  applicable student evaluations.
- Standardize timezone handling.
- Implement secure examiner credential email delivery.
- Complete final integration and deployment checks.

The current evaluation, completion and publication
timing safeguards use naive UTC comparisons.
The project still needs a consistent timezone policy.

Final M4 + M6 milestone sign-off remains pending.

## M3 Published Rubric Integrity Guard (2026-11-04)

### Problem identified
Administrators could create, modify or delete examination
rubrics after results had been published.

Published evaluation items reference rubric criteria.
Changes to those criteria could compromise the integrity
and interpretation of student results.

### Correction implemented
Updated backend/app/routes/admin.py.

- Creating rubrics after publication returns HTTP 400.
- Updating rubrics after publication returns HTTP 400.
- Deleting rubrics after publication returns HTTP 400.
- Existing rubric records remain unchanged.
- Published rubric details remain readable.
- Rubric creation and updates before publication
  retain their existing behavior.
- Valid rubric deletion before publication remains allowed.

The three mutation endpoints now check the
parent examination's results_published flag.

### Regression testing
Updated backend/scripts/verify_admin_m3.py.

- Preserved the original rubric deletion check by
  moving it before publication using a temporary
  rubric in the isolated database.
- Added verification that a disposable rubric can
  be created before publication.
- Verified published rubric creation is rejected.
- Verified published rubric update is rejected.
- Verified published rubric deletion is rejected.
- Verified published rubric values are unchanged.
- Verified published rubric count is unchanged.
- Verified published rubrics remain readable.

M3 acceptance increased from 52 to 59 checks.

### Full backend regression
- M3 admin acceptance: 59 passed.
- M4 + M6 acceptance: 82 passed.
- Slot validation: 12 passed.
- JWT authentication: 30 passed.
- Admin validation: 15 passed.
- Background jobs: 23 passed.

Total: 221 passed, 0 failed.

All six isolated backend verification suites passed.
This does not constitute live deployment verification.

### Remaining integrity and lifecycle work
- Decide whether all active bookings must be evaluated
  before result publication.
- Decide whether previously unevaluated students can
  receive initial evaluations after publication.
- Define behavior for repeated publication requests.
- Decide whether slot completion requires evaluation
  of all applicable bookings.
- Standardize timezone handling.
- Implement secure examiner credential email delivery.
- Complete final integration and deployment checks.

Final M4 + M6 milestone sign-off remains pending.

## M4 + M6 Complete Result Finalization (2026-11-04)

### Problem identified
The publication endpoint previously allowed results
to be published when only one student had a submitted
evaluation, even if other active bookings were unevaluated.

It was also possible to create a first evaluation
or a new booking after results had been published.

### Correction implemented

Updated backend/app/routes/admin.py:

- Publication requires at least one eligible
  submitted evaluation.
- Every non-cancelled booking belonging to a
  non-cancelled examination slot must have an
  evaluation with status submitted.
- Incomplete active evaluations block publication.
- Cancelled bookings are excluded from completeness.
- Rejected publication preserves the previous
  publication state.

Updated backend/app/services/evaluation_service.py:

- All evaluation submissions are rejected after
  publication, including first-time evaluations.
- Existing published evaluation corrections
  remain prohibited.
- Unpublished evaluation corrections remain allowed.

Updated backend/app/services/booking_service.py:

- New student bookings are rejected after
  examination results are published.
- Existing duplicate-booking protection is preserved.

### Regression testing

Updated backend/scripts/verify_m4_m6_acceptance.py.

New checks verify:

- Completed bookings cannot be rebooked before publication.
- The prepublication duplicate-booking rule still works.
- Incomplete evaluations prevent publication.
- Rejected incomplete publication preserves the state.
- The second active booking can be evaluated.
- The second evaluation persists successfully.
- Both eligible students receive their own results.
- Cancelled booking history is excluded from results.
- New bookings after publication are rejected.
- Rejected late bookings create no records.
- First evaluations after publication are rejected.
- Rejected late evaluations preserve database state.

Synthetic legacy-booking fixtures are created and
removed only within the isolated temporary database.

M4 + M6 acceptance increased from 82 to 93 checks.

### Full backend regression

- M4 + M6 acceptance: 93 passed.
- M3 admin acceptance: 59 passed.
- Slot validation: 12 passed.
- JWT authentication: 30 passed.
- Admin validation: 15 passed.
- Background jobs: 23 passed.

Total: 232 passed, 0 failed.

All six isolated backend verification suites passed.
Existing EMP databases and external services
were not used by the isolated acceptance tests.

This is not live deployment verification.

### Remaining lifecycle work

- Define behavior for repeated result publication.
- Examine administrative rescheduling and cancellation
  after publication.
- Determine whether slot completion must require
  evaluation of all eligible bookings.
- Review whether examination metadata can be changed
  after publication.
- Standardize timezone handling across examination
  dates, slot times and evaluation timestamps.
- Implement secure examiner credential email delivery.
- Complete final integration and deployment checks.

Complete automated verification is not equivalent
to full M4 + M6 milestone sign-off.

## M3 Published Examination Finalization (2026-11-05)

### Problem identified

Administrators could update examination metadata
and change examination status after results were
published.

Repeated publication requests also re-entered
the initial publication validation rather than
explicitly handling already-published results.

### Correction implemented

Updated backend/app/routes/admin.py.

- Examination metadata updates are rejected with
  HTTP 400 after publication.
- Examination status changes are rejected with
  HTTP 400 after publication.
- Repeated publication requests return HTTP 200
  with an already-published message.
- Repeated publication does not commit changes
  or repeat initial publication validation.
- Normal examination updates before publication
  remain available.
- Existing rubric and evaluation publication
  protections are preserved.

### Regression testing

Updated backend/scripts/verify_admin_m3.py.

Added six checks:

- Repeated publication returns idempotent success.
- Repeated publication preserves existing results.
- Published examination metadata changes are rejected.
- Published examination status changes are rejected.
- Published examination metadata and status stay unchanged.
- Repeated publication skips initial validation.

The repeated-publication tests also exercise a
temporary evaluation fixture removed directly from
the isolated acceptance database.

That cleanup is test-only behavior, not an
application endpoint or an authorization to
delete published evaluations.

M3 acceptance increased from 59 to 65 checks.

### Full backend regression

- M3 admin acceptance: 65 passed.
- M4 + M6 acceptance: 93 passed.
- Slot validation: 12 passed.
- JWT authentication: 30 passed.
- Admin validation: 15 passed.
- Background jobs: 23 passed.

Total: 238 passed, 0 failed.

All six isolated backend verification suites passed.
This does not constitute live deployment verification.

### Remaining integrity and lifecycle work

- Prevent booking cancellation after publication.
- Prevent administrative booking rescheduling and
  examiner reassignment after publication.
- Review examiner assignment creation and deletion
  for published examinations.
- Prevent unintended slot mutations after publication.
- Decide whether slot completion should require all
  eligible evaluations to be submitted.
- Standardize timezone handling across examination
  windows, slots, and evaluation timestamps.
- Complete secure examiner credential delivery.
- Perform final integration and deployment checks.

Final M4 + M6 milestone sign-off remains pending.

## M4 + M6 Published Booking Integrity (2026-11-05)

### Problem identified

The booking service did not explicitly prohibit
student cancellation or administrative booking
movement after examination results were published.

Administrative rescheduling and examiner reassignment
share the same booking movement service.

Post-publication changes to booking records or seat
availability could undermine finalized examination
history.

### Correction implemented

Updated backend/app/services/booking_service.py.

- Student cancellation is rejected after publication.
- Administrative booking rescheduling is rejected
  after publication.
- Examiner reassignment through booking movement is
  rejected after publication.
- Published examination booking records are preserved.
- Rejected operations do not change slot seat counts.
- Existing cancellation and rescheduling behavior
  before publication remains available.

These safeguards complement the earlier controls
against creating new bookings or submitting
evaluations after publication.

### Regression testing

Updated backend/scripts/verify_m4_m6_acceptance.py.

Added six checks:

- Published student cancellation is rejected.
- Rejected cancellation preserves database state.
- Published admin rescheduling is rejected.
- Rejected rescheduling preserves database state.
- Published admin examiner reassignment is rejected.
- Rejected reassignment preserves database state.

The tests use a synthetic pending booking in the
isolated temporary SQLite database.

The synthetic booking is removed within that test
fixture. No live examination data is modified.

M4 + M6 acceptance increased from 93 to 99 checks.

### Full backend regression

- M4 + M6 acceptance: 99 passed.
- M3 admin acceptance: 65 passed.
- Slot validation: 12 passed.
- JWT authentication: 30 passed.
- Admin validation: 15 passed.
- Background jobs: 23 passed.

Total: 244 passed, 0 failed.

All six isolated backend verification suites passed.
This does not constitute live deployment verification.

### Remaining integrity and lifecycle work

- Protect examiner assignment creation and deletion
  after examination results are published.
- Prevent unintended slot creation, updates,
  cancellation, and completion after publication.
- Decide whether slot completion should require
  submitted evaluations for every eligible booking.
- Standardize timezone handling throughout the
  examination and booking lifecycle.
- Complete secure examiner credential delivery.
- Perform final integration and deployment checks.

Final M4 + M6 milestone sign-off remains pending.

## M3 Published Examiner Assignment Integrity (2026-11-05)

### Problem identified

Administrative examiner assignment creation and
deletion remained possible after examination
results were published.

These operations could modify the assignment
history of an already finalized examination.

### Correction implemented

Updated backend/app/routes/admin.py.

- Examiner assignment creation is rejected with
  HTTP 400 after examination result publication.
- Examiner assignment deletion is rejected with
  HTTP 400 after publication.
- Existing examiner assignments remain readable.
- Legitimate assignment management before
  publication remains available.
- Rejected assignment mutations preserve the
  examination's assignment records.

The publication guards complement the existing
published examination metadata, evaluation,
rubric, and booking protections.

### Regression testing

Updated backend/scripts/verify_admin_m3.py.

The existing successful assignment deletion test
was moved before publication. The assignment is
then restored for the publication scenario.

Six additional checks were introduced:

- Restore examiner assignment before publication.
- Published examiner assignments remain readable.
- Published assignment creation is rejected.
- Rejected assignment creation preserves records.
- Published assignment deletion is rejected.
- Rejected assignment deletion preserves records.

The tests use the isolated M3 temporary SQLite
database and do not modify live examination data.

M3 acceptance increased from 65 to 71 checks.

### Full backend regression

- M3 admin acceptance: 71 passed.
- M4 + M6 acceptance: 99 passed.
- Slot validation: 12 passed.
- JWT authentication: 30 passed.
- Admin validation: 15 passed.
- Background jobs: 23 passed.

Total: 250 passed, 0 failed.

All six isolated backend verification suites passed.
This does not constitute live deployment verification.

### Remaining integrity and lifecycle work

- Prevent slot creation after result publication.
- Prevent slot modification and cancellation after
  publication.
- Prevent unintended slot completion after
  publication.
- Review evaluation completeness requirements
  for marking slots completed.
- Standardize timezone handling across
  examination and booking lifecycle operations.
- Complete secure examiner credential delivery.
- Perform final integration and deployment checks.

Final M4 + M6 milestone sign-off remains pending.

## M4 Published Slot Integrity (2026-11-05)

### Problem identified

Slot creation, updating, and cancellation did not
explicitly check examination result publication.

Published examinations require immutable slot
schedules and seat records.

### Safeguards implemented

Updated backend/app/services/rules.py and
backend/app/routes/examiner.py.

- Block slot creation after result publication.
- Block slot updates after result publication.
- Block slot cancellation after result publication.
- Disable slot creation and editing permissions
  for published examinations.
- Preserve read-only access to existing slots.
- Preserve normal prepublication slot operations.

### Acceptance testing

Updated backend/scripts/verify_m4_m6_acceptance.py.

Eight additional checks cover published slot
permissions, three rejected mutation operations,
database preservation for each rejected operation,
and continued read-only slot access.

M4 + M6 acceptance: 107 passed, 0 failed.

### Full backend regression

- M4 + M6 acceptance: 107 passed.
- M3 admin acceptance: 71 passed.
- Slot validation: 12 passed.
- JWT authentication: 30 passed.
- Admin validation: 15 passed.
- Background jobs: 23 passed.

Total: 258 passed, 0 failed.

All six isolated verification suites passed.
This is not live deployment verification.

### Follow-up work

- Prevent unintended slot completion after publication.
- Review evaluation completeness before slot completion.
- Relocate successful slot-completion acceptance tests
  to a prepublication scenario.
- Standardize timezone-aware date handling.
- Review JWT key configuration and test warnings.
- Verify Redis integration with services available.
- Complete integration and deployment verification.

Final M4 + M6 milestone sign-off remains pending.

## M4/M6 Slot Completion Integrity (2026-11-08)

### Problem

Slot completion previously allowed changes to booking statuses
without independently verifying submitted evaluations.
It also allowed completion after results were published.

### Implementation

Updated:
- backend/app/routes/examiner.py
- backend/app/services/booking_service.py
- backend/scripts/verify_m4_m6_acceptance.py

Safeguards:
- Reject slot completion after result publication.
- Reject repeated completion of completed slots.
- Reject completion of cancelled slots.
- Require submitted evaluations for all non-cancelled bookings.
- Preserve slot and booking records after rejected completion.
- Preserve examiner ownership and scheduled-end validations.
- Allow valid slot completion before publication.

### Regression verification

Eight additional M4/M6 acceptance checks cover
incomplete evaluations, repeated completion,
published completion and database state preservation.

Existing successful completion tests were relocated
before result publication.

### Full backend verification

- M4 + M6 acceptance: 115 passed.
- M3 admin acceptance: 71 passed.
- Slot validation: 12 passed.
- JWT authentication: 30 passed.
- Admin validation: 15 passed.
- Background jobs: 23 passed.

Total: 266 passed, 0 failed.

All six isolated backend test suites passed.

### Remaining work

- Review UTC datetime deprecation warnings.
- Investigate Redis connection warnings.
- Review JWT key-length configuration.
- Complete additional lifecycle edge-case testing.
- Perform frontend/backend integration verification.
- Complete deployment readiness checks.

Live deployment verification and final project
sign-off remain pending.

## Datetime Offset Normalization (2026-11-08)

### Problem identified

Examination date parsing accepted explicit timezone
offsets but returned timezone-aware datetime objects.

Existing SQLAlchemy examination window fields use
timezone-naive DateTime values, and scheduling rules
compare them against naive UTC timestamps.

This inconsistency could result in incorrect time
interpretation or incompatible datetime comparisons.

### Fix implemented

Updated backend/app/services/rules.py.

- Preserve legacy naive datetime inputs as naive UTC.
- Preserve existing handling of UTC Z inputs.
- Convert offset-aware inputs to UTC.
- Remove timezone information after UTC conversion
  to preserve the existing naive UTC database contract.
- Preserve invalid and empty input behavior.
- No database schema changes were introduced.

### New regression coverage

Added backend/scripts/verify_datetime_contract.py.

Eighteen checks cover:
- Naive UTC inputs.
- UTC Z inputs.
- Positive and negative timezone offsets.
- Explicit UTC offsets.
- Microsecond preservation.
- Previous-day and next-day UTC conversions.
- Invalid, empty and missing input.
- Examination slot-creation boundaries.
- Slot-modification and booking-start boundaries.

### Full backend regression

- Datetime contract: 18 passed.
- M4 + M6 acceptance: 115 passed.
- M3 admin acceptance: 71 passed.
- Slot validation: 12 passed.
- JWT authentication: 30 passed.
- Admin validation: 15 passed.
- Background jobs: 23 passed.

Total: 284 passed, 0 failed.

All seven verification suites passed.

### Remaining work

- Standardize frontend date/time interpretation.
- Review timezone semantics for slot date/time fields.
- Migrate deprecated datetime.utcnow() usage safely.
- Review Redis integration warnings.
- Review JWT secret configuration.
- Perform frontend/backend integration testing.
- Complete deployment readiness verification.

Live integration and final project sign-off
remain pending.

---

## Submission Evidence Checkpoint (2026-11-14)

This is an evidence snapshot, not final academic sign-off.
Do not change M3-M8 from Partial until each requirement
has been individually reviewed.

### Verified GitHub state

- Repository: 22f2001349/EMP
- Visibility: private
- MADII-cs2006: write permission
- Branch: main
- Latest published commit at checkpoint: 8232789
- Git working tree clean

### Recently verified changes

- 659b969: secure examiner email invitations
- 6e99d7e: core evaluation and publication tests
- 8232789: self-isolating core verification database
- Browser invitation creation passed with mocked SMTP
- Browser activation, login and one-time-token replay passed
- Real SMTP submission was accepted in a separate test
- Vue production build passed

### Recent automated test results

- Examiner invitation: 8/8
- JWT authentication: 30/30
- Admin validation: 15/15
- Admin M3 acceptance: 71/71
- Core verification: 32/32
- Total across these five suites: 156/156

These results are a selected regression checkpoint, not
a claim of complete official requirement coverage.

### Submission work still to verify

- Complete requirement-by-requirement M0-M8 acceptance
- Reconcile old milestone statuses with current test evidence
- Verify remaining M7 email-delivery acceptance cases
- Review M8 cache expiry, refresh and consistency coverage
- Finish security and frontend integration audit
- Prepare final source-code ZIP
- Prepare the 3-5 page project report PDF
- Record the 3-10 minute demonstration video
- Make the Google Drive video accessible by link
- Include the video URL and mandatory AI usage
  percentage declaration in the report PDF
- Complete final viva-portal submission checks

### Safety

- Normal EMP database and backups were preserved
- Core verification now uses temporary SQLite
- No deployment or final submission sign-off claimed

## M7/M8 Infrastructure Verification (2026-11-14)

This is an updated evidence record, not final academic
milestone sign-off. Previous milestone status entries
remain unchanged.

### Published code checkpoint

- Repository: 22f2001349/EMP
- Branch: main
- Published commit: 378f7d2
- Fix: refresh cached student booking availability
- Permanent test: backend/scripts/verify_cache_freshness.py

### M7: Background jobs

Verified focused checks:

- Background job acceptance: 23/23.
- Reminder email formatting: 14/14.
- Monthly report IST boundaries: 14/14.
- Reminder eligibility and timezone cases: 15/15.
- Student/admin CSV timezone compatibility: 23/23.
- Total: 89/89, zero failed checks.

Earlier engineering records document an isolated
real Celery Beat -> Redis -> worker integration test
and asynchronous CSV export through a real worker.

External recipient inbox delivery remains unverified.
Mocked SMTP tests do not establish real delivery.
Final M7 requirement reconciliation remains pending.

### M8: Redis caching

Verified checks:

- Simulated Redis acceptance: 25/25.
- Separate real Redis instance: 15/15.
- Permanent cache-freshness regression: 14/14.
- Total: 54/54, zero failed checks.

Verified capabilities include cache hits, JSON storage,
TTL expiry, role protection, commit-triggered invalidation,
cache repopulation, graceful Redis outage handling,
and separate filtered examination-listing cache keys.

### Resolved booking-availability freshness issue

Step 219 reproduced outdated booking_open flags when
a booking window opened or closed during the 120-second
cache TTL.

Commit 378f7d2 corrects this for the student examination
listing by recalculating booking_open from cached examination
metadata on each cached response, without additional
database queries.

The original cached snapshot is preserved.
Permanent regression: 14/14 passed.

The earlier booking_open freshness limitation documented
in this progress file is superseded for this endpoint.
Actual booking requests remain independently subject to
server-side booking-window validation.

### Broad regression evidence

Nine selected suites passed: 326/326, zero failures.

- Cache freshness: 14
- Core functionality: 32
- M3 administration: 71
- M4/M6 acceptance: 115
- JWT authentication: 30
- Admin validation: 15
- Background jobs: 23
- Examiner invitations: 8
- Datetime contracts: 18

These counts overlap with focused M7/M8 checks.
Do not add them as independent total assertions.

### Remaining submission requirements

- Complete official M0-M8 acceptance reconciliation.
- Finish security and frontend integration reviews.
- Review external SMTP inbox delivery.
- Complete final deployment-readiness assessment.
- Prepare source-code ZIP, report PDF, and demo video.
- Include accessible video URL and mandatory AI usage
  percentage declaration in the final report.
- Complete final viva-portal submission checks.

Normal project database and Redis data were preserved
during these focused tests. Milestone status entries
remain unchanged pending final requirement review.
