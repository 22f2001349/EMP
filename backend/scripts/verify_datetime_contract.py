"""Isolated datetime parser contract checks; no database access."""

import importlib.util
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

rules_path = (
    Path(__file__).resolve().parent.parent
    / "app" / "services" / "rules.py"
)

spec = importlib.util.spec_from_file_location(
    "emp_datetime_contract_rules", rules_path
)

module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

checks = []

def check(label, condition):
    ok = bool(condition)
    checks.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {label}", flush=True)

expected = datetime(2026, 11, 8, 12, 30)

cases = [
    ("Naive minute", "2026-11-08T12:30", expected),
    ("Naive seconds", "2026-11-08T12:30:00", expected),
    ("UTC Z minute", "2026-11-08T12:30Z", expected),
    ("UTC Z seconds", "2026-11-08T12:30:00Z", expected),
    ("IST offset", "2026-11-08T18:00:00+05:30", expected),
    ("Negative offset", "2026-11-08T08:30:00-04:00", expected),
    ("Explicit UTC offset", "2026-11-08T12:30:00+00:00", expected),
    ("Date only", "2026-11-08", datetime(2026, 11, 8)),
    (
        "Offset with microseconds",
        "2026-11-08T18:00:00.250000+05:30",
        expected.replace(microsecond=250000),
    ),
    (
        "Previous-day negative offset",
        "2026-11-07T23:30:00-07:00",
        datetime(2026, 11, 8, 6, 30),
    ),
    (
        "Next-day positive offset",
        "2026-11-09T02:30:00+14:00",
        expected,
    ),
    ("Invalid input", "not-a-date", None),
    ("Empty input", "", None),
    ("Missing input", None, None),
]

print("\n===== DATETIME PARSER CONTRACT =====")

for label, value, wanted in cases:
    actual = module.parse_datetime(value)
    check(
        label,
        actual == wanted
        and (actual is None or actual.tzinfo is None),
    )

exam = SimpleNamespace(
    results_published=False,
    status="slot_creation",
    slot_creation_start=module.parse_datetime(
        "2026-11-08T18:00:00+05:30"
    ),
    slot_creation_end=module.parse_datetime(
        "2026-11-08T19:00:00+05:30"
    ),
    booking_start=module.parse_datetime(
        "2026-11-08T18:00:00+05:30"
    ),
    booking_end=None,
)

print("\n===== SCHEDULING BOUNDARIES =====")

check(
    "Creation before UTC start rejected",
    not module.can_create_slots(
        exam, current=datetime(2026, 11, 8, 12, 29)
    ),
)

check(
    "Creation at UTC start permitted",
    module.can_create_slots(
        exam, current=datetime(2026, 11, 8, 12, 30)
    ),
)

check(
    "Slot modification before booking permitted",
    module.can_update_slots(
        exam, current=datetime(2026, 11, 8, 12, 29)
    ),
)

check(
    "Slot modification at booking start rejected",
    not module.can_update_slots(
        exam, current=datetime(2026, 11, 8, 12, 30)
    ),
)

passed = sum(checks)
failed = len(checks) - passed

print("\n===== DATETIME CONTRACT SUMMARY =====")
print(f"Passed: {passed}")
print(f"Failed: {failed}")
print(f"Total:  {len(checks)}")
print("No application database or external service accessed.")

if failed:
    sys.exit(1)

print("[PASS] ALL 18 DATETIME CHECKS PASSED.")
