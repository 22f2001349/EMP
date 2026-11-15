from types import SimpleNamespace

from flask import Blueprint, g, jsonify, request, send_file
from sqlalchemy import or_
from sqlalchemy.orm import selectinload

from app.auth import roles_required
from app.cache import cache_get, cache_set
from app.models import Booking, ExamSlot, Examination, ExportJob, db
from app.services.booking_service import book_slot, cancel_booking
from app.services.export_service import (
    STUDENT_EXPORT_TYPE,
    create_student_export_job,
    resolve_export_path,
)
from app.services.rules import can_book, can_cancel_booking, now, parse_datetime
from app.services.slot_time import IST, UTC, slot_start_utc

student_bp = Blueprint("student", __name__)


def _refresh_cached_booking_flags(payload):
    """Refresh time-sensitive flags on a cached examination listing."""
    for item in payload.get("examinations", []):
        snapshot = SimpleNamespace(
            status=item.get("status"),
            booking_start=parse_datetime(item.get("booking_start")),
            booking_end=parse_datetime(item.get("booking_end")),
        )
        item["booking_open"] = can_book(snapshot)
    return payload


@student_bp.get("/dashboard")
@roles_required("student")
def dashboard():
    exams = Examination.query.options(selectinload(Examination.slots)).filter(
        Examination.status.in_(("booking_open", "slot_creation", "closed", "completed"))
    ).all()
    current = now()
    available = [exam.to_dict() for exam in exams if can_book(exam, current)]
    upcoming = []
    for exam in exams:
        if exam.status == "completed" or exam.results_published:
            continue
        future_slots = [
            slot for slot in exam.slots
            if slot.status in ("available", "full") and slot_start_utc(slot) > current
        ]
        if future_slots:
            next_slot = min(future_slots, key=slot_start_utc)
            start = slot_start_utc(next_slot)
            display = start.replace(tzinfo=UTC).astimezone(IST)
            upcoming.append((start, exam.id, {
                **exam.to_dict(),
                "next_slot": {
                    "id": next_slot.id,
                    "display_date": display.date().isoformat(),
                    "display_start_time": display.strftime("%H:%M"),
                },
            }))
    upcoming.sort(key=lambda item: item[:2])
    bookings = (
        Booking.query.filter_by(student_id=g.current_user.id)
        .order_by(Booking.booked_at.desc())
        .all()
    )
    results = []
    for booking in bookings:
        exam = booking.slot.examination if booking.slot else None
        if exam and exam.results_published and booking.evaluation:
            item = booking.to_dict(include_evaluation=True, results_visible=True)
            results.append(item)
    return jsonify(
        {
            "available_examinations": available,
            "upcoming_examinations": [item for _, _, item in upcoming],
            "bookings": [b.to_dict() for b in bookings if b.status != "cancelled"],
            "published_results": results,
        }
    )


@student_bp.get("/examinations")
@roles_required("student")
def list_exams():
    query = (request.args.get("q") or "").strip()
    exam_type = (request.args.get("exam_type") or "").strip()
    cache_key = f"emp:student:examinations:{query.lower()}:{exam_type.lower()}"
    cached = cache_get(cache_key)
    if cached is not None:
        return jsonify(_refresh_cached_booking_flags(cached))
    exams = Examination.query.filter(Examination.status != "draft")
    if query:
        like = f"%{query}%"
        exams = exams.filter(or_(Examination.name.ilike(like), Examination.exam_type.ilike(like)))
    if exam_type:
        exams = exams.filter_by(exam_type=exam_type)
    data = []
    for exam in exams.order_by(Examination.id.desc()).all():
        item = exam.to_dict()
        item["booking_open"] = can_book(exam)
        data.append(item)
    payload = {"examinations": data}
    cache_set(cache_key, payload)
    return jsonify(payload)


