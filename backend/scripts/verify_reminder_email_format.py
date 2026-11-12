"""Isolated examination reminder email formatting contract.

No Flask application, database, external SMTP, Redis, or Celery.
"""

import sys
from email import message_from_string
from pathlib import Path
from unittest.mock import patch

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.services import reminder_service
from config import Config

checks = []
sent = []

def check(label, condition):
    ok = bool(condition)
    checks.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {label}")

class FakeSMTP:
    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def starttls(self):
        pass

    def login(self, *args):
        pass

    def sendmail(self, sender, recipients, message):
        sent.append((sender, recipients, message))
        return {}

overnight = {
    "booking_id": 123,
    "student_id": 456,
    "email": "overnight@example.test",
    "full_name": "Overnight Student",
    "examination_id": 789,
    "examination": "Midnight Examination",
    "examination_date": "2030-01-02",
    "start_time": "23:45",
    "end_time": "00:15",
    "end_date": "2030-01-03",
    "examiner": "Test Examiner",
    "instructions": "Bring identification",
}

regular = {
    "booking_id": 124,
    "student_id": 457,
    "email": "daytime@example.test",
    "full_name": "Daytime Student",
    "examination_id": 790,
    "examination": "Morning Examination",
    "examination_date": "2030-01-02",
    "start_time": "10:00",
    "end_time": "10:30",
    "end_date": "2030-01-02",
    "examiner": "Test Examiner",
    "instructions": "Arrive early",
}

payload = {
    "upcoming_exam_reminders": [overnight, regular]
}

with (
    patch.object(reminder_service.smtplib, "SMTP", FakeSMTP),
    patch.object(Config, "SMTP_HOST", "isolated.invalid"),
    patch.object(Config, "SMTP_FROM", "noreply@example.test"),
    patch.object(Config, "SMTP_USER", ""),
):
    result = reminder_service._send_upcoming_exam_emails(payload)

def decoded(index):
    if len(sent) <= index:
        return "", None

    message = message_from_string(sent[index][2])
    raw = message.get_payload(decode=True)

    if raw is None:
        return "", message

    return raw.decode("utf-8"), message

overnight_body, overnight_message = decoded(0)
regular_body, regular_message = decoded(1)

print("\n===== MOCKED EMAIL CONTRACT =====")

check(
    "Email delivery function reports two successes",
    result.get("status") == "ok"
    and result.get("sent") == 2
    and result.get("failed") == 0,
)

check(
    "Exactly two independent messages created",
    len(sent) == 2,
)

check(
    "Overnight reminder addressed to correct student",
    len(sent) >= 1
    and sent[0][1] == ["overnight@example.test"],
)

check(
    "Daytime reminder addressed to correct student",
    len(sent) >= 2
    and sent[1][1] == ["daytime@example.test"],
)

check(
    "Subject identifies examination reminder",
    overnight_message is not None
    and overnight_message.get("Subject")
    == "EMP: Upcoming Examination Reminder",
)

check(
    "Overnight greeting separated from introduction",
    "Hello Overnight Student,\n\nThis is a reminder"
    in overnight_body,
)

check(
    "Overnight examination date has its own line",
    "Examination: Midnight Examination\nDate: 2030-01-02\n"
    in overnight_body,
)

check(
    "Overnight start and end times separated",
    "Start time: 23:45 (IST)\nEnd time: 00:15 (IST)\n"
    in overnight_body,
)

check(
    "Overnight end date appears on a separate line",
    "End time: 00:15 (IST)\nEnd date: 2030-01-03 (IST)\n"
    in overnight_body,
)

check(
    "Overnight email contains no literal backslash-n",
    "\\n" not in overnight_body,
)

check(
    "Daytime greeting separated from introduction",
    "Hello Daytime Student,\n\nThis is a reminder"
    in regular_body,
)

check(
    "Daytime examination details use separate lines",
    "Date: 2030-01-02\nStart time: 10:00 (IST)\n"
    "End time: 10:30 (IST)\n"
    in regular_body,
)

check(
    "Same-day examination omits unnecessary end-date note",
    "End date:" not in regular_body,
)

check(
    "Daytime email contains no literal backslash-n",
    "\\n" not in regular_body,
)

print("\n===== EMAIL REGRESSION SUMMARY =====")
passed = sum(checks)
failed = len(checks) - passed

print(f"Passed: {passed}")
print(f"Failed: {failed}")
print(f"Total: {len(checks)}")
print("All SMTP interactions were mocked.")
print("No database or external service was accessed.")

if len(checks) != 14:
    raise SystemExit("[STOP] Test definition count differs")

if failed:
    print("[EXPECTED RED] Reminder email formatting defect reproduced.")
    sys.exit(2)

print("[PASS] ALL 14 REMINDER EMAIL CHECKS PASSED.")
