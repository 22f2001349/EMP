"""Isolated reminder timezone regression tests.

Tests use a fixed clock and temporary SQLite database.
No application database, SMTP, Redis, or Celery is accessed.
"""

import os
import sys
import tempfile
from datetime import date, datetime, time, timezone
from pathlib import Path
from unittest.mock import patch

from flask import Flask

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

checks = []

def check(label, condition):
    passed = bool(condition)
    checks.append((label, passed))
    print(f"[{'PASS' if passed else 'FAIL'}] {label}")
    return passed

# Jan 1, 06:30 UTC = Jan 1, 12:00 IST.
# The reminder target is Jan 2 in India.
FIXED_UTC = datetime(
    2030, 1, 1, 6, 30, tzinfo=timezone.utc
)

class FixedDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return FIXED_UTC.replace(tzinfo=None)
        return FIXED_UTC.astimezone(tz)

    @classmethod
    def utcnow(cls):
        return FIXED_UTC.replace(tzinfo=None)


with tempfile.TemporaryDirectory(
    prefix="emp-timezone-reminders-"
) as directory:
    root = Path(directory).resolve()
    database = root / "reminder_contract.db"

    os.environ.update({
        "DATABASE_URL": "sqlite:///" + str(database),
        "SEED_DEMO": "0",
        "SMTP_HOST": "",
        "REMINDER_WEBHOOK_URL": "",
    })

    from app.models import (
        Booking, Course, ExamSlot, Examination,
        SlotTimezone, User, db,
    )
    from app.services import reminder_service

    app = Flask("isolated-reminder-timezone-test")
    app.config.update(
        SQLALCHEMY_DATABASE_URI="sqlite:///" + str(database),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )

    db.init_app(app)

    with app.app_context():
        if Path(db.engine.url.database).resolve() != database:
            raise SystemExit("[STOP] Database isolation failed")

        db.create_all()

        course = Course(
            code="TZREM",
            name="Timezone Reminder Regression",
            status="active",
        )

        examiner = User(
            email="tz-reminder-examiner@example.test",
            password_hash="isolated-test-only",
            full_name="Timezone Test Examiner",
            role="examiner",
            status="active",
        )

        db.session.add_all([course, examiner])
        db.session.flush()

        exam = Examination(
            course_id=course.id,
            name="Reminder Boundary Examination",
            exam_type="viva",
            status="draft",
        )

        db.session.add(exam)
        db.session.flush()

        ids = {}

        def add_case(
            name, day, start, end,
            zone=None, status="booked", active=True
        ):
            student = User(
                email=f"{name}@example.test",
                password_hash="isolated-test-only",
                full_name=name,
                role="student",
                status="active" if active else "inactive",
            )

            slot = ExamSlot(
                examination_id=exam.id,
                examiner_id=examiner.id,
                slot_date=day,
                start_time=start,
                end_time=end,
                max_capacity=1,
                available_seats=0,
                status="full",
            )

            if zone is not None:
                slot.timezone_metadata = SlotTimezone(
                    timezone_name=zone
                )

            db.session.add_all([student, slot])
            db.session.flush()

            booking = Booking(
                student_id=student.id,
                slot_id=slot.id,
                status=status,
            )

            db.session.add(booking)
            db.session.flush()

            ids[name] = booking.id

        # Expected: Jan 2 IST.
        add_case(
            "ist_early",
            date(2030, 1, 2),
            time(0, 15), time(0, 35),
            zone="Asia/Kolkata",
        )

        # Jan 1 UTC becomes Jan 2 IST.
        add_case(
            "legacy_previous_utc_day",
            date(2030, 1, 1),
            time(20, 0), time(20, 30),
        )

        # Jan 2 UTC becomes Jan 2 afternoon IST.
        add_case(
            "legacy_same_utc_day",
            date(2030, 1, 2),
            time(10, 0), time(10, 30),
        )

        # Start Jan 2 IST; end Jan 3 IST.
        add_case(
            "legacy_ist_midnight_rollover",
            date(2030, 1, 2),
            time(18, 15), time(18, 45),
        )

        add_case(
            "explicit_utc",
            date(2030, 1, 2),
            time(8, 0), time(8, 30),
            zone="UTC",
        )

        # Excluded: Jan 3 IST, despite UTC date Jan 2.
        add_case(
            "legacy_next_ist_day",
            date(2030, 1, 2),
            time(20, 0), time(20, 30),
        )

        add_case(
            "ist_next_day",
            date(2030, 1, 3),
            time(10, 0), time(10, 30),
            zone="Asia/Kolkata",
        )

        add_case(
            "ist_today",
            date(2030, 1, 1),
            time(10, 0), time(10, 30),
            zone="Asia/Kolkata",
        )

        add_case(
            "cancelled_booking",
            date(2030, 1, 1),
            time(20, 0), time(20, 30),
            status="cancelled",
        )

        add_case(
            "inactive_student",
            date(2030, 1, 1),
            time(20, 0), time(20, 30),
            active=False,
        )

        db.session.commit()

        with patch.object(
            reminder_service, "datetime", FixedDatetime
        ):
            payload = reminder_service.collect_reminder_payload()

        reminders = payload["upcoming_exam_reminders"]
        by_id = {
            item["booking_id"]: item
            for item in reminders
        }

        expected_names = [
            "ist_early",
            "legacy_previous_utc_day",
            "legacy_same_utc_day",
            "legacy_ist_midnight_rollover",
            "explicit_utc",
        ]

        expected_ids = {
            ids[name] for name in expected_names
        }

        print("\n===== REMINDER REGRESSION CONTRACT =====")

        check(
            "Exactly five eligible examination reminders",
            set(by_id) == expected_ids,
        )

        check(
            "Reminder bookings are not duplicated",
            len(reminders) == len(by_id),
        )

        check(
            "Reminder count matches actual items",
            payload["counts"]["upcoming_exams"]
            == len(reminders),
        )

        expected_times = {
            "ist_early": ("00:15", "00:35"),
            "legacy_previous_utc_day": ("01:30", "02:00"),
            "legacy_same_utc_day": ("15:30", "16:00"),
            "legacy_ist_midnight_rollover": (
                "23:45", "00:15"
            ),
            "explicit_utc": ("13:30", "14:00"),
        }

        for name, (start, end) in expected_times.items():
            item = by_id.get(ids[name], {})

            check(
                f"{name}: correct IST date and times",
                item.get("examination_date") == "2030-01-02"
                and item.get("start_time") == start
                and item.get("end_time") == end,
            )

        check(
            "Midnight rollover identifies next end date",
            by_id.get(
                ids["legacy_ist_midnight_rollover"], {}
            ).get("end_date") == "2030-01-03",
        )

        for name in (
            "legacy_next_ist_day",
            "ist_next_day",
            "ist_today",
            "cancelled_booking",
            "inactive_student",
        ):
            check(
                f"{name}: excluded",
                ids[name] not in by_id,
            )

        check(
            "Booking reminder categories remain present",
            all(
                key in payload
                for key in (
                    "student_reminders",
                    "examiner_reminders",
                    "counts",
                    "generated_at",
                )
            ),
        )

print("\n===== REMINDER REGRESSION SUMMARY =====")

passed = sum(ok for _, ok in checks)
failed = len(checks) - passed

print(f"Passed: {passed}")
print(f"Failed: {failed}")
print(f"Total: {len(checks)}")
print("Only a temporary SQLite database was used.")

if len(checks) != 15:
    raise SystemExit("[STOP] Unexpected test count")

if failed:
    print("[EXPECTED RED] Reminder timezone defect detected.")
    sys.exit(2)

print("[PASS] ALL 15 REMINDER CHECKS PASSED.")
