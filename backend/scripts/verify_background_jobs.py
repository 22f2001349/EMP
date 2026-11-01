"""Isolated Celery/background-job acceptance tests for EMP."""

import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
import csv

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# All persistent test data stays inside this temporary directory.
TEMP_DIR = tempfile.TemporaryDirectory(prefix="emp-background-jobs-")
TEST_ROOT = Path(TEMP_DIR.name)
DATABASE_PATH = TEST_ROOT / "background_jobs_test.db"

os.environ["DATABASE_URL"] = f"sqlite:///{DATABASE_PATH}"
os.environ["SEED_DEMO"] = "0"
os.environ["SECRET_KEY"] = "isolated-background-jobs-test-secret"
os.environ["ADMIN_EMAIL"] = "admin@jobs-test.local"
os.environ["ADMIN_PASSWORD"] = "JobsTestAdmin@123"
os.environ["REDIS_URL"] = "redis://127.0.0.1:1/0"
os.environ["REMINDER_WEBHOOK_URL"] = ""
os.environ["SMTP_HOST"] = ""

from config import Config

# Redirect generated files away from the real EMP instance directory.
Config.EXPORT_DIR = TEST_ROOT / "exports"
Config.REPORT_DIR = TEST_ROOT / "reports"
Config.LOG_DIR = TEST_ROOT / "logs"

# Prevent test database commits from touching the real Redis cache.
import app.cache
app.cache.invalidate_app_cache = lambda: None

from app import create_app
from app.models import db, User, ExportJob
from app.tasks.jobs import (
    send_daily_reminders,
    generate_monthly_report,
    run_csv_export,
    ping,
)

app = create_app()
app.config["TESTING"] = True
client = app.test_client()

results = []


def check(name, condition, detail=""):
    passed = bool(condition)
    results.append((passed, name))
    suffix = f" - {detail}" if detail else ""
    print(f"[{'PASS' if passed else 'FAIL'}] {name}{suffix}")


def fake_success(*args, **kwargs):
    class FakeResult:
        id = "isolated-test-task-id"
    return FakeResult()


def fake_failure(*args, **kwargs):
    raise RuntimeError("simulated broker unavailable")


