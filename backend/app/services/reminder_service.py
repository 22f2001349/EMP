import json
import logging
import smtplib
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from email.mime.text import MIMEText
from urllib import request as urlrequest
from urllib.error import URLError

from app.models import Booking, ExamAssignment, ExamSlot, Examination, User
from app.services.booking_service import active_booking_for_exam
from app.services.rules import can_book, can_create_slots
from app.services.slot_time import slot_in_ist, slot_timezone_name
from config import Config

log = logging.getLogger(__name__)


def collect_reminder_payload():
    students = User.query.filter_by(role="student", status="active").all()
    open_exams = [exam for exam in Examination.query.filter_by(status="booking_open").all() if can_book(exam)]
    student_reminders = []
    for exam in open_exams:
        for student in students:
            if active_booking_for_exam(student.id, exam.id):
                continue
            student_reminders.append(
                {
                    "student_id": student.id,
                    "email": student.email,
                    "full_name": student.full_name,
                    "examination_id": exam.id,
                    "examination": exam.name,
                    "booking_end": exam.booking_end.isoformat() if exam.booking_end else None,
                }
            )

    # Remind students about booked examinations taking place tomorrow.
    tomorrow = (
        datetime.now(ZoneInfo("Asia/Kolkata")).date()
        + timedelta(days=1)
    )

    upcoming_exam_reminders = []

    upcoming_bookings = (
        Booking.query
        .join(ExamSlot, Booking.slot_id == ExamSlot.id)
        .filter(
            Booking.status == "booked",
            # An IST examination may fall on the prior UTC date.
            ExamSlot.slot_date.in_((
                tomorrow - timedelta(days=1), tomorrow
            )),
        )
        .order_by(Booking.id)
        .all()
    )

    for booking in upcoming_bookings:
        student = booking.student
        slot = booking.slot
        zone = slot_timezone_name(slot)
        start_ist = slot_in_ist(
            slot.slot_date, slot.start_time, zone
        )
        if start_ist.date() != tomorrow:
            continue
        end_ist = slot_in_ist(
            slot.slot_date, slot.end_time, zone
        )

        if not student or student.role != "student":
            continue

        if student.status != "active" or not student.email:
            continue

        exam = slot.examination
        examiner = slot.examiner

        if not exam:
            continue

        upcoming_exam_reminders.append({
            "booking_id": booking.id,
            "student_id": student.id,
            "email": student.email,
            "full_name": student.full_name,
            "examination_id": exam.id,
            "examination": exam.name,
            "examination_date": start_ist.date().isoformat(),
            "start_time": start_ist.strftime("%H:%M"),
            "end_time": end_ist.strftime("%H:%M"),
            "end_date": end_ist.date().isoformat(),
            "examiner": examiner.full_name if examiner else "",
            "instructions": exam.instructions or "",
        })

    examiner_reminders = []
    for exam in Examination.query.filter_by(status="slot_creation").all():
        if not can_create_slots(exam):
            continue
        for assignment in ExamAssignment.query.filter_by(examination_id=exam.id).all():
            has_slot = ExamSlot.query.filter_by(
                examination_id=exam.id, examiner_id=assignment.examiner_id
            ).first()
            if has_slot:
                continue
            examiner = assignment.examiner
            if not examiner or examiner.status != "active":
                continue
            examiner_reminders.append(
                {
                    "examiner_id": examiner.id,
                    "email": examiner.email,
                    "full_name": examiner.full_name,
                    "examination_id": exam.id,
                    "examination": exam.name,
                }
            )

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "student_reminders": student_reminders,
        "upcoming_exam_reminders": upcoming_exam_reminders,
        "examiner_reminders": examiner_reminders,
        "counts": {
            "students": len(student_reminders),
            "upcoming_exams": len(upcoming_exam_reminders),
            "examiners": len(examiner_reminders),
        },
    }


def _write_log(payload):
    Config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    path = Config.LOG_DIR / f"reminders-{datetime.utcnow().date().isoformat()}.log"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload) + "\n")
    return str(path)


