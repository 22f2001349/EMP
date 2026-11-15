import logging
import smtplib
from email.mime.text import MIMEText
from calendar import monthrange
from collections import Counter
from pathlib import Path
from datetime import datetime, timedelta
from html import escape
from statistics import mean

from app.models import Booking, Course, Evaluation, Examination, ExamSlot, User, db
from app.services.slot_time import IST, slot_end_utc, slot_in_ist, slot_timezone_name
from config import Config


def _month_bounds(year, month):
    start = datetime(year, month, 1)
    last = monthrange(year, month)[1]
    end = datetime(year, month, last, 23, 59, 59)
    return start, end


def collect_monthly_stats(year=None, month=None):
    now = datetime.utcnow()
    if year is None or month is None:
        local_now = datetime.now(IST)
        period = local_now - timedelta(days=1) if local_now.day == 1 else local_now
        year, month = period.year, period.month
    start, end = _month_bounds(year, month)

    exams = Examination.query.all()

    # Attribute completed slots to their scheduled IST start month.
    # A historical UTC slot can start on the following IST date.
    candidate_slots = (
        ExamSlot.query
        .filter(
            ExamSlot.slot_date >= start.date() - timedelta(days=1),
            ExamSlot.slot_date <= end.date(),
            ExamSlot.status == "completed",
        )
        .all()
    )

    completed_slots = [
        slot
        for slot in candidate_slots
        if start.date()
        <= slot_in_ist(
            slot.slot_date,
            slot.start_time,
            slot_timezone_name(slot),
        ).date()
        <= end.date()
    ]
    conducted_exam_ids = {slot.examination_id for slot in completed_slots}
    completed_bookings = [
        booking for slot in completed_slots for booking in slot.bookings
        if booking.status == "completed"
    ]
    participant_ids = {booking.student_id for booking in completed_bookings}
    examiner_slots = Counter(slot.examiner_id for slot in completed_slots)
    examiner_ranking = sorted(examiner_slots.items(), key=lambda entry: (-entry[1], entry[0]))[:5]
    active_examiners = [
        {"name": db.session.get(User, examiner_id).full_name, "slots": count}
        for examiner_id, count in examiner_ranking
    ]
    pending_evaluations = Booking.query.join(ExamSlot).filter(
        Booking.status == "booked",
        ExamSlot.slot_date >= start.date() - timedelta(days=1),
        ExamSlot.slot_date <= end.date(),
        ExamSlot.status != "cancelled",
        ~Booking.evaluation.has(),
    ).all()
    pending_count = sum(
        slot_end_utc(booking.slot) <= now
        and start.date() <= slot_in_ist(
            booking.slot.slot_date, booking.slot.start_time, slot_timezone_name(booking.slot)
        ).date() <= end.date()
        for booking in pending_evaluations
    )

    bookings = Booking.query.filter(Booking.booked_at >= start, Booking.booked_at <= end).all()
    evaluations = Evaluation.query.filter(
        Evaluation.evaluated_at >= start, Evaluation.evaluated_at <= end
    ).all()

    scores = [ev.total_marks for ev in evaluations if ev.total_marks is not None]
    exam_rows = []
    for exam in exams:
        related_bookings = [b for b in bookings if b.slot and b.slot.examination_id == exam.id]
        related_evals = [
            ev
            for ev in evaluations
            if ev.booking and ev.booking.slot and ev.booking.slot.examination_id == exam.id
        ]
        exam_scores = [ev.total_marks for ev in related_evals]
        exam_rows.append(
            {
                "id": exam.id,
                "name": exam.name,
                "type": exam.exam_type,
                "status": exam.status,
                "bookings": len(related_bookings),
                "evaluations": len(related_evals),
                "average": round(mean(exam_scores), 2) if exam_scores else None,
            }
        )

    ranking = []
    student_scores = {}
    for ev in evaluations:
        student_scores.setdefault(ev.student_id, []).append(ev.total_marks)
    for student_id, values in student_scores.items():
        student = User.query.get(student_id)
        ranking.append(
            {
                "student_id": student_id,
                "name": student.full_name if student else str(student_id),
                "email": student.email if student else "",
                "attempts": len(values),
                "average": round(mean(values), 2),
                "total": round(sum(values), 2),
            }
        )
    ranking.sort(key=lambda row: row["average"], reverse=True)
    for index, row in enumerate(ranking, start=1):
        row["rank"] = index

    return {
        "year": year,
        "month": month,
        "generated_at": now.isoformat(),
        "totals": {
            "courses": Course.query.count(),
            "examinations": len(exams),
            "examinations_conducted": len(conducted_exam_ids),
            "participants": len(participant_ids),
            "examiners_involved": len(examiner_slots),
            "students_evaluated": len({evaluation.student_id for evaluation in evaluations}),
            "completed_bookings": len(completed_bookings),
            "pending_evaluations": pending_count,
            "students": User.query.filter_by(role="student").count(),
            "bookings_in_period": len(bookings),
            "cancellations_in_period": sum(1 for b in bookings if b.status == "cancelled"),
            "evaluations_in_period": len(evaluations),
            "average_score": round(mean(scores), 2) if scores else None,
        },
        "examinations": exam_rows,
        "ranking": ranking[:20],
        "active_examiners": active_examiners,
    }


