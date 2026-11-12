import csv
import uuid
from datetime import datetime
from pathlib import Path

from app.models import Booking, Evaluation, Examination, ExportJob, User, db
from app.services.slot_time import slot_in_ist, slot_timezone_name
from config import Config

ALLOWED_EXPORT_TYPES = ("bookings", "evaluations", "examinations")
STUDENT_EXPORT_TYPE = "student_history"


def _safe_csv_cell(value):
    """Prevent spreadsheet formula execution in exported text fields."""
    if value is None:
        return ""
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _slot_ist_export_values(slot):
    """IST start/end fields and original slot timezone for CSV exports."""
    if (
        slot is None
        or slot.slot_date is None
        or slot.start_time is None
        or slot.end_time is None
    ):
        return ("", "", "", "", "")

    timezone_name = slot_timezone_name(slot)

    start_ist = slot_in_ist(
        slot.slot_date,
        slot.start_time,
        timezone_name,
    )
    end_ist = slot_in_ist(
        slot.slot_date,
        slot.end_time,
        timezone_name,
    )

    return (
        start_ist.date().isoformat(),
        start_ist.strftime("%H:%M"),
        end_ist.date().isoformat(),
        end_ist.strftime("%H:%M"),
        timezone_name,
    )


def create_student_export_job(student):
    if student.role != "student":
        return None, "Only students can export examination history."
    job = ExportJob(
        requested_by=student.id,
        export_type=STUDENT_EXPORT_TYPE,
        status="pending",
    )
    db.session.add(job)
    db.session.commit()
    return job, None


def create_export_job(admin_user, export_type):
    if export_type not in ALLOWED_EXPORT_TYPES:
        return None, f"export_type must be one of: {', '.join(ALLOWED_EXPORT_TYPES)}"
    job = ExportJob(
        requested_by=admin_user.id,
        export_type=export_type,
        status="pending",
    )
    db.session.add(job)
    db.session.commit()
    return job, None


def _safe_name(name):
    name = Path(name).name
    if not name.endswith(".csv") or ".." in name:
        return None
    return name


def run_export_job(job_id):
    job = ExportJob.query.get(job_id)
    if not job:
        return None, "Export job not found."
    job.status = "running"
    db.session.commit()
    Config.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}.csv"
    path = Config.EXPORT_DIR / stored
    try:
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            if job.export_type == STUDENT_EXPORT_TYPE:
                requester = db.session.get(User, job.requested_by)
                if requester is None or requester.role != "student":
                    raise ValueError("Invalid student export requester.")

                writer.writerow([
                    "Student ID",
                    "Examination Name",
                    "Course",
                    "Examination Date",
                    "Examiner",
                    "Marks Obtained",
                    "Booking Status",
                    "Examination Date (IST)",
                    "Start Time (IST)",
                    "End Date (IST)",
                    "End Time (IST)",
                    "Stored Slot Timezone",
                ])

                bookings = (
                    Booking.query
                    .filter_by(student_id=requester.id)
                    .order_by(Booking.id)
                    .all()
                )

                for booking in bookings:
                    slot = booking.slot
                    exam = slot.examination if slot else None
                    examiner = slot.examiner if slot else None
                    ist_values = _slot_ist_export_values(slot)
                    evaluation = booking.evaluation

                    marks = ""
                    if (
                        exam is not None
                        and exam.results_published
                        and evaluation is not None
                    ):
                        marks = evaluation.total_marks

                    writer.writerow([
                        requester.id,
                        _safe_csv_cell(exam.name if exam else ""),
                        _safe_csv_cell(
                            exam.course.code if exam and exam.course else ""
                        ),
                        slot.slot_date.isoformat()
                        if slot and slot.slot_date else "",
                        _safe_csv_cell(
                            examiner.full_name if examiner else ""
                        ),
                        marks,
                        booking.status,
                        *ist_values,
                    ])

            elif job.export_type == "bookings":
                writer.writerow(
                    [
                        "booking_id",
                        "student_email",
                        "examination",
                        "slot_date",
                        "start_time",
                        "examiner_email",
                        "status",
                        "booked_at",
                        "slot_date_ist",
                        "start_time_ist",
                        "end_date_ist",
                        "end_time_ist",
                        "slot_timezone",
                    ]
                )
                for booking in Booking.query.order_by(Booking.id).all():
                    slot = booking.slot
                    exam = slot.examination if slot else None
                    examiner = slot.examiner if slot else None
                    ist_values = _slot_ist_export_values(slot)
                    writer.writerow(
                        [
                            booking.id,
                            booking.student.email if booking.student else "",
                            exam.name if exam else "",
                            slot.slot_date.isoformat() if slot and slot.slot_date else "",
                            slot.start_time.strftime("%H:%M") if slot and slot.start_time else "",
                            examiner.email if examiner else "",
                            booking.status,
                            booking.booked_at.isoformat() if booking.booked_at else "",
                            *ist_values,
                        ]
                    )
            elif job.export_type == "evaluations":
                writer.writerow(
                    [
                        "evaluation_id",
                        "booking_id",
                        "student_email",
                        "examiner_email",
                        "examination",
                        "total_marks",
                        "status",
                        "evaluated_at",
                    ]
                )
                for ev in Evaluation.query.order_by(Evaluation.id).all():
                    booking = ev.booking
                    slot = booking.slot if booking else None
                    exam = slot.examination if slot else None
                    examiner = User.query.get(ev.examiner_id)
                    writer.writerow(
                        [
                            ev.id,
                            ev.booking_id,
                            booking.student.email if booking and booking.student else "",
                            examiner.email if examiner else "",
                            exam.name if exam else "",
                            ev.total_marks,
                            ev.status,
                            ev.evaluated_at.isoformat() if ev.evaluated_at else "",
                        ]
                    )
            else:
                writer.writerow(
                    [
                        "examination_id",
                        "course_code",
                        "name",
                        "exam_type",
                        "status",
                        "max_marks",
                        "results_published",
                    ]
                )
                for exam in Examination.query.order_by(Examination.id).all():
                    writer.writerow(
                        [
                            exam.id,
                            exam.course.code if exam.course else "",
                            exam.name,
                            exam.exam_type,
                            exam.status,
                            exam.max_marks,
                            exam.results_published,
                        ]
                    )
        job.stored_name = stored
        job.status = "completed"
        job.completed_at = datetime.utcnow()
        job.error_message = ""
        db.session.commit()
        return job, None
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        job.completed_at = datetime.utcnow()
        db.session.commit()
        if path.exists():
            path.unlink()
        return job, str(exc)


def resolve_export_path(job):
    name = _safe_name(job.stored_name or "")
    if not name:
        return None
    path = (Config.EXPORT_DIR / name).resolve()
    export_root = Config.EXPORT_DIR.resolve()
    if export_root not in path.parents and path != export_root:
        return None
    if not path.is_file():
        return None
    return path