def _post_webhook(payload):
    url = (Config.REMINDER_WEBHOOK_URL or "").strip()
    if not url:
        return "skipped"
    body = json.dumps({"text": "EMP daily reminders", "payload": payload}).encode("utf-8")
    req = urlrequest.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlrequest.urlopen(req, timeout=8) as resp:
            return f"ok:{resp.status}"
    except URLError as exc:
        log.warning("Reminder webhook failed: %s", exc)
        return f"failed:{exc}"


def _send_email(payload):
    if not Config.SMTP_HOST:
        return "skipped"
    target = (Config.ADMIN_NOTIFY_EMAIL or Config.SMTP_FROM or "").strip()
    if not target:
        return "skipped"
    text = (
        "EMP daily reminders\n"
        f"Students without a booking: {payload['counts']['students']}\n"
        f"Examiners without slots: {payload['counts']['examiners']}\n"
        f"{json.dumps(payload, indent=2)}"
    )
    message = MIMEText(text)
    message["Subject"] = "EMP daily reminders"
    message["From"] = Config.SMTP_FROM
    message["To"] = target
    try:
        with smtplib.SMTP(Config.SMTP_HOST, Config.SMTP_PORT, timeout=8) as smtp:
            smtp.starttls()
            if Config.SMTP_USER:
                smtp.login(Config.SMTP_USER, Config.SMTP_PASSWORD)
            smtp.sendmail(Config.SMTP_FROM, [target], message.as_string())
        return "ok"
    except Exception as exc:
        log.warning("Reminder email failed: %s", exc)
        return f"failed:{exc}"



def _send_upcoming_exam_emails(payload):
    """Send each student their own upcoming examination reminder."""
    reminders = payload.get("upcoming_exam_reminders", [])

    if not reminders:
        return {"status": "no_recipients", "sent": 0, "failed": 0}

    if not Config.SMTP_HOST:
        return {
            "status": "skipped_no_smtp",
            "sent": 0,
            "failed": 0,
        }

    sent = 0
    failed = 0

    for reminder in reminders:
        recipient = reminder.get("email", "").strip()
        if not recipient:
            failed += 1
            continue

        end_date_note = (
            f"End date: {reminder['end_date']} (IST)\n"
            if reminder.get("end_date")
            and reminder["end_date"] != reminder["examination_date"]
            else ""
        )

        body = (
            f"Hello {reminder['full_name']},\n\n"
            "This is a reminder about your upcoming examination.\n\n"
            f"Examination: {reminder['examination']}\n"
            f"Date: {reminder['examination_date']}\n"
            f"Start time: {reminder['start_time']} (IST)\n"
            f"End time: {reminder['end_time']} (IST)\n"
            f"{end_date_note}"
            f"Examiner: {reminder['examiner']}\n"
            f"Instructions: {reminder['instructions']}\n"
            f"Booking ID: {reminder['booking_id']}\n\n"
            "Examination Management Portal"
        )

        message = MIMEText(body, "plain", "utf-8")
        message["Subject"] = "EMP: Upcoming Examination Reminder"
        message["From"] = Config.SMTP_FROM
        message["To"] = recipient

        try:
            with smtplib.SMTP(
                Config.SMTP_HOST,
                Config.SMTP_PORT,
                timeout=8,
            ) as smtp:
                smtp.starttls()
                if Config.SMTP_USER:
                    smtp.login(
                        Config.SMTP_USER,
                        Config.SMTP_PASSWORD,
                    )
                smtp.sendmail(
                    Config.SMTP_FROM,
                    [recipient],
                    message.as_string(),
                )
            sent += 1
        except Exception:
            failed += 1
            log.exception("Student examination reminder delivery failed")

    return {
        "status": "ok" if failed == 0 else "partial_failure",
        "sent": sent,
        "failed": failed,
    }


def send_daily_reminders():
    payload = collect_reminder_payload()
    result = {
        "log_file": _write_log(payload),
        "webhook": _post_webhook(payload),
        "email": _send_email(payload),
        "upcoming_email": _send_upcoming_exam_emails(payload),
        "counts": payload["counts"],
    }
    return result
