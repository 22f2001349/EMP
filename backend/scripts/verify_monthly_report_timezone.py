"""Monthly report IST calendar-boundary regression.

Uses only temporary SQLite. No real EMP database, email,
Redis, Celery, or filesystem report output is used.
"""

import sys
import tempfile
from datetime import date, time
from pathlib import Path

from flask import Flask

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.models import (
    Booking, Course, Examination, ExamSlot,
    SlotTimezone, User, db,
)
from app.services.report_service import collect_monthly_stats

checks = []

def check(label, condition):
    ok = bool(condition)
    checks.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {label}")


with tempfile.TemporaryDirectory(
    prefix="emp-monthly-ist-report-"
) as directory:

    database = Path(directory).resolve() / "report.db"

    app = Flask("isolated-monthly-ist-report")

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
            code="TZMONTH",
            name="IST Month Boundary Test",
            status="active",
        )

        db.session.add(course)
        db.session.flush()

        slots = {}

        def create_case(name, day, start, end, zone=None):

            examiner = User(
                email=f"{name}-examiner@example.test",
                password_hash="isolated-test-only",
                full_name=f"{name} Examiner",
                role="examiner",
                status="active",
            )

            student = User(
                email=f"{name}-student@example.test",
                password_hash="isolated-test-only",
                full_name=f"{name} Student",
                role="student",
                status="active",
            )

            db.session.add_all([examiner, student])
            db.session.flush()

            exam = Examination(
                course_id=course.id,
                name=f"{name} Examination",
                exam_type="viva",
                status="draft",
            )

            db.session.add(exam)
            db.session.flush()

            slot = ExamSlot(
                examination_id=exam.id,
                examiner_id=examiner.id,
                slot_date=day,
                start_time=start,
                end_time=end,
                max_capacity=1,
                available_seats=0,
                status="completed",
            )

            if zone is not None:
                slot.timezone_metadata = SlotTimezone(
                    timezone_name=zone
                )

            db.session.add(slot)
            db.session.flush()

            booking = Booking(
                student_id=student.id,
                slot_id=slot.id,
                status="completed",
            )

            db.session.add(booking)
            slots[name] = slot

        # January in IST and in stored data.
        create_case(
            "jan_ist",
            date(2030, 1, 31),
            time(22, 0),
            time(22, 30),
            zone="Asia/Kolkata",
        )

        # Stored January UTC, but February 1 in IST.
        create_case(
            "feb_legacy_a",
            date(2030, 1, 31),
            time(20, 0),
            time(20, 30),
        )

        create_case(
            "feb_legacy_b",
            date(2030, 1, 31),
            time(21, 0),
            time(21, 30),
        )

        # Ordinary newly tagged February IST slot.
        create_case(
            "feb_ist",
            date(2030, 2, 1),
            time(10, 0),
            time(10, 30),
            zone="Asia/Kolkata",
        )

        # Stored February UTC, but March 1 in IST.
        create_case(
            "march_legacy",
            date(2030, 2, 28),
            time(20, 0),
            time(20, 30),
        )

        db.session.commit()

        print("\n===== MONTHLY REPORT CONTRACT =====")

        expectations = {
            1: 1,
            2: 3,
            3: 1,
        }

        for month, expected in expectations.items():

            stats = collect_monthly_stats(
                year=2030,
                month=month,
            )

            totals = stats["totals"]

            check(
                f"2030-{month:02d}: conducted examinations",
                totals["examinations_conducted"] == expected,
            )

            check(
                f"2030-{month:02d}: completed participants",
                totals["participants"] == expected,
            )

            check(
                f"2030-{month:02d}: involved examiners",
                totals["examiners_involved"] == expected,
            )

            check(
                f"2030-{month:02d}: report period unchanged",
                stats["year"] == 2030
                and stats["month"] == month,
            )

        check(
            "Legacy UTC slot original date preserved",
            slots["feb_legacy_a"].slot_date
            == date(2030, 1, 31)
            and slots["feb_legacy_a"].timezone_metadata is None,
        )

        check(
            "IST-tagged slot metadata preserved",
            slots["jan_ist"].slot_date
            == date(2030, 1, 31)
            and slots["jan_ist"].timezone_metadata.timezone_name
            == "Asia/Kolkata",
        )

print("\n===== MONTHLY REPORT SUMMARY =====")

passed = sum(checks)
failed = len(checks) - passed

print(f"Passed: {passed}")
print(f"Failed: {failed}")
print(f"Total: {len(checks)}")
print("Only temporary SQLite data was used.")

if len(checks) != 14:
    raise SystemExit("[STOP] Unexpected test count")

if failed:
    print(
        "[EXPECTED RED] Monthly report uses stored "
        "dates instead of IST examination dates."
    )
    sys.exit(2)

print("[PASS] ALL 14 MONTHLY REPORT CHECKS PASSED.")
