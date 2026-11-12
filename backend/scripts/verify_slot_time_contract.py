"""Isolated slot timezone conversion tests; no database access."""

import importlib.util
import sys
from datetime import date, datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

helper_path = (
    Path(__file__).resolve().parent.parent
    / "app" / "services" / "slot_time.py"
)

spec = importlib.util.spec_from_file_location(
    "emp_slot_time_contract", helper_path
)

if spec is None or spec.loader is None:
    raise SystemExit("[STOP] Cannot load slot timezone helper")

module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

UTC = timezone.utc
IST = ZoneInfo("Asia/Kolkata")
DAY = date(2026, 11, 10)

def rejects(exception_type, operation):
    try:
        operation()
    except exception_type:
        return True
    except Exception:
        return False
    return False

cases = [
    (
        "IST morning start to UTC",
        lambda: module.slot_in_utc(DAY, time(10, 0), "Asia/Kolkata"),
        datetime(2026, 11, 10, 4, 30),
    ),
    (
        "IST morning end to UTC",
        lambda: module.slot_in_utc(DAY, time(10, 30), "Asia/Kolkata"),
        datetime(2026, 11, 10, 5, 0),
    ),
    (
        "IST midnight start to previous UTC day",
        lambda: module.slot_in_utc(DAY, time(0, 15), "Asia/Kolkata"),
        datetime(2026, 11, 9, 18, 45),
    ),
    (
        "IST midnight end to previous UTC day",
        lambda: module.slot_in_utc(DAY, time(0, 35), "Asia/Kolkata"),
        datetime(2026, 11, 9, 19, 5),
    ),
    (
        "UTC midnight crossing starts previous day",
        lambda: module.slot_in_utc(DAY, time(5, 15), "Asia/Kolkata"),
        datetime(2026, 11, 9, 23, 45),
    ),
    (
        "UTC midnight crossing ends next day",
        lambda: module.slot_in_utc(DAY, time(5, 45), "Asia/Kolkata"),
        datetime(2026, 11, 10, 0, 15),
    ),
    (
        "Legacy UTC morning unchanged",
        lambda: module.slot_in_utc(DAY, time(10, 0), "UTC"),
        datetime(2026, 11, 10, 10, 0),
    ),
    (
        "Legacy UTC late time unchanged",
        lambda: module.slot_in_utc(DAY, time(23, 55), "UTC"),
        datetime(2026, 11, 10, 23, 55),
    ),
    (
        "Legacy late UTC displayed next IST day",
        lambda: module.slot_in_ist(DAY, time(23, 55), "UTC"),
        datetime(2026, 11, 11, 5, 25, tzinfo=IST),
    ),
    (
        "Legacy daytime UTC converted to IST",
        lambda: module.slot_in_ist(DAY, time(15, 0), "UTC"),
        datetime(2026, 11, 10, 20, 30, tzinfo=IST),
    ),
    (
        "IST morning display unchanged",
        lambda: module.slot_in_ist(DAY, time(10, 0), "Asia/Kolkata"),
        datetime(2026, 11, 10, 10, 0, tzinfo=IST),
    ),
    (
        "IST midnight display unchanged",
        lambda: module.slot_in_ist(DAY, time(0, 15), "Asia/Kolkata"),
        datetime(2026, 11, 10, 0, 15, tzinfo=IST),
    ),
    (
        "IST calendar date across UTC boundary",
        lambda: module.calendar_date(
            "Asia/Kolkata",
            instant=datetime(2026, 11, 9, 20, 0, tzinfo=UTC),
        ),
        date(2026, 11, 10),
    ),
    (
        "UTC calendar date at same instant",
        lambda: module.calendar_date(
            "UTC",
            instant=datetime(2026, 11, 9, 20, 0, tzinfo=UTC),
        ),
        date(2026, 11, 9),
    ),
    (
        "Legacy UTC reminder date converts to IST",
        lambda: module.slot_in_ist(
            date(2026, 11, 9), time(20, 0), "UTC"
        ).date(),
        date(2026, 11, 10),
    ),
    (
        "Unknown timezone rejected",
        lambda: rejects(
            ValueError,
            lambda: module.slot_in_utc(DAY, time(10), "Europe/London"),
        ),
        True,
    ),
    (
        "Timezone-aware clock rejected",
        lambda: rejects(
            ValueError,
            lambda: module.slot_in_utc(
                DAY, time(10, tzinfo=UTC), "Asia/Kolkata"
            ),
        ),
        True,
    ),
    (
        "Naive reference instant rejected",
        lambda: rejects(
            ValueError,
            lambda: module.calendar_date(
                "Asia/Kolkata",
                instant=datetime(2026, 11, 9, 20, 0),
            ),
        ),
        True,
    ),
    (
        "Invalid date type rejected",
        lambda: rejects(
            TypeError,
            lambda: module.slot_in_utc(
                "2026-11-10", time(10), "Asia/Kolkata"
            ),
        ),
        True,
    ),
    (
        "Invalid time type rejected",
        lambda: rejects(
            TypeError,
            lambda: module.slot_in_utc(
                DAY, "10:00", "Asia/Kolkata"
            ),
        ),
        True,
    ),
]