def render_monthly_html(stats):
    rows = "".join(
        f"<tr><td>{e['id']}</td><td>{escape(str(e['name']))}</td><td>{escape(str(e['type']))}</td>"
        f"<td>{e['bookings']}</td><td>{e['evaluations']}</td><td>{e['average']}</td></tr>"
        for e in stats["examinations"]
    )
    ranks = "".join(
        f"<tr><td>{r['rank']}</td><td>{escape(str(r['name']))}</td><td>{escape(str(r['email']))}</td>"
        f"<td>{r['attempts']}</td><td>{r['average']}</td><td>{r['total']}</td></tr>"
        for r in stats["ranking"]
    )
    examiner_rows = "".join(
        f"<li>{escape(examiner['name'])}: {examiner['slots']} completed slots</li>"
        for examiner in stats["active_examiners"]
    )
    t = stats["totals"]
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>EMP monthly report</title>
<style>body{{font-family:sans-serif;margin:24px}} table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #ccc;padding:6px;text-align:left}}</style></head>
<body>
<h1>Examination Management Portal — Monthly activity report</h1>
<p>Period: {stats['year']}-{stats['month']:02d}. Generated at {stats['generated_at']}.</p>
<ul>
<li>Courses: {t['courses']}</li>
<li>Examinations: {t['examinations']}</li>
<li>Examinations conducted this month: {t['examinations_conducted']}</li>
<li>Participants this month: {t['participants']}</li>
<li>Examiners involved this month: {t['examiners_involved']}</li>
<li>Students: {t['students']}</li>
<li>Students evaluated: {t['students_evaluated']}</li>
<li>Completed bookings: {t['completed_bookings']}</li>
<li>Pending evaluations: {t['pending_evaluations']}</li>
<li>Bookings in period: {t['bookings_in_period']}</li>
<li>Cancellations in period: {t['cancellations_in_period']}</li>
<li>Evaluations in period: {t['evaluations_in_period']}</li>
<li>Average score: {t['average_score']}</li>
</ul>
<h2>Most active examiners</h2>
<ul>{examiner_rows or "<li>No completed slots this month.</li>"}</ul>
<h2>Examination activity</h2>
<table><thead><tr><th>ID</th><th>Name</th><th>Type</th><th>Bookings</th><th>Evaluations</th><th>Average</th></tr></thead>
<tbody>{rows}</tbody></table>
<h2>Student ranking (by average marks)</h2>
<table><thead><tr><th>Rank</th><th>Name</th><th>Email</th><th>Attempts</th><th>Average</th><th>Total</th></tr></thead>
<tbody>{ranks}</tbody></table>
</body></html>
"""



log = logging.getLogger(__name__)


def send_monthly_report_email(result):
    """Email the generated monthly HTML report to the administrator."""
    if not Config.SMTP_HOST:
        return {"status": "skipped_no_smtp"}

    recipient = (
        Config.ADMIN_NOTIFY_EMAIL or Config.ADMIN_EMAIL or ""
    ).strip()

    if not recipient:
        return {"status": "skipped_no_recipient"}

    try:
        html = Path(result["path"]).read_text(encoding="utf-8")
        stats = result["stats"]

        message = MIMEText(html, "html", "utf-8")
        message["Subject"] = (
            f"EMP Monthly Examination Report "
            f"{stats['year']:04d}-{stats['month']:02d}"
        )
        message["From"] = Config.SMTP_FROM
        message["To"] = recipient

        with smtplib.SMTP(
            Config.SMTP_HOST,
            Config.SMTP_PORT,
            timeout=8,
        ) as smtp:
            smtp.starttls()
            if Config.SMTP_USER:
                smtp.login(Config.SMTP_USER, Config.SMTP_PASSWORD)
            smtp.sendmail(
                Config.SMTP_FROM,
                [recipient],
                message.as_string(),
            )

        return {"status": "sent"}

    except Exception:
        log.exception("Monthly report email delivery failed")
        return {"status": "failed"}


def write_monthly_report(year=None, month=None):
    stats = collect_monthly_stats(year, month)
    Config.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"monthly-{stats['year']:04d}-{stats['month']:02d}.html"
    path = Config.REPORT_DIR / filename
    path.write_text(render_monthly_html(stats), encoding="utf-8")
    return {"path": str(path), "filename": filename, "stats": stats}
