"""Deterministic UTC/IST slot-calendar validation tests.

No Flask application is started and no database is accessed.
"""

import sys
from datetime import date, datetime, time, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.routes import examiner as examiner_routes
from app.services.slot_time import calendar_date

# At 20:00 UTC on January 1, it is already January 2 IST.
fixed_instant = datetime(
    2030, 1, 1, 20, 0, tzinfo=timezone.utc
)

class FixedUTCDate(date):
    @classmethod
    def today(cls):
        return date(2030, 1, 1)

def slot_with_zone(zone):
    metadata = (
        None if zone is None
        else SimpleNamespace(timezone_name=zone)
    )
    return SimpleNamespace(
        slot_date=date(2030, 1, 3),
        start_time=time(10, 0),
        end_time=time(10, 30),
        timezone_metadata=metadata,
    )

legacy = slot_with_zone(None)
ist_existing = slot_with_zone("Asia/Kolkata")
utc_existing = slot_with_zone("UTC")

cases = [
    (
        "New IST slot rejects previous IST calendar day",
        None, "2030-01-01", "10:00", "10:30", "past",
    ),
    (
        "New IST slot accepts current IST calendar day",
        None, "2030-01-02", "10:00", "10:30", "ok",
    ),
    (
        "Legacy UTC slot accepts current UTC day",
        legacy, "2030-01-01", "10:00", "10:30", "ok",
    ),
    (
        "Legacy UTC slot rejects previous UTC day",
        legacy, "2029-12-31", "10:00", "10:30", "past",
    ),
    (
        "Existing IST slot rejects previous IST day",
        ist_existing, "2030-01-01",
        "10:00", "10:30", "past",
    ),
    (
        "Existing IST slot accepts current IST day",
        ist_existing, "2030-01-02",
        "10:00", "10:30", "ok",
    ),
    (
        "Explicit UTC slot accepts current UTC day",
        utc_existing, "2030-01-01",
        "10:00", "10:30", "ok",
    ),
    (
        "Explicit UTC slot rejects previous UTC day",
        utc_existing, "2029-12-31",
        "10:00", "10:30", "past",
    ),
    (
        "Equal start/end times remain rejected",
        None, "2030-01-02", "10:00", "10:00", "invalid",
    ),
    (
        "Malformed date remains rejected",
        None, "2030-02-31", "10:00", "10:30", "invalid",
    ),
]

failed = 0

print("\n===== IST CALENDAR REGRESSION CONTRACT =====")

def controlled_calendar(name):
    return calendar_date(name, instant=fixed_instant)

with (
    patch.object(
        examiner_routes, "date", FixedUTCDate
    ),
    patch.object(
        examiner_routes,
        "calendar_date",
        side_effect=controlled_calendar,
        create=True,
    ),
):
    for label, slot, day, start, end, expected in cases:
        payload = {
            "slot_date": day,
            "start_time": start,
            "end_time": end,
        }

        try:
            schedule, error = (
                examiner_routes.validate_slot_schedule(
                    payload, slot=slot
                )
            )

            if expected == "ok":
                passed = schedule is not None and error is None
            elif expected == "past":
                passed = (
                    schedule is None
                    and error == "Slot date cannot be in the past."
                )
            else:
                passed = schedule is None and bool(error)

        except Exception as exc:
            passed = False
            error = repr(exc)

        print(
            f"[{'PASS' if passed else 'FAIL'}] {label}"
        )

        if not passed:
            print(f"       Actual error: {error!r}")
            failed += 1

print("\n===== DATE VALIDATION SUMMARY =====")
print(f"Passed: {len(cases) - failed}")
print(f"Failed: {failed}")
print(f"Total: {len(cases)}")
print("No application database or external service accessed.")

if failed:
    sys.exit(2)

print("[PASS] ALL 10 DATE VALIDATION CHECKS PASSED.")
