"""Isolated cached booking-availability regression."""

import fnmatch
import json
import os
import secrets
import sys
import tempfile
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

# Required when this file runs from backend/scripts.
BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

checks = []

def check(label, condition):
    passed = bool(condition)
    checks.append(passed)
    print(f"[{'PASS' if passed else 'FAIL'}] {label}")

with tempfile.TemporaryDirectory(
    prefix="emp-cache-freshness-"
) as directory:

    root = Path(directory).resolve()
    database = root / "freshness.db"

    os.environ.update({
        "DATABASE_URL": "sqlite:///" + str(database),
        "SEED_DEMO": "1",
        "ADMIN_EMAIL": "admin@emp.local",
        "ADMIN_PASSWORD": "Admin@123",
        "SECRET_KEY": secrets.token_urlsafe(48),
        "CACHE_TTL_SECONDS": "120",
        "REDIS_URL": "redis://127.0.0.1:0/0",
        "SMTP_HOST": "",
        "SMTP_USER": "",
        "SMTP_PASSWORD": "",
        "ADMIN_NOTIFY_EMAIL": "",
        "REMINDER_WEBHOOK_URL": "",
    })

    from config import Config

    if (
        Config.SQLALCHEMY_DATABASE_URI
        != "sqlite:///" + str(database)
        or not Config.SEED_DEMO
    ):
        raise SystemExit("[STOP] Database isolation failed")

    Config.EXPORT_DIR = root / "exports"
    Config.REPORT_DIR = root / "reports"
    Config.LOG_DIR = root / "logs"

    class FakeRedis:
        def __init__(self):
            self.clock = 0
            self.values = {}
            self.reads = Counter()

        def setex(self, key, ttl, value):
            self.values[key] = (
                self.clock + int(ttl),
                value,
            )

        def get(self, key):
            self.reads[key] += 1
            item = self.values.get(key)

            if item is None:
                return None

            expiration, value = item

            if self.clock >= expiration:
                self.values.pop(key, None)
                return None

            return value

        def scan_iter(self, match="*", count=100):
            return iter([
                key for key in list(self.values)
                if fnmatch.fnmatch(key, match)
                and self.get(key) is not None
            ])

        def delete(self, *keys):
            for key in keys:
                self.values.pop(key, None)

    fake = FakeRedis()

    import app.cache as cache
    cache.get_redis = lambda: fake

    from app import create_app
    from app.models import Course, Examination, db
    from app.services import rules

    app = create_app()
    app.config["TESTING"] = True
    client = app.test_client()

    with app.app_context():

        check(
            "Temporary SQLite database selected",
            Path(db.engine.url.database).resolve()
            == database,
        )

        login = client.post(
            "/api/auth/login",
            json={
                "email": "student1@emp.local",
                "password": "Student@123",
            },
        )

        token = (login.get_json() or {}).get("token")

        check(
            "Isolated student login",
            login.status_code == 200 and bool(token),
        )

        headers = {
            "Authorization": f"Bearer {token}"
        }

        initial = datetime(2030, 1, 1, 12, 0)
        boundary = initial + timedelta(seconds=30)

        course = Course(
            code="FRESHNESS101",
            name="Cache Freshness Regression",
            status="active",
        )

        db.session.add(course)
        db.session.flush()

        closing = Examination(
            course_id=course.id,
            name="Closing Window",
            exam_type="viva",
            duration_minutes=20,
            max_marks=100,
            status="booking_open",
            booking_start=initial - timedelta(hours=1),
            booking_end=boundary,
        )

        opening = Examination(
            course_id=course.id,
            name="Opening Window",
            exam_type="viva",
            duration_minutes=20,
            max_marks=100,
            status="booking_open",
            booking_start=boundary,
            booking_end=initial + timedelta(days=1),
        )

        db.session.add_all([closing, opening])
        db.session.commit()

        def listing(at, query=""):
            with patch.object(
                rules, "now", return_value=at
            ):
                response = client.get(
                    "/api/student/examinations" + query,
                    headers=headers,
                )

            rows = {
                item["id"]: item
                for item in (
                    response.get_json() or {}
                ).get("examinations", [])
            }

            return response.status_code, rows

        status, before = listing(initial)

        check(
            "Initial examination listing succeeds",
            status == 200
            and closing.id in before
            and opening.id in before,
        )

        check(
            "Closing window initially open",
            before[closing.id]["booking_open"] is True,
        )

        check(
            "Opening window initially closed",
            before[opening.id]["booking_open"] is False,
        )

        key = "emp:student:examinations::"

        check(
            "Original listing stored in Redis cache",
            key in fake.values,
        )

        filtered_status, filtered_before = listing(
            initial, "?q=Closing"
        )

        filtered_key = (
            "emp:student:examinations:closing:"
        )

        check(
            "Filtered examination listing cached",
            filtered_status == 200
            and filtered_key in fake.values
            and closing.id in filtered_before,
        )

        fake.clock += 60
        later = initial + timedelta(seconds=60)

        old_reads = fake.reads[key]
        status, after = listing(later)

        check(
            "Existing cache entry reused",
            status == 200
            and fake.reads[key] > old_reads
            and key in fake.values,
        )

        check(
            "Closed window shows fresh closed flag",
            after[closing.id]["booking_open"] is False,
        )

        check(
            "Opened window shows fresh open flag",
            after[opening.id]["booking_open"] is True,
        )

        filtered_status, filtered_after = listing(
            later, "?q=Closing"
        )

        check(
            "Filtered cache also refreshes availability",
            filtered_status == 200
            and filtered_after[closing.id]["booking_open"]
            is False,
        )

        stored = json.loads(fake.values[key][1])
        stored_rows = {
            item["id"]: item
            for item in stored["examinations"]
        }

        check(
            "Cached snapshot retained without rewrite",
            stored_rows[closing.id]["booking_open"] is True
            and stored_rows[opening.id]["booking_open"]
            is False,
        )

        with patch.object(
            rules, "now", return_value=later
        ):
            check(
                "Displayed values match live booking rules",
                after[closing.id]["booking_open"]
                == rules.can_book(closing)
                and after[opening.id]["booking_open"]
                == rules.can_book(opening),
            )

        fake.clock += 61
        status, refreshed = listing(
            initial + timedelta(seconds=121)
        )

        check(
            "TTL expiration still refreshes listing",
            status == 200
            and refreshed[closing.id]["booking_open"]
            is False
            and refreshed[opening.id]["booking_open"]
            is True,
        )

        db.session.remove()

passed = sum(checks)
failed = len(checks) - passed

print("\n===== CACHE FRESHNESS SUMMARY =====")
print("Passed:", passed)
print("Failed:", failed)
print("Total:", len(checks))
print("Normal database and Redis were not accessed.")

if failed or passed != 14:
    raise SystemExit(1)

print("[PASS] CACHE FRESHNESS REGRESSION PASSED")
