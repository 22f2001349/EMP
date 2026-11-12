"""Isolated slot timezone metadata and compatibility checks."""

import sys
import tempfile
from datetime import date, datetime, time
from pathlib import Path

from flask import Flask
from sqlalchemy import event, inspect
from sqlalchemy.exc import IntegrityError

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.models import (
    Course, ExamSlot, Examination, SlotTimezone, User, db
)
from app.services.slot_time import slot_in_utc

checks = []

def check(label, condition):
    ok = bool(condition)
    checks.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {label}", flush=True)
    if not ok:
        raise SystemExit(f"[STOP] Check failed: {label}")

print("\n===== SLOT TIMEZONE METADATA CONTRACT =====")

with tempfile.TemporaryDirectory(
    prefix="emp-slot-timezone-metadata-"
) as directory:
    root = Path(directory).resolve()
    database = root / "timezone_metadata.db"

    app = Flask("isolated-slot-timezone-metadata")
    app.config.update(
        SQLALCHEMY_DATABASE_URI="sqlite:///" + str(database),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        TESTING=True,
    )

    db.init_app(app)

    with app.app_context():
        if Path(db.engine.url.database).resolve() != database:
            raise SystemExit("[STOP] Database isolation failed")

        if db.engine.dialect.name != "sqlite":
            raise SystemExit("[STOP] Expected temporary SQLite")

        @event.listens_for(db.engine, "connect")
        def enable_foreign_keys(connection, record):
            cursor = connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
            finally:
                cursor.close()

        with db.engine.connect() as connection:
            foreign_keys = connection.exec_driver_sql(
                "PRAGMA foreign_keys"
            ).scalar()

        check(
            "SQLite foreign keys enabled",
            foreign_keys == 1,
        )

        # Simulate an existing EMP schema predating the
        # slot timezone metadata table.
        old_tables = [
            table for table in db.metadata.sorted_tables
            if table.name != "slot_timezones"
        ]

        db.metadata.create_all(
            bind=db.engine,
            tables=old_tables,
        )

        check(
            "Old schema has no timezone metadata table",
            "slot_timezones"
            not in inspect(db.engine).get_table_names(),
        )

        course = Course(
            code="TZMETA",
            name="Isolated timezone compatibility",
            status="active",
        )

        examiner = User(
            email="timezone-examiner@example.test",
            password_hash="isolated-test-only",
            full_name="Timezone Examiner",
            role="examiner",
            status="active",
        )

        db.session.add_all([course, examiner])
        db.session.flush()

        exam = Examination(
            course_id=course.id,
            name="Historical Slot Compatibility",
            exam_type="viva",
            status="slot_creation",
        )

        db.session.add(exam)
        db.session.flush()

        legacy = ExamSlot(
            examination_id=exam.id,
            examiner_id=examiner.id,
            slot_date=date(2026, 11, 10),
            start_time=time(10, 0),
            end_time=time(10, 30),
            max_capacity=1,
            available_seats=1,
            status="available",
        )

        db.session.add(legacy)
        db.session.commit()

        legacy_id = legacy.id
        exam_id = exam.id
        examiner_id = examiner.id

        check(
            "Historical slot created in old schema",
            db.session.get(ExamSlot, legacy_id) is not None,
        )

        # Simulate db.create_all() on a database
        # that already contains historical slot data.
        db.create_all()

        check(
            "New metadata table created",
            "slot_timezones"
            in inspect(db.engine).get_table_names(),
        )

        db.session.expire_all()

        old = db.session.get(ExamSlot, legacy_id)

        check(
            "Historical slot date and time preserved",
            old is not None
            and old.slot_date == date(2026, 11, 10)
            and old.start_time == time(10, 0)
            and old.end_time == time(10, 30),
        )

        check(
            "Historical slot has no timezone metadata",
            old.timezone_metadata is None,
        )

        new_slot = ExamSlot(
            examination_id=exam_id,
            examiner_id=examiner_id,
            slot_date=date(2026, 11, 10),
            start_time=time(5, 15),
            end_time=time(5, 45),
            max_capacity=1,
            available_seats=1,
            status="available",
        )

        new_slot.timezone_metadata = SlotTimezone(
            timezone_name="Asia/Kolkata",
        )

        db.session.add(new_slot)
        db.session.commit()

        new_id = new_slot.id

        db.session.expire_all()

        saved = db.session.get(ExamSlot, new_id)

        check(
            "New IST timezone metadata persisted",
            saved.timezone_metadata is not None
            and saved.timezone_metadata.timezone_name
            == "Asia/Kolkata"
            and saved.timezone_metadata.slot_id == new_id,
        )

        check(
            "IST-tagged slot conversion crosses UTC midnight",
            slot_in_utc(
                saved.slot_date,
                saved.end_time,
                saved.timezone_metadata.timezone_name,
            ) == datetime(2026, 11, 10, 0, 15),
        )

        rejected = False

        try:
            db.session.add(
                SlotTimezone(
                    slot_id=legacy_id,
                    timezone_name="Europe/Paris",
                )
            )
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            rejected = True

        check(
            "Unsupported timezone rejected by SQLite",
            rejected,
        )

        db.session.expire_all()

        check(
            "Rejected metadata leaves legacy slot unchanged",
            db.session.get(
                ExamSlot, legacy_id
            ).timezone_metadata is None,
        )

        db.session.delete(
            db.session.get(ExamSlot, new_id)
        )
        db.session.commit()

        check(
            "Deleting tagged slot removes its metadata",
            db.session.get(SlotTimezone, new_id) is None,
        )

        check(
            "Deleting tagged slot preserves legacy slot",
            db.session.get(ExamSlot, legacy_id) is not None,
        )

print("\n===== METADATA ACCEPTANCE SUMMARY =====")
print(f"Passed: {sum(checks)}")
print(f"Failed: {len(checks) - sum(checks)}")
print(f"Total:  {len(checks)}")

if len(checks) != 12 or not all(checks):
    sys.exit(1)

print("[PASS] ALL 12 METADATA CHECKS PASSED.")
print("Only a temporary SQLite database was used.")
