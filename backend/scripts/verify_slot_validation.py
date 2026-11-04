"""Isolated EMP slot validation regression checks."""

import os
import sys
import tempfile
from pathlib import Path
from datetime import datetime, timedelta, time, UTC

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

checks = []


def check(label, condition, detail=""):
    passed = bool(condition)
    checks.append(passed)
    suffix = f" | {detail}" if detail else ""
    print(f"[{'PASS' if passed else 'FAIL'}] {label}{suffix}")


with tempfile.TemporaryDirectory(
    prefix="emp-slot-validation-"
) as directory:
    root = Path(directory).resolve()
    database = root / "validation.db"

    os.environ.update({
        "DATABASE_URL": "sqlite:///" + str(database),
        "SEED_DEMO": "0",
        "REDIS_URL": "redis://127.0.0.1:1/13",
        "SMTP_HOST": "",
        "REMINDER_WEBHOOK_URL": "",
        "SECRET_KEY": "isolated-slot-validation-key-2026-long",
        "ADMIN_EMAIL": "validation-admin@example.test",
        "ADMIN_PASSWORD": "ValidationAdmin!2026",
    })

    from config import Config

    configured_database = Path(
        Config.SQLALCHEMY_DATABASE_URI.removeprefix("sqlite:///")
    ).resolve()

    if configured_database != database:
        raise SystemExit("[STOP] Database isolation failed.")

    Config.EXPORT_DIR = root / "exports"
    Config.REPORT_DIR = root / "reports"
    Config.LOG_DIR = root / "logs"
    Config.SMTP_HOST = ""
    Config.REMINDER_WEBHOOK_URL = ""
    Config.SEED_DEMO = False

    import app.cache as cache
    cache.invalidate_app_cache = lambda: None
    cache.cache_get = lambda *args, **kwargs: None
    cache.cache_set = lambda *args, **kwargs: None

    from app import create_app
    from app.models import (
        Course, User, Examination,
        ExamAssignment, ExamSlot, db
    )

    app = create_app()
    app.config.update(
        TESTING=False,
        PROPAGATE_EXCEPTIONS=False
    )
    client = app.test_client()

    today = datetime.now(UTC).date()
    future_day = today + timedelta(days=20)
    past_day = today - timedelta(days=3)

    print("\n===== SAFE TEMPORARY DATABASE =====")
    print(database)
    print("Redis / SMTP / Celery: disabled")

    with app.app_context():
        if Path(db.engine.url.database).resolve() != database:
            raise SystemExit("[STOP] Unexpected active database.")

        now = datetime.now(UTC).replace(tzinfo=None)

        course = Course(
            code="SLOTREG",
            name="Slot Validation Regression",
            status="active"
        )

        examiner = User(
            email="validation-examiner@example.test",
            full_name="Slot Validation Examiner",
            role="examiner",
            status="active"
        )
        examiner.set_password("ValidationPass!2026")

        db.session.add_all([course, examiner])
        db.session.flush()

        exam = Examination(
            course_id=course.id,
            name="Validation Test Examination",
            exam_type="viva",
            status="slot_creation",
            max_marks=100,
            slot_creation_start=now - timedelta(days=1),
            slot_creation_end=now + timedelta(days=1),
            booking_start=now + timedelta(days=2),
            booking_end=now + timedelta(days=10)
        )

        db.session.add(exam)
        db.session.flush()

        db.session.add(
            ExamAssignment(
                examination_id=exam.id,
                examiner_id=examiner.id
            )
        )

        original_slot = ExamSlot(
            examination_id=exam.id,
            examiner_id=examiner.id,
            slot_date=future_day,
            start_time=time(10, 0),
            end_time=time(10, 30),
            max_capacity=2,
            available_seats=2,
            status="available"
        )

        db.session.add(original_slot)
        db.session.commit()

        exam_id = exam.id
        slot_id = original_slot.id

        response = client.post(
            "/api/auth/login",
            json={
                "email": "validation-examiner@example.test",
                "password": "ValidationPass!2026"
            }
        )

        token = (response.get_json() or {}).get("token")

        if response.status_code != 200 or not token:
            raise SystemExit("[STOP] Test examiner login failed.")

        headers = {"Authorization": "Bearer " + token}

        base = {
            "examination_id": exam_id,
            "slot_date": future_day.isoformat(),
            "start_time": "10:00",
            "end_time": "10:30",
            "max_capacity": 2,
        }

        def request(method, path, payload):
            return client.open(
                path,
                method=method,
                json=payload,
                headers=headers
            )

        def expect_status(label, method, path, payload, expected):
            response = request(method, path, payload)
            check(
                label,
                response.status_code == expected,
                f"HTTP {response.status_code}, expected {expected}"
            )
            return response

        create_url = "/api/examiner/slots"
        update_url = f"/api/examiner/slots/{slot_id}"

        print("\n===== ORIGINAL SEVEN DEFECTS =====")

        invalid_creations = [
            (
                "Reject reversed times",
                {**base, "start_time": "14:00", "end_time": "13:00"}
            ),
            (
                "Reject equal times",
                {**base, "start_time": "10:00", "end_time": "10:00"}
            ),
            (
                "Reject malformed date",
                {**base, "slot_date": "2026-99-99"}
            ),
            (
                "Reject malformed time",
                {**base, "start_time": "25:99"}
            ),
            (
                "Reject past date",
                {**base, "slot_date": past_day.isoformat()}
            )
        ]

        for label, payload in invalid_creations:
            expect_status(
                label, "POST", create_url, payload, 400
            )

        expect_status(
            "Reject reversed times on update",
            "PUT",
            update_url,
            {"start_time": "15:00", "end_time": "14:00"},
            400
        )

        expect_status(
            "Reject malformed time on update",
            "PUT",
            update_url,
            {"start_time": "25:99"},
            400
        )

        print("\n===== DATA INTEGRITY =====")

        check(
            "Invalid creations did not persist",
            ExamSlot.query.count() == 1
        )

        expect_status(
            "Reject invalid capacity before applying date change",
            "PUT",
            update_url,
            {
                "slot_date": (
                    future_day + timedelta(days=1)
                ).isoformat(),
                "max_capacity": "invalid"
            },
            400
        )

        db.session.expire_all()
        slot = db.session.get(ExamSlot, slot_id)

        check(
            "Rejected updates did not modify slot",
            slot.slot_date == future_day
            and slot.start_time == time(10, 0)
            and slot.end_time == time(10, 30)
            and slot.max_capacity == 2
        )

        print("\n===== VALID WORKFLOWS STILL WORK =====")

        valid_create = request(
            "POST",
            create_url,
            {
                **base,
                "start_time": "12:00",
                "end_time": "12:30"
            }
        )

        check(
            "Valid slot creation succeeds",
            valid_create.status_code == 201,
            f"HTTP {valid_create.status_code}"
        )

        valid_update = request(
            "PUT",
            update_url,
            {
                "start_time": "10:05",
                "end_time": "10:35"
            }
        )

        db.session.expire_all()
        slot = db.session.get(ExamSlot, slot_id)

        check(
            "Valid slot update succeeds and persists",
            valid_update.status_code == 200
            and slot.start_time == time(10, 5)
            and slot.end_time == time(10, 35),
            f"HTTP {valid_update.status_code}"
        )

        print("\n===== SLOT VALIDATION SUMMARY =====")
        print("Passed:", sum(checks))
        print("Failed:", len(checks) - sum(checks))
        print("Total:", len(checks))

        if not all(checks):
            raise SystemExit(1)

print("\n[PASS] Temporary SQLite database removed.")
print("[PASS] Existing EMP database untouched.")
print("[PASS] No external services contacted.")