try:
    with app.app_context():
        db.create_all()

        admin = User.query.filter_by(email="admin@jobs-test.local").first()
        check("isolated admin account created", admin is not None)

        login = client.post(
            "/api/auth/login",
            json={
                "email": "admin@jobs-test.local",
                "password": "JobsTestAdmin@123",
            },
        )
        token = (login.get_json() or {}).get("token")
        headers = {"Authorization": f"Bearer {token}"}
        check("isolated admin login", login.status_code == 200 and bool(token))

        # Task registration and basic ping.
        check("ping task registered", ping.name == "app.tasks.jobs.ping")
        check(
            "reminder task registered",
            send_daily_reminders.name == "app.tasks.jobs.send_daily_reminders",
        )
        check(
            "monthly report task registered",
            generate_monthly_report.name == "app.tasks.jobs.generate_monthly_report",
        )
        check(
            "CSV export task registered",
            run_csv_export.name == "app.tasks.jobs.run_csv_export",
        )
        check(
            "ping task returns expected result",
            ping.run() == {"ok": True, "message": "celery-pong"},
        )

        # Reminder queue success and simulated broker failure.
        with patch.object(send_daily_reminders, "delay", side_effect=fake_success):
            response = client.post("/api/admin/jobs/reminders", headers=headers)
        data = response.get_json() or {}
        check(
            "reminder queue success returns 202",
            response.status_code == 202
            and data.get("task_id") == "isolated-test-task-id",
        )

        with patch.object(send_daily_reminders, "delay", side_effect=fake_failure):
            response = client.post("/api/admin/jobs/reminders", headers=headers)
        check(
            "reminder broker failure returns 503",
            response.status_code == 503
            and "Could not queue reminder job" in (response.get_json() or {}).get("error", ""),
        )

        # Monthly report queue success and simulated broker failure.
        with patch.object(generate_monthly_report, "delay", side_effect=fake_success):
            response = client.post(
                "/api/admin/jobs/monthly-report",
                json={"year": 2026, "month": 10},
                headers=headers,
            )
        data = response.get_json() or {}
        check(
            "monthly report queue success returns 202",
            response.status_code == 202
            and data.get("task_id") == "isolated-test-task-id",
        )

        with patch.object(generate_monthly_report, "delay", side_effect=fake_failure):
            response = client.post(
                "/api/admin/jobs/monthly-report",
                json={"year": 2026, "month": 10},
                headers=headers,
            )
        check(
            "monthly report broker failure returns 503",
            response.status_code == 503,
        )

        # Invalid export type must be rejected.
        response = client.post(
            "/api/admin/exports",
            json={"export_type": "invalid-type"},
            headers=headers,
        )
        check("invalid export type returns 400", response.status_code == 400)

        # Successful export queueing.
        with patch.object(run_csv_export, "delay", side_effect=fake_success):
            response = client.post(
                "/api/admin/exports",
                json={"export_type": "examinations"},
                headers=headers,
            )
        data = response.get_json() or {}
        job_data = data.get("job") or {}
        export_job_id = job_data.get("id")

        check(
            "valid export queue returns 202",
            response.status_code == 202
            and bool(export_job_id)
            and data.get("task_id") == "isolated-test-task-id",
        )

        # Actually execute the CSV task against the temporary database.
        if export_job_id:
            task_result = run_csv_export.run(export_job_id)
            db.session.expire_all()
            job = db.session.get(ExportJob, export_job_id)

            check(
                "CSV task completes successfully",
                task_result.get("ok") is True
                and task_result.get("status") == "completed"
                and job is not None
                and job.status == "completed",
            )

            response = client.get(
                f"/api/admin/exports/{export_job_id}",
                headers=headers,
            )
            check(
                "export status endpoint reports completed",
                response.status_code == 200
                and (response.get_json() or {}).get("job", {}).get("status") == "completed",
            )

            response = client.get(
                f"/api/admin/exports/{export_job_id}/download",
                headers=headers,
            )
            check(
                "completed CSV download succeeds",
                response.status_code == 200
                and response.mimetype == "text/csv",
            )

            if response.status_code == 200:
                rows = list(csv.reader(response.data.decode("utf-8").splitlines()))
                check(
                    "CSV contains expected examination headers",
                    bool(rows)
                    and rows[0] == [
                        "examination_id",
                        "course_code",
                        "name",
                        "exam_type",
                        "status",
                        "max_marks",
                        "results_published",
                    ],
                )

        # Broker failure must leave a failed export job with an error.
        with patch.object(run_csv_export, "delay", side_effect=fake_failure):
            response = client.post(
                "/api/admin/exports",
                json={"export_type": "bookings"},
                headers=headers,
            )

        db.session.expire_all()
        failed_job = ExportJob.query.order_by(ExportJob.id.desc()).first()

        check(
            "export broker failure returns 503",
            response.status_code == 503,
        )
        check(
            "export broker failure persists failed job",
            failed_job is not None
            and failed_job.status == "failed"
            and "Broker unavailable" in failed_job.error_message,
        )

        # A pending export must not be downloadable.
        pending_job, error = __import__(
            "app.services.export_service", fromlist=["create_export_job"]
        ).create_export_job(admin, "bookings")

        response = client.get(
            f"/api/admin/exports/{pending_job.id}/download",
            headers=headers,
        )
        check(
            "pending export download is rejected",
            response.status_code == 400,
        )

        # Missing export job should return 404.
        response = client.get("/api/admin/exports/99999999", headers=headers)
        check("unknown export job returns 404", response.status_code == 404)

        # Non-admin users must not queue background jobs.
        student = User(
            email="student@jobs-test.local",
            full_name="Test Student",
            role="student",
            status="active",
        )
        student.set_password("Student@123")
        db.session.add(student)
        db.session.commit()

        student_login = client.post(
            "/api/auth/login",
            json={
                "email": "student@jobs-test.local",
                "password": "Student@123",
            },
        )
        student_token = (student_login.get_json() or {}).get("token")
        student_headers = {"Authorization": f"Bearer {student_token}"}

        response = client.post(
            "/api/admin/jobs/reminders",
            headers=student_headers,
        )
        check("student cannot queue reminder job", response.status_code == 403)

        response = client.post(
            "/api/admin/exports",
            json={"export_type": "bookings"},
            headers=student_headers,
        )
        check("student cannot request CSV export", response.status_code == 403)

finally:
    with app.app_context():
        db.session.remove()

    passed = sum(1 for ok, _ in results if ok)
    failed = len(results) - passed

    print("\n========== BACKGROUND JOB ACCEPTANCE SUMMARY ==========")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Total:  {len(results)}")

    TEMP_DIR.cleanup()

    if failed:
        sys.exit(1)
