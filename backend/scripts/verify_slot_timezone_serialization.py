"""Isolated IST display serialization contract for ExamSlot.

Uses temporary SQLite only. No production database,
network service, email, Redis, or Celery.
"""

import sys
import tempfile
from datetime import date, time
from pathlib import Path

from flask import Flask

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.models import (
    Course, ExamSlot, Examination,
    SlotTimezone, User, db,
)

checks = []

def check(label, condition):
    ok = bool(condition)
    checks.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {label}")


with tempfile.TemporaryDirectory(
    prefix="emp-slot-api-timezone-"
) as directory:

    database = (
        Path(directory).resolve() / "serialization.db"
    )

    app = Flask("isolated-slot-serialization")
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
            code="TZAPI",
            name="Timezone API Contract",
            status="active",
        )

        examiner = User(
            email="timezone-api-examiner@example.test",
            password_hash="isolated-test-only",
            full_name="Timezone API Examiner",
            role="examiner",
            status="active",
        )

        db.session.add_all([course, examiner])
        db.session.flush()

        exam = Examination(
            course_id=course.id,
            name="Serialization Regression Examination",
            exam_type="viva",
            status="draft",
        )

        db.session.add(exam)
        db.session.flush()

        ids = {}

        def add_slot(name, day, start, end, zone=None):

            slot = ExamSlot(
                examination_id=exam.id,
                examiner_id=examiner.id,
                slot_date=day,
                start_time=start,
                end_time=end,
                max_capacity=1,
                available_seats=1,
                status="available",
            )

            if zone is not None:
                slot.timezone_metadata = SlotTimezone(
                    timezone_name=zone
                )

            db.session.add(slot)
            db.session.flush()
            ids[name] = slot.id

        # Historical UTC -> next calendar day in IST.
        add_slot(
            "legacy",
            date(2030, 1, 1),
            time(20, 0),
            time(20, 30),
        )

        # New IST -> no conversion of entered clock time.
        add_slot(
            "ist",
            date(2030, 1, 2),
            time(20, 0),
            time(20, 30),
            zone="Asia/Kolkata",
        )

        # Historical UTC end crosses IST midnight.
        add_slot(
            "overnight",
            date(2030, 1, 2),
            time(18, 15),
            time(18, 45),
        )

        # UTC explicitly recorded in metadata.
        add_slot(
            "explicit_utc",
            date(2030, 1, 2),
            time(8, 0),
            time(8, 30),
            zone="UTC",
        )

        db.session.commit()

        slots = {
            name: db.session.get(ExamSlot, slot_id)
            for name, slot_id in ids.items()
        }

        payloads = {
            name: slot.to_dict()
            for name, slot in slots.items()
        }

        legacy = payloads["legacy"]
        ist = payloads["ist"]
        overnight = payloads["overnight"]
        explicit_utc = payloads["explicit_utc"]

        print("\n===== SLOT SERIALIZATION CONTRACT =====")

        check(
            "Legacy slot identified as UTC",
            legacy.get("timezone_name") == "UTC",
        )

        check(
            "Legacy UTC date converts to following IST day",
            legacy.get("display_date") == "2030-01-02",
        )

        check(
            "Legacy UTC start converts to 01:30 IST",
            legacy.get("display_start_time") == "01:30",
        )

        check(
            "Legacy UTC end converts to 02:00 IST",
            legacy.get("display_end_time") == "02:00",
        )

        check(
            "Legacy UTC end date matches display date",
            legacy.get("display_end_date") == "2030-01-02",
        )

        check(
            "IST-tagged slot identified correctly",
            ist.get("timezone_name") == "Asia/Kolkata",
        )

        check(
            "IST slot retains entered display date",
            ist.get("display_date") == "2030-01-02",
        )

        check(
            "IST start clock is not converted twice",
            ist.get("display_start_time") == "20:00",
        )

        check(
            "IST end clock is not converted twice",
            ist.get("display_end_time") == "20:30",
        )

        check(
            "Historical overnight slot starts on Jan 2 IST",
            overnight.get("display_date") == "2030-01-02",
        )

        check(
            "Historical overnight slot ends on Jan 3 IST",
            overnight.get("display_end_date") == "2030-01-03",
        )

        check(
            "Overnight slot has correct IST clocks",
            overnight.get("display_start_time") == "23:45"
            and overnight.get("display_end_time") == "00:15",
        )

        check(
            "Explicit UTC metadata is reported",
            explicit_utc.get("timezone_name") == "UTC",
        )

        check(
            "Explicit UTC clock converted to IST",
            explicit_utc.get("display_start_time") == "13:30"
            and explicit_utc.get("display_end_time") == "14:00",
        )

        check(
            "Legacy stored API fields stay unchanged",
            legacy.get("slot_date") == "2030-01-01"
            and legacy.get("start_time") == "20:00"
            and legacy.get("end_time") == "20:30",
        )

        check(
            "IST stored API fields stay unchanged",
            ist.get("slot_date") == "2030-01-02"
            and ist.get("start_time") == "20:00"
            and ist.get("end_time") == "20:30",
        )

        check(
            "Legacy metadata remains absent",
            slots["legacy"].timezone_metadata is None,
        )

        check(
            "Existing API identity and capacity retained",
            legacy.get("id") == ids["legacy"]
            and legacy.get("max_capacity") == 1
            and legacy.get("available_seats") == 1,
        )

print("\n===== SERIALIZATION SUMMARY =====")

passed = sum(checks)
failed = len(checks) - passed

print(f"Passed: {passed}")
print(f"Failed: {failed}")
print(f"Total: {len(checks)}")
print("Only a temporary SQLite database was used.")

if len(checks) != 18:
    raise SystemExit("[STOP] Test definition count differs")

if failed:
    print("[EXPECTED RED] IST display API fields missing.")
    sys.exit(2)

print("[PASS] ALL 18 SERIALIZATION CHECKS PASSED.")
