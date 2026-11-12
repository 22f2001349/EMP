"""Isolated regression test for automatic IST slot creation."""

import os
import sys
import tempfile
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

with tempfile.TemporaryDirectory(
    prefix="emp-ist-creation-"
) as directory:

    root = Path(directory).resolve()
    database = root / "creation.db"

    os.environ.update({
        "DATABASE_URL": "sqlite:///" + str(database),
        "SEED_DEMO": "0",
        "REDIS_URL": "redis://127.0.0.1:1/13",
        "SMTP_HOST": "",
        "REMINDER_WEBHOOK_URL": "",
        "SECRET_KEY": "isolated-ist-creation-test-key-2026",
        "ADMIN_EMAIL": "creation-admin@example.test",
        "ADMIN_PASSWORD": "IsolatedCreationAdmin!2026",
    })

    from config import Config

    configured = Path(
        Config.SQLALCHEMY_DATABASE_URI.removeprefix(
            "sqlite:///"
        )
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
        Course, Examination, ExamAssignment,
        ExamSlot, User, db,
    )
    from app.services.slot_time import slot_end_utc

    app = create_app()
    app.config["TESTING"] = False
    client = app.test_client()

    with app.app_context():

        if Path(db.engine.url.database).resolve() != database:
            raise SystemExit("[STOP] Unexpected active database")

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        ist = ZoneInfo("Asia/Kolkata")

        future_day = (
            datetime.now(ist).date()
            + timedelta(days=20)
        )

        course = Course(
            code="TZCREATE",
            name="IST Creation Regression",
            status="active",
        )

        examiner = User(
            email="creation-examiner@example.test",
            full_name="IST Test Examiner",
            role="examiner",
            status="active",
        )
        examiner.set_password("IsolatedExaminer!2026")

        db.session.add_all([course, examiner])
        db.session.flush()

        exam = Examination(
            course_id=course.id,
            name="IST Creation Examination",
            exam_type="viva",
            status="slot_creation",
            slot_creation_start=now - timedelta(days=1),
            slot_creation_end=now + timedelta(days=1),
            booking_start=now + timedelta(days=2),
            booking_end=now + timedelta(days=10),
        )

        db.session.add(exam)
        db.session.flush()

        db.session.add(
            ExamAssignment(
                examination_id=exam.id,
                examiner_id=examiner.id,
            )
        )

        db.session.commit()

        login = client.post(
            "/api/auth/login",
            json={
                "email": examiner.email,
                "password": "IsolatedExaminer!2026",
            },
        )

        token = (
            login.get_json(silent=True) or {}
        ).get("token")

        if login.status_code != 200 or not token:
            raise SystemExit("[STOP] Examiner login failed")

        response = client.post(
            "/api/examiner/slots",
            headers={
                "Authorization": "Bearer " + token
            },
            json={
                "examination_id": exam.id,
                "slot_date": future_day.isoformat(),
                "start_time": "05:15",
                "end_time": "05:45",
                "max_capacity": 1,
            },
        )

        payload = response.get_json(silent=True) or {}

        if response.status_code != 201:
            raise SystemExit(
                f"[STOP] Slot creation failed: "
                f"HTTP {response.status_code} {payload}"
            )

        print("[PASS] Examiner API created the slot")

        slot_id = payload.get("slot", {}).get("id")
        slot = db.session.get(ExamSlot, slot_id)

        if slot is None:
            raise SystemExit("[STOP] Slot was not persisted")

        print("[PASS] Created slot persisted")

        if not (
            slot.slot_date == future_day
            and slot.start_time == time(5, 15)
            and slot.end_time == time(5, 45)
        ):
            raise SystemExit(
                "[STOP] Entered slot clock fields changed"
            )

        print("[PASS] Entered slot date and clock preserved")

        if slot.timezone_metadata is None:
            print(
                "[EXPECTED RED] New examiner slot has "
                "no timezone metadata."
            )
            print(
                "[NEXT FIX] Automatically attach "
                "Asia/Kolkata metadata on creation."
            )
            sys.exit(2)

        if (
            slot.timezone_metadata.timezone_name
            != "Asia/Kolkata"
        ):
            raise SystemExit("[STOP] Incorrect timezone metadata")

        print("[PASS] IST metadata automatically attached")

        expected_end = (
            datetime.combine(
                future_day, time(5, 45)
            )
            .replace(tzinfo=ist)
            .astimezone(timezone.utc)
            .replace(tzinfo=None)
        )

        if slot_end_utc(slot) != expected_end:
            raise SystemExit("[STOP] UTC conversion mismatch")

        print("[PASS] UTC slot end matches IST conversion")
        print("[PASS] AUTOMATIC IST CREATION CONTRACT VERIFIED")
        print("Only temporary SQLite data was used.")
