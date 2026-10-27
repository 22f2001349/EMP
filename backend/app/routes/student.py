from flask import Blueprint, g, jsonify, request
from sqlalchemy import or_

from app.auth import roles_required
from app.cache import cache_get, cache_set
from app.models import Booking, ExamSlot, Examination
from app.services.booking_service import book_slot, cancel_booking
from app.services.rules import can_book, can_cancel_booking

student_bp = Blueprint("student", __name__)


@student_bp.get("/dashboard")
@roles_required("student")
def dashboard():
    exams = Examination.query.filter(Examination.status.in_(["booking_open", "slot_creation", "closed", "completed"])).all()
    available = [e.to_dict() for e in exams if e.status == "booking_open"]
    upcoming = [
        e.to_dict()
        for e in exams
        if e.status in ("booking_open", "closed")
    ]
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
            "upcoming_examinations": upcoming,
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
        return jsonify(cached)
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
    slots = ExamSlot.query.filter(
        ExamSlot.examination_id == exam.id,
        ExamSlot.status.in_(["available", "full"]),
    ).order_by(ExamSlot.slot_date, ExamSlot.start_time).all()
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
            "slots": [s.to_dict() for s in slots],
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
