import csv
import uuid
from datetime import datetime
from pathlib import Path

from app.models import Booking, Evaluation, Examination, ExportJob, User, db
from config import Config

ALLOWED_EXPORT_TYPES = ("bookings", "evaluations", "examinations")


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
            if job.export_type == "bookings":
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
                    ]
                )
                for booking in Booking.query.order_by(Booking.id).all():
                    slot = booking.slot
                    exam = slot.examination if slot else None
                    examiner = slot.examiner if slot else None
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