@student_bp.get("/examinations/<int:exam_id>")
@roles_required("student")
def exam_detail(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    if exam.status == "draft":
        return jsonify({"error": "Examination is not available."}), 404
    key = f"emp:student:schedule:{exam.id}"
    slots = cache_get(key)
    if slots is None:
        records = ExamSlot.query.filter(
            ExamSlot.examination_id == exam.id,
            ExamSlot.status.in_(("available", "full")),
        ).all()
        records.sort(key=lambda slot: (slot_start_utc(slot), slot.id))
        slots = [slot.to_dict() for slot in records]
        cache_set(key, slots)
    own = (
        Booking.query.join(ExamSlot)
        .filter(
            Booking.student_id == g.current_user.id,
            ExamSlot.examination_id == exam.id,
            Booking.status == "booked",
        )
        .first()
    )
    return jsonify(
        {
            "examination": exam.to_dict(),
            "booking_open": can_book(exam),
            "can_cancel": can_cancel_booking(exam),
            "my_booking": own.to_dict() if own else None,
            "slots": slots,
        }
    )


@student_bp.post("/bookings")
@roles_required("student")
def create_booking():
    payload = request.get_json(silent=True) or {}
    slot = ExamSlot.query.get(payload.get("slot_id"))
    if not slot:
        return jsonify({"error": "Slot not found."}), 404
    booking, error = book_slot(g.current_user, slot)
    if error:
        return jsonify({"error": error}), 400
    return jsonify({"message": "Slot booked successfully.", "booking": booking.to_dict()}), 201


@student_bp.post("/bookings/<int:booking_id>/cancel")
@roles_required("student")
def cancel(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    updated, error = cancel_booking(g.current_user, booking)
    if error:
        return jsonify({"error": error}), 400
    return jsonify({"message": "Booking cancelled.", "booking": updated.to_dict()})


@student_bp.get("/bookings")
@roles_required("student")
def history():
    bookings = (
        Booking.query.filter_by(student_id=g.current_user.id)
        .order_by(Booking.booked_at.desc())
        .all()
    )
    data = []
    for booking in bookings:
        exam = booking.slot.examination if booking.slot else None
        visible = bool(exam and exam.results_published)
        item = booking.to_dict(include_evaluation=True, results_visible=visible)
        data.append(item)
    return jsonify({"bookings": data})


@student_bp.get("/results")
@roles_required("student")
def results():
    bookings = Booking.query.filter_by(student_id=g.current_user.id).all()
    data = []
    for booking in bookings:
        exam = booking.slot.examination if booking.slot else None
        if exam and exam.results_published and booking.evaluation:
            data.append(booking.to_dict(include_evaluation=True, results_visible=True))
    return jsonify({"results": data})


@student_bp.get("/search")
@roles_required("student")
def search():
    query = (request.args.get("q") or "").strip()
    if not query:
        return jsonify({"error": "Search query q is required."}), 400
    like = f"%{query}%"
    exams = Examination.query.filter(
        Examination.status != "draft",
        or_(Examination.name.ilike(like), Examination.exam_type.ilike(like), Examination.instructions.ilike(like)),
    ).all()
    return jsonify({"examinations": [e.to_dict() for e in exams]})



@student_bp.post("/exports")
@roles_required("student")
def request_student_export():
    job, error = create_student_export_job(g.current_user)
    if error:
        return jsonify({"error": error}), 400

    from app.tasks.jobs import run_csv_export

    try:
        task = run_csv_export.delay(job.id)
    except Exception:
        job.status = "failed"
        job.error_message = "Could not queue export job."
        db.session.commit()
        return jsonify({"error": "Could not queue CSV export. Is Redis running?"}), 503

    return jsonify({
        "message": "Student history export queued.",
        "job": job.to_dict(),
        "task_id": task.id,
    }), 202


@student_bp.get("/exports/<int:job_id>")
@roles_required("student")
def student_export_status(job_id):
    job = db.session.get(ExportJob, job_id)

    if (
        job is None
        or job.requested_by != g.current_user.id
        or job.export_type != STUDENT_EXPORT_TYPE
    ):
        return jsonify({"error": "Export job not found."}), 404

    return jsonify({"job": job.to_dict()})


@student_bp.get("/exports/<int:job_id>/download")
@roles_required("student")
def download_student_export(job_id):
    job = db.session.get(ExportJob, job_id)

    if (
        job is None
        or job.requested_by != g.current_user.id
        or job.export_type != STUDENT_EXPORT_TYPE
    ):
        return jsonify({"error": "Export job not found."}), 404

    if job.status != "completed":
        return jsonify({"error": "Export is not ready."}), 400

    path = resolve_export_path(job)
    if path is None:
        return jsonify({"error": "Export file is not available."}), 404

    return send_file(
        path,
        as_attachment=True,
        download_name=f"student-history-{job.id}.csv",
        mimetype="text/csv",
    )