from types import SimpleNamespace

legacy_slot = SimpleNamespace(
    slot_date=DAY,
    start_time=time(10, 0),
    end_time=time(10, 30),
)

utc_slot = SimpleNamespace(
    slot_date=DAY,
    start_time=time(10, 0),
    end_time=time(10, 30),
    timezone_metadata=SimpleNamespace(
        timezone_name="UTC"
    ),
)

ist_slot = SimpleNamespace(
    slot_date=DAY,
    start_time=time(5, 15),
    end_time=time(5, 45),
    timezone_metadata=SimpleNamespace(
        timezone_name="Asia/Kolkata"
    ),
)

invalid_slot = SimpleNamespace(
    slot_date=DAY,
    start_time=time(10, 0),
    end_time=time(10, 30),
    timezone_metadata=SimpleNamespace(
        timezone_name="Europe/Paris"
    ),
)

cases.extend([
    (
        "Missing metadata resolves to legacy UTC",
        lambda: module.slot_timezone_name(legacy_slot),
        "UTC",
    ),
    (
        "Explicit UTC metadata resolves correctly",
        lambda: module.slot_timezone_name(utc_slot),
        "UTC",
    ),
    (
        "IST metadata resolves correctly",
        lambda: module.slot_timezone_name(ist_slot),
        "Asia/Kolkata",
    ),
    (
        "Unsupported slot metadata rejected",
        lambda: rejects(
            ValueError,
            lambda: module.slot_timezone_name(invalid_slot),
        ),
        True,
    ),
    (
        "Legacy slot start remains UTC",
        lambda: module.slot_start_utc(legacy_slot),
        datetime(2026, 11, 10, 10, 0),
    ),
    (
        "Legacy slot end remains UTC",
        lambda: module.slot_end_utc(legacy_slot),
        datetime(2026, 11, 10, 10, 30),
    ),
    (
        "IST slot start crosses to previous UTC day",
        lambda: module.slot_start_utc(ist_slot),
        datetime(2026, 11, 9, 23, 45),
    ),
    (
        "IST slot end crosses to next UTC day",
        lambda: module.slot_end_utc(ist_slot),
        datetime(2026, 11, 10, 0, 15),
    ),
])

if len(cases) != 28:
    raise SystemExit("[STOP] Unexpected test count")


print("\n===== SLOT TIMEZONE CONTRACT =====")

failed = 0

for label, operation, expected in cases:
    try:
        actual = operation()
        passed = actual == expected
    except Exception as exc:
        actual = repr(exc)
        passed = False

    print(f"[{'PASS' if passed else 'FAIL'}] {label}")

    if not passed:
        failed += 1
        print(f"       Expected: {expected!r}")
        print(f"       Actual:   {actual!r}")

print("\n===== SLOT TIMEZONE SUMMARY =====")
print(f"Passed: {len(cases) - failed}")
print(f"Failed: {failed}")
print(f"Total:  {len(cases)}")
print("No application database or external service accessed.")

if failed:
    sys.exit(1)

print("[PASS] ALL 28 SLOT TIMEZONE CHECKS PASSED.")
