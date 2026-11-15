"""Isolated API chronological ordering contract.

Tests administrator, examiner, and student endpoints
using temporary SQLite and local Flask JWT login.

No existing EMP database, SMTP, Redis, or Celery accessed.
"""

import os
import secrets
import sys
import tempfile
from datetime import date, time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

checks = []
failures = []

def check(label, condition):
    ok = bool(condition)
    checks.append(ok)

    if not ok:
        failures.append(label)

    print(f"[{'PASS' if ok else 'FAIL'}] {label}")


with tempfile.TemporaryDirectory(
    prefix="emp-slot-chronological-order-"
) as directory:

    root = Path(directory).resolve()
    database = root / "ordering.db"

    database_uri = "sqlite:///" + str(database)

    # Set isolation variables before importing application code.
    os.environ["DATABASE_URL"] = database_uri
    os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
    os.environ["ADMIN_PASSWORD"] = secrets.token_urlsafe(24)
    os.environ["SEED_DEMO"] = "0"

    examiner_password = secrets.token_urlsafe(24)
    student_password = secrets.token_urlsafe(24)

    from config import Config

    if Config.SQLALCHEMY_DATABASE_URI != database_uri:
        raise SystemExit(
            "[STOP] Database configuration is not isolated"
        )

    Config.SEED_DEMO = False
    Config.EXPORT_DIR = root / "exports"
    Config.REPORT_DIR = root / "reports"
    Config.LOG_DIR = root / "logs"

    from app import create_app
    from app.models import (
        Course, Examination, ExamSlot,
        SlotTimezone, User, db,
    )
    from app.services.slot_time import slot_start_utc

    app = create_app()

    with app.app_context():

        if Path(db.engine.url.database).resolve() != database:
            raise SystemExit(
                "[STOP] Runtime database isolation failed"
            )

        course = Course(
            code="TZORDER",
            name="Chronological Ordering Contract",
            status="active",
        )

        examiner = User(
            email="ordering-examiner@example.test",
            full_name="Ordering Examiner",
            role="examiner",
            status="active",
        )
        examiner.set_password(examiner_password)

        student = User(
            email="ordering-student@example.test",
            full_name="Ordering Student",
            role="student",
            status="active",
        )
        student.set_password(student_password)

        db.session.add_all([course, examiner, student])
        db.session.flush()

        examination = Examination(
            course_id=course.id,
            name="Mixed Timezone Ordering Examination",
            exam_type="viva",
            status="active",
        )

        db.session.add(examination)
        db.session.flush()

        ids = {}

        def create_slot(name, day, start, end, zone=None):

            slot = ExamSlot(
                examination_id=examination.id,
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

        # Deliberately insert in the wrong chronological order.

        # B: 2 Jan, 04:00 UTC = 09:30 IST.
        create_slot(
            "B",
            date(2030, 1, 2),
            time(4, 0),
            time(4, 20),
        )

        # A: 2 Jan, 08:00 IST = 02:30 UTC.
        create_slot(
            "A",
            date(2030, 1, 2),
            time(8, 0),
            time(8, 20),
            zone="Asia/Kolkata",
        )

        # D: 2 Jan, 06:00 IST = 00:30 UTC.
        create_slot(
            "D",
            date(2030, 1, 2),
            time(6, 0),
            time(6, 20),
            zone="Asia/Kolkata",
        )

        # C: 1 Jan, 23:00 UTC = 2 Jan, 04:30 IST.
        create_slot(
            "C",
            date(2030, 1, 1),
            time(23, 0),
            time(23, 20),
        )

        db.session.commit()

        expected_names = ["C", "D", "A", "B"]
        expected_ids = [ids[name] for name in expected_names]

        fixtures = {
            name: db.session.get(ExamSlot, slot_id)
            for name, slot_id in ids.items()
        }

        actual_utc_order = [
            name for name in sorted(
                ids, key=lambda item: slot_start_utc(fixtures[item])
            )
        ]

        original_sql_order = [
            slot.id
            for slot in ExamSlot.query.order_by(
                ExamSlot.slot_date,
                ExamSlot.start_time,
            ).all()
        ]

        print("\n===== CHECK ISOLATED FIXTURES =====")

        check(
            "Four distinct slots created",
            len(ids) == 4
            and len(set(ids.values())) == 4,
        )

        check(
            "Expected order agrees with UTC start instants",
            actual_utc_order == expected_names,
        )

        check(
            "Stored SQL ordering exposes the defect",
            original_sql_order != expected_ids,
        )

        check(
            "Historical slots retain absent timezone metadata",
            fixtures["B"].timezone_metadata is None
            and fixtures["C"].timezone_metadata is None,
        )

        check(
            "New slots carry explicit IST metadata",
            fixtures["A"].timezone_metadata.timezone_name
            == "Asia/Kolkata"
            and fixtures["D"].timezone_metadata.timezone_name
            == "Asia/Kolkata",
        )

        client = app.test_client()

        def login(email, password):
            response = client.post(
                "/api/auth/login",
                json={
                    "email": email,
                    "password": password,
                },
            )

            payload = response.get_json(silent=True) or {}
            token = payload.get("token")

            if response.status_code != 200 or not token:
                raise SystemExit(
                    "[STOP] Isolated authentication failed: "
                    f"{email}, HTTP {response.status_code}, "
                    f"{payload}"
                )

            return {
                "Authorization": "Bearer " + token
            }

        admin_headers = login(
            Config.ADMIN_EMAIL,
            Config.ADMIN_PASSWORD,
        )
        examiner_headers = login(
            examiner.email,
            examiner_password,
        )
        student_headers = login(
            student.email,
            student_password,
        )

        responses = {
            "Administrator": client.get(
                "/api/admin/slots",
                headers=admin_headers,
            ),
            "Examiner": client.get(
                "/api/examiner/slots",
                headers=examiner_headers,
            ),
            "Student": client.get(
                "/api/student/examinations/"
                + str(examination.id),
                headers=student_headers,
            ),
        }

        print("\n===== ACTUAL API ORDERING CONTRACT =====")

        expected_order_failures = {
            "Administrator: chronological order",
            "Examiner: chronological order",
            "Student: chronological order",
        }

        endpoint_slots = {}

        for name, response in responses.items():

            payload = response.get_json(silent=True) or {}

            check(
                f"{name}: successful HTTP response",
                response.status_code == 200,
            )

            if (
                response.status_code != 200
                or not isinstance(payload.get("slots"), list)
            ):
                raise SystemExit(
                    f"[STOP] {name} endpoint response differs: "
                    f"HTTP {response.status_code}, {payload}"
                )

            rows = payload["slots"]
            endpoint_slots[name] = rows

            actual_ids = [
                row.get("id") for row in rows
            ]

            print(
                f"{name} actual slot IDs: {actual_ids}"
            )

            print(
                f"{name} expected IDs: {expected_ids}"
            )

            check(
                f"{name}: all four expected slots returned",
                len(rows) == 4
                and set(actual_ids) == set(expected_ids),
            )

            check(
                f"{name}: chronological order",
                actual_ids == expected_ids,
            )

        print("\n===== SERIALIZATION COMPATIBILITY =====")

        admin_by_id = {
            item["id"]: item
            for item in endpoint_slots["Administrator"]
        }

        check(
            "Legacy UTC start converted to 04:30 IST",
            admin_by_id[ids["C"]].get("display_date")
            == "2030-01-02"
            and admin_by_id[ids["C"]].get(
                "display_start_time"
            ) == "04:30",
        )

        check(
            "First IST slot stays at 06:00 IST",
            admin_by_id[ids["D"]].get("display_date")
            == "2030-01-02"
            and admin_by_id[ids["D"]].get(
                "display_start_time"
            ) == "06:00",
        )

        check(
            "Second IST slot stays at 08:00 IST",
            admin_by_id[ids["A"]].get("display_date")
            == "2030-01-02"
            and admin_by_id[ids["A"]].get(
                "display_start_time"
            ) == "08:00",
        )

        check(
            "Later UTC slot displays as 09:30 IST",
            admin_by_id[ids["B"]].get("display_date")
            == "2030-01-02"
            and admin_by_id[ids["B"]].get(
                "display_start_time"
            ) == "09:30",
        )

        print("\n===== ORIGINAL DATA PRESERVATION =====")

        check(
            "Historical UTC stored fields unchanged",
            admin_by_id[ids["B"]].get("slot_date")
            == "2030-01-02"
            and admin_by_id[ids["B"]].get("start_time")
            == "04:00",
        )

        check(
            "IST stored fields unchanged",
            admin_by_id[ids["A"]].get("slot_date")
            == "2030-01-02"
            and admin_by_id[ids["A"]].get("start_time")
            == "08:00",
        )

        print("\n===== REGRESSION SUMMARY =====")

        passed = sum(checks)
        failed = len(checks) - passed

        print(f"Passed: {passed}")
        print(f"Failed: {failed}")
        print(f"Total: {len(checks)}")
        print("Only temporary SQLite was used.")

        if len(checks) != 20:
            raise SystemExit(
                "[STOP] Unexpected regression test count"
            )

        if failed:
            if set(failures) != expected_order_failures:
                raise SystemExit(
                    "[STOP] Unexpected test failures: "
                    + repr(failures)
                )

            print(
                "[EXPECTED RED] Three endpoints still sort "
                "by stored date/time."
            )
            sys.exit(2)

        print(
            "[PASS] ALL 20 CHRONOLOGICAL "
            "ORDERING CHECKS PASSED."
        )
