"""Isolated CSV export timezone and compatibility contract.

All SQLite records and CSV output are created inside a
temporary directory. No real SMTP, Redis, Celery, or
EMP application database is accessed.
"""

import csv
import sys
import tempfile
from datetime import date, time
from pathlib import Path
from unittest.mock import patch

from flask import Flask

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.models import (
    Booking, Course, Examination, ExamSlot,
    SlotTimezone, User, db,
)
from app.services.export_service import (
    create_export_job,
    create_student_export_job,
    run_export_job,
)
from config import Config

checks = []

def check(label, condition):
    ok = bool(condition)
    checks.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {label}")

def read_csv(path):
    with path.open(
        "r", encoding="utf-8", newline=""
    ) as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        return reader.fieldnames or [], rows

def find_student(rows, name):
    return next(
        (
            row for row in rows
            if row.get("Examination Name") == name
        ),
        {},
    )

def find_admin(rows, name):
    return next(
        (
            row for row in rows
            if row.get("examination") == name
        ),
        {},
    )


with tempfile.TemporaryDirectory(
    prefix="emp-csv-ist-contract-"
) as directory:

    root = Path(directory).resolve()
    database = root / "export-test.db"
    export_dir = root / "exports"

    app = Flask("isolated-csv-ist-contract")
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
            code="TZCSV",
            name="Timezone CSV Contract",
            status="active",
        )

        student = User(
            email="csv-student@example.test",
            password_hash="isolated-test-only",
            full_name="CSV Test Student",
            role="student",
            status="active",
        )

        examiner = User(
            email="csv-examiner@example.test",
            password_hash="isolated-test-only",
            full_name="CSV Test Examiner",
            role="examiner",
            status="active",
        )

        administrator = User(
            email="csv-admin@example.test",
            password_hash="isolated-test-only",
            full_name="CSV Test Admin",
            role="admin",
            status="active",
        )

        db.session.add_all(
            [course, student, examiner, administrator]
        )
        db.session.flush()

        def create_case(name, day, start, end, zone=None):
            exam = Examination(
                course_id=course.id,
                name=name,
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

            db.session.add(
                Booking(
                    student_id=student.id,
                    slot_id=slot.id,
                    status="completed",
                )
            )

        # Historical UTC: Jan 31 -> Feb 1 IST.
        create_case(
            "Legacy CSV Exam",
            date(2030, 1, 31),
            time(20, 0),
            time(20, 30),
        )

        # New IST slot: no clock conversion required.
        create_case(
            "IST CSV Exam",
            date(2030, 2, 1),
            time(20, 0),
            time(20, 30),
            zone="Asia/Kolkata",
        )

        # Historical UTC slot crosses IST midnight.
        create_case(
            "Overnight CSV Exam",
            date(2030, 2, 1),
            time(18, 15),
            time(18, 45),
        )

        db.session.commit()

        student_job, student_error = (
            create_student_export_job(student)
        )

        admin_job, admin_error = (
            create_export_job(administrator, "bookings")
        )

        if (
            student_error
            or admin_error
            or student_job is None
            or admin_job is None
        ):
            raise SystemExit(
                "[STOP] Could not create isolated export jobs"
            )

        with patch.object(
            Config, "EXPORT_DIR", export_dir
        ):
            student_done, student_run_error = (
                run_export_job(student_job.id)
            )

            admin_done, admin_run_error = (
                run_export_job(admin_job.id)
            )

        if student_run_error or admin_run_error:
            raise SystemExit(
                "[STOP] Existing CSV export job failed: "
                f"{student_run_error!r}, {admin_run_error!r}"
            )

        if not student_done or not admin_done:
            raise SystemExit("[STOP] Export result missing")

        if not student_done.stored_name or not admin_done.stored_name:
            raise SystemExit("[STOP] Export filename missing")

        student_path = export_dir / student_done.stored_name
        admin_path = export_dir / admin_done.stored_name

        if not student_path.is_file() or not admin_path.is_file():
            raise SystemExit("[STOP] CSV files not created")

        student_headers, student_rows = read_csv(student_path)
        admin_headers, admin_rows = read_csv(admin_path)

        legacy_student = find_student(
            student_rows, "Legacy CSV Exam"
        )
        legacy_admin = find_admin(
            admin_rows, "Legacy CSV Exam"
        )

        ist_student = find_student(
            student_rows, "IST CSV Exam"
        )
        ist_admin = find_admin(
            admin_rows, "IST CSV Exam"
        )

        overnight_student = find_student(
            student_rows, "Overnight CSV Exam"
        )
        overnight_admin = find_admin(
            admin_rows, "Overnight CSV Exam"
        )

        print("\n===== CSV EXPORT TIMEZONE CONTRACT =====")

        check(
            "Both export jobs completed",
            student_done.status == "completed"
            and admin_done.status == "completed",
        )

        check(
            "CSV files remain in isolated export directory",
            student_path.parent.resolve() == export_dir.resolve()
            and admin_path.parent.resolve()
            == export_dir.resolve(),
        )

        check(
            "Student original seven CSV columns preserved",
            student_headers[:7] == [
                "Student ID",
                "Examination Name",
                "Course",
                "Examination Date",
                "Examiner",
                "Marks Obtained",
                "Booking Status",
            ],
        )

        check(
            "Admin original eight CSV columns preserved",
            admin_headers[:8] == [
                "booking_id",
                "student_email",
                "examination",
                "slot_date",
                "start_time",
                "examiner_email",
                "status",
                "booked_at",
            ],
        )

        check(
            "Student CSV contains three bookings",
            len(student_rows) == 3,
        )

        check(
            "Admin CSV contains three bookings",
            len(admin_rows) == 3,
        )

        check(
            "Student original legacy date preserved",
            legacy_student.get("Examination Date")
            == "2030-01-31",
        )

        check(
            "Admin original legacy date/time preserved",
            legacy_admin.get("slot_date") == "2030-01-31"
            and legacy_admin.get("start_time") == "20:00",
        )

        check(
            "Admin original IST slot date/time preserved",
            ist_admin.get("slot_date") == "2030-02-01"
            and ist_admin.get("start_time") == "20:00",
        )

        check(
            "Student legacy display date converts to Feb 1 IST",
            legacy_student.get("Examination Date (IST)")
            == "2030-02-01",
        )

        check(
            "Student legacy display start is 01:30 IST",
            legacy_student.get("Start Time (IST)")
            == "01:30",
        )

        check(
            "Student legacy display end is 02:00 IST",
            legacy_student.get("End Date (IST)")
            == "2030-02-01"
            and legacy_student.get("End Time (IST)")
            == "02:00",
        )

        check(
            "Admin legacy IST date/start appended",
            legacy_admin.get("slot_date_ist")
            == "2030-02-01"
            and legacy_admin.get("start_time_ist")
            == "01:30",
        )

        check(
            "Admin legacy IST end date/time appended",
            legacy_admin.get("end_date_ist")
            == "2030-02-01"
            and legacy_admin.get("end_time_ist")
            == "02:00",
        )

        check(
            "Student IST slot avoids double conversion",
            ist_student.get("Examination Date (IST)")
            == "2030-02-01"
            and ist_student.get("Start Time (IST)")
            == "20:00",
        )

        check(
            "Admin IST slot avoids double conversion",
            ist_admin.get("end_date_ist")
            == "2030-02-01"
            and ist_admin.get("end_time_ist")
            == "20:30",
        )

        check(
            "Student overnight IST start date/time",
            overnight_student.get("Examination Date (IST)")
            == "2030-02-01"
            and overnight_student.get("Start Time (IST)")
            == "23:45",
        )

        check(
            "Student overnight IST end date/time",
            overnight_student.get("End Date (IST)")
            == "2030-02-02"
            and overnight_student.get("End Time (IST)")
            == "00:15",
        )

        check(
            "Admin overnight IST start date/time",
            overnight_admin.get("slot_date_ist")
            == "2030-02-01"
            and overnight_admin.get("start_time_ist")
            == "23:45",
        )

        check(
            "Admin overnight IST end date/time",
            overnight_admin.get("end_date_ist")
            == "2030-02-02"
            and overnight_admin.get("end_time_ist")
            == "00:15",
        )

        check(
            "Legacy source timezone disclosed",
            legacy_admin.get("slot_timezone") == "UTC"
            and legacy_student.get("Stored Slot Timezone")
            == "UTC",
        )

        check(
            "IST source timezone disclosed",
            ist_admin.get("slot_timezone")
            == "Asia/Kolkata"
            and ist_student.get("Stored Slot Timezone")
            == "Asia/Kolkata",
        )

        check(
            "Overnight source timezone disclosed",
            overnight_admin.get("slot_timezone") == "UTC"
            and overnight_student.get("Stored Slot Timezone")
            == "UTC",
        )

print("\n===== CSV REGRESSION SUMMARY =====")

passed = sum(checks)
failed = len(checks) - passed

print(f"Passed: {passed}")
print(f"Failed: {failed}")
print(f"Total: {len(checks)}")
print("No permanent database or export files were modified.")

if len(checks) != 23:
    raise SystemExit("[STOP] Unexpected test definition count")

if failed:
    print(
        "[EXPECTED RED] CSV exports do not yet "
        "provide explicit IST display columns."
    )
    sys.exit(2)

print("[PASS] ALL 23 CSV TIMEZONE CHECKS PASSED.")
