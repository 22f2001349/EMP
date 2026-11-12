"""Isolated API tests for IST and legacy UTC slot-end guards."""

import os
import sys
import tempfile
from contextlib import contextmanager, ExitStack
from datetime import date, datetime, time, timedelta
from pathlib import Path
from unittest.mock import patch

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

checks = []

def check(label, condition, detail=""):
    passed = bool(condition)
    checks.append(passed)
    print(
        f"[{'PASS' if passed else 'FAIL'}] {label}"
        + (f" | {detail}" if detail else ""),
        flush=True,
    )
    if not passed:
        raise SystemExit(f"[STOP] {label}")

with tempfile.TemporaryDirectory(
    prefix="emp-slot-timezone-lifecycle-"
) as directory:
    root = Path(directory).resolve()
    database = root / "lifecycle.db"

    os.environ.update({
        "DATABASE_URL": "sqlite:///" + str(database),
        "SEED_DEMO": "0",
        "REDIS_URL": "redis://127.0.0.1:1/13",
        "SMTP_HOST": "",
        "REMINDER_WEBHOOK_URL": "",
        "SECRET_KEY": "isolated-slot-timezone-lifecycle-secret-2026",
        "ADMIN_EMAIL": "tz-admin@example.test",
        "ADMIN_PASSWORD": "IsolatedTimezoneAdmin!2026",
    })

    from config import Config

    configured = Path(
        Config.SQLALCHEMY_DATABASE_URI.removeprefix("sqlite:///")
    ).resolve()

    if configured != database:
        raise SystemExit("[STOP] Database isolation failed")

    Config.EXPORT_DIR = root / "exports"
    Config.REPORT_DIR = root / "reports"
    Config.LOG_DIR = root / "logs"
    Config.SEED_DEMO = False
    Config.SMTP_HOST = ""
    Config.REMINDER_WEBHOOK_URL = ""

    import app.cache as cache

    cache.invalidate_app_cache = lambda: None
    cache.cache_get = lambda *args, **kwargs: None
    cache.cache_set = lambda *args, **kwargs: None

    from app import create_app
    from app.models import (
        Booking, Course, ExamAssignment, ExamSlot,
        Examination, Evaluation, Rubric, SlotTimezone, User, db,
    )
    from app.routes import examiner as examiner_routes
    from app.routes import admin as admin_routes
    from app.services import evaluation_service
    from app.services.slot_time import slot_end_utc

    app = create_app()
    app.config["TESTING"] = False
    client = app.test_client()

    @contextmanager
    def frozen_utc(instant):
        class FrozenDatetime(datetime):
            @classmethod
            def utcnow(cls):
                return instant

        with ExitStack() as stack:
            stack.enter_context(
                patch.object(examiner_routes, "datetime", FrozenDatetime)
            )
            stack.enter_context(
                patch.object(admin_routes, "datetime", FrozenDatetime)
            )
            stack.enter_context(
                patch.object(evaluation_service, "datetime", FrozenDatetime)
            )
            yield

    def login(email, password):
        response = client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
        )
        data = response.get_json(silent=True) or {}

        if response.status_code != 200 or not data.get("token"):
            raise SystemExit(
                f"[STOP] Isolated login failed: {email} "
                f"HTTP {response.status_code}"
            )

        return data["token"]

    def post(path, token, payload=None):
        options = {
            "headers": {"Authorization": "Bearer " + token},
        }
        if payload is not None:
            options["json"] = payload

        return client.post(path, **options)

    with app.app_context():
        if Path(db.engine.url.database).resolve() != database:
            raise SystemExit("[STOP] Unexpected active database")

        print("\n===== TEMPORARY SQLITE DATABASE =====")
        print(database)

        course = Course(
            code="TZLIFE",
            name="Timezone Lifecycle Test",
            status="active",
        )

        examiner = User(
            email="tz-examiner@example.test",
            full_name="Isolated Timezone Examiner",
            role="examiner",
            status="active",
        )
        examiner.set_password("IsolatedExaminer!2026")

        student = User(
            email="tz-student@example.test",
            full_name="Isolated Timezone Student",
            role="student",
            status="active",
        )
        student.set_password("IsolatedStudent!2026")

        db.session.add_all([course, examiner, student])
        db.session.flush()

        def create_case(label, zone, number):
            exam = Examination(
                course_id=course.id,
                name=label,
                exam_type="viva",
                duration_minutes=30,
                max_marks=100,
                status="booking_open",
                results_published=False,
            )

            db.session.add(exam)
            db.session.flush()

            assignment = ExamAssignment(
                examination_id=exam.id,
                examiner_id=examiner.id,
            )

            rubric = Rubric(
                examination_id=exam.id,
                criterion_name="Practical",
                max_marks=100,
                weightage=1.0,
            )

            slot = ExamSlot(
                examination_id=exam.id,
                examiner_id=examiner.id,
                slot_date=date(2030, 1, 2),
                start_time=time(5, 15),
                end_time=time(5, 45),
                max_capacity=1,
                available_seats=0,
                status="full",
            )

            if zone is not None:
                slot.timezone_metadata = SlotTimezone(
                    timezone_name=zone
                )

            db.session.add_all([assignment, rubric, slot])
            db.session.flush()

            booking = Booking(
                student_id=student.id,
                slot_id=slot.id,
                status="booked",
            )

            db.session.add(booking)
            db.session.flush()

            return {
                "label": label,
                "zone": zone,
                "exam_id": exam.id,
                "slot_id": slot.id,
                "booking_id": booking.id,
                "rubric_id": rubric.id,
                "expected_end": (
                    datetime(2030, 1, 2, 0, 15)
                    if zone == "Asia/Kolkata"
                    else datetime(2030, 1, 2, 5, 45)
                ),
            }

        cases = [
            create_case("IST boundary examination", "Asia/Kolkata", 1),
            create_case("Legacy UTC examination", None, 2),
        ]

        db.session.commit()

        examiner_token = login(
            "tz-examiner@example.test",
            "IsolatedExaminer!2026",
        )
        admin_token = login(
            "tz-admin@example.test",
            "IsolatedTimezoneAdmin!2026",
        )

        print("\n===== LIFECYCLE ENDPOINT CONTRACT =====")

        for case in cases:
            label = case["label"]
            slot_id = case["slot_id"]
            booking_id = case["booking_id"]
            exam_id = case["exam_id"]

            db.session.expire_all()

            slot = db.session.get(ExamSlot, slot_id)

            check(
                f"{label}: metadata interpretation",
                (
                    (case["zone"] is None and
                     slot.timezone_metadata is None)
                    or
                    (case["zone"] is not None and
                     slot.timezone_metadata is not None and
                     slot.timezone_metadata.timezone_name == case["zone"])
                ),
            )

            check(
                f"{label}: scheduled end converted correctly",
                slot_end_utc(slot) == case["expected_end"],
            )

            evaluation_path = (
                f"/api/examiner/bookings/{booking_id}/evaluate"
            )
            completion_path = (
                f"/api/examiner/slots/{slot_id}/complete"
            )
            publication_path = (
                f"/api/admin/examinations/{exam_id}/publish"
            )

            evaluation_payload = {
                "items": [{
                    "rubric_id": case["rubric_id"],
                    "marks_awarded": 80,
                }],
                "remarks": "Isolated timezone boundary test",
            }

            before_end = case["expected_end"] - timedelta(seconds=1)

            with frozen_utc(before_end):
                response = post(
                    evaluation_path,
                    examiner_token,
                    evaluation_payload,
                )
                check(
                    f"{label}: early evaluation rejected",
                    response.status_code == 400
                    and "scheduled examination slot ends" in (
                        (response.get_json(silent=True) or {})
                        .get("error", "")
                    ),
                    f"HTTP {response.status_code}",
                )

                check(
                    f"{label}: rejected evaluation did not persist",
                    Evaluation.query.filter_by(
                        booking_id=booking_id
                    ).first() is None,
                )

                response = post(
                    completion_path,
                    examiner_token,
                )
                check(
                    f"{label}: early completion rejected",
                    response.status_code == 400
                    and "scheduled end time" in (
                        (response.get_json(silent=True) or {})
                        .get("error", "")
                    ),
                    f"HTTP {response.status_code}",
                )

                db.session.expire_all()
                check(
                    f"{label}: early completion preserves slot",
                    db.session.get(ExamSlot, slot_id).status == "full",
                )

                response = post(
                    publication_path,
                    admin_token,
                )
                check(
                    f"{label}: early publication rejected",
                    response.status_code == 400
                    and "scheduled examination slots have ended" in (
                        (response.get_json(silent=True) or {})
                        .get("error", "")
                    ),
                    f"HTTP {response.status_code}",
                )

                db.session.expire_all()
                check(
                    f"{label}: early publication preserves state",
                    db.session.get(
                        Examination, exam_id
                    ).results_published is False,
                )

            with frozen_utc(case["expected_end"]):
                response = post(
                    evaluation_path,
                    examiner_token,
                    evaluation_payload,
                )
                check(
                    f"{label}: evaluation permitted at slot end",
                    response.status_code == 200,
                    f"HTTP {response.status_code}: "
                    f"{response.get_json(silent=True)}",
                )

                db.session.expire_all()
                check(
                    f"{label}: evaluation persisted",
                    Evaluation.query.filter_by(
                        booking_id=booking_id
                    ).first() is not None,
                )

                response = post(
                    completion_path,
                    examiner_token,
                )
                check(
                    f"{label}: completion permitted at slot end",
                    response.status_code == 200,
                    f"HTTP {response.status_code}: "
                    f"{response.get_json(silent=True)}",
                )

                db.session.expire_all()
                check(
                    f"{label}: completion status persisted",
                    db.session.get(ExamSlot, slot_id).status
                    == "completed",
                )

                response = post(
                    publication_path,
                    admin_token,
                )
                check(
                    f"{label}: publication permitted at slot end",
                    response.status_code == 200,
                    f"HTTP {response.status_code}: "
                    f"{response.get_json(silent=True)}",
                )

                db.session.expire_all()
                check(
                    f"{label}: publication status persisted",
                    db.session.get(
                        Examination, exam_id
                    ).results_published is True,
                )

print("\n===== LIFECYCLE INTEGRATION SUMMARY =====")
passed = sum(checks)
failed = len(checks) - passed

print(f"Passed: {passed}")
print(f"Failed: {failed}")
print(f"Total:  {len(checks)}")
print("Existing EMP databases were not accessed.")

if len(checks) != 28 or failed:
    sys.exit(1)

print("[PASS] ALL 28 LIFECYCLE INTEGRATION CHECKS PASSED.")
