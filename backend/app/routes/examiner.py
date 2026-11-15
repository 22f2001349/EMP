from datetime import datetime

from flask import Blueprint, g, jsonify, request

from app.auth import roles_required
from app.cache import cache_get, cache_set
from app.models import Booking, ExamAssignment, ExamSlot, Examination, Evaluation, Rubric, db
from app.services.booking_service import complete_slot
from app.services.evaluation_service import submit_evaluation
from app.services.rules import can_create_slots, can_update_slots, required_fields
from app.services.slot_time import slot_end_utc
from app.models import SlotTimezone
from app.services.slot_time import IST_NAME
from app.services.slot_management import cancel_slot, edit_slot, validate_slot_schedule

examiner_bp = Blueprint("examiner", __name__)


def assigned_exam_ids(examiner_id):
    rows = ExamAssignment.query.filter_by(examiner_id=examiner_id).all()
    return [row.examination_id for row in rows]


@examiner_bp.get("/dashboard")
@roles_required("examiner")
def dashboard():
    exam_ids = assigned_exam_ids(g.current_user.id)
    exams = Examination.query.filter(Examination.id.in_(exam_ids)).all() if exam_ids else []
    slots = ExamSlot.query.filter_by(examiner_id=g.current_user.id).all()
    booked_count = (
        Booking.query.join(ExamSlot)
        .filter(ExamSlot.examiner_id == g.current_user.id, Booking.status.in_(["booked", "completed"]))
        .count()
    )
    pending = (
        Booking.query.join(ExamSlot)
        .outerjoin(Evaluation, Evaluation.booking_id == Booking.id)
        .filter(
            ExamSlot.examiner_id == g.current_user.id,
            Booking.status.in_(["booked", "completed"]),
            Evaluation.id.is_(None),
        )
        .count()
    )
    return jsonify(
        {
            "assigned_examinations": [e.to_dict() for e in exams],
            "created_slots": [s.to_dict() for s in slots],
            "booked_students": booked_count,
            "pending_evaluations": pending,
        }
    )


@examiner_bp.get("/examinations")
@roles_required("examiner")
def list_exams():
    exam_ids = assigned_exam_ids(g.current_user.id)
    exams = Examination.query.filter(Examination.id.in_(exam_ids)).all() if exam_ids else []
    data = []
    for exam in exams:
        item = exam.to_dict()
        item["rubrics"] = [r.to_dict() for r in exam.rubrics]
        item["can_create_slots"] = can_create_slots(exam)
        item["can_update_slots"] = can_update_slots(exam)
        data.append(item)
    return jsonify({"examinations": data})


@examiner_bp.get("/slots")
@roles_required("examiner")
def list_slots():
    from app.services.slot_time import slot_start_utc
    slots = sorted(
        ExamSlot.query.filter_by(
            examiner_id=g.current_user.id
        ).all(),
        key=lambda slot: (slot_start_utc(slot), slot.id),
    )
    return jsonify({"slots": [s.to_dict() for s in slots]})


@examiner_bp.post("/slots")
@roles_required("examiner")
def create_slot():
    payload = request.get_json(silent=True) or {}
    missing = required_fields(payload, ["examination_id", "slot_date", "start_time", "end_time", "max_capacity"])
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400
    exam = Examination.query.get(int(payload["examination_id"]))
    if not exam:
        return jsonify({"error": "Examination not found."}), 404
    assigned = ExamAssignment.query.filter_by(
        examination_id=exam.id, examiner_id=g.current_user.id
    ).first()
    if not assigned:
        return jsonify({"error": "You are not assigned to this examination."}), 403
    if exam.results_published:
        return jsonify({"error": "Published examination slots cannot be modified."}), 400
    if not can_create_slots(exam):
        return jsonify({"error": "Slot creation is not open for this examination."}), 400
    schedule, error = validate_slot_schedule(payload)
    if error:
        return jsonify({"error": error}), 400
    try:
        capacity = int(payload["max_capacity"])
    except (TypeError, ValueError, OverflowError):
        return jsonify({"error": "Capacity must be an integer."}), 400
    if capacity < 1:
        return jsonify({"error": "Capacity must be at least 1."}), 400
    slot = ExamSlot(
        examination_id=exam.id,
        examiner_id=g.current_user.id,
        slot_date=schedule[0],
        start_time=schedule[1],
        end_time=schedule[2],
        max_capacity=capacity,
        available_seats=capacity,
        status="available",
        meeting_link=str(payload.get("meeting_link") or "").strip(),
    )
    # New examiner slots use IST; legacy slots remain UTC.
    slot.timezone_metadata = SlotTimezone(
        timezone_name=IST_NAME
    )
    db.session.add(slot)
    db.session.commit()
    return jsonify({"message": "Slot created.", "slot": slot.to_dict()}), 201


@examiner_bp.put("/slots/<int:slot_id>")
@roles_required("examiner")
def update_slot(slot_id):
    slot = ExamSlot.query.get_or_404(slot_id)
    if slot.examiner_id != g.current_user.id:
        return jsonify({"error": "You can edit only your own slots."}), 403
    error = edit_slot(slot, request.get_json(silent=True) or {})
    if error:
        return jsonify({"error": error}), 400
    return jsonify({"message": "Slot updated.", "slot": slot.to_dict()})


@examiner_bp.delete("/slots/<int:slot_id>")
@roles_required("examiner")
def delete_slot(slot_id):
    slot = ExamSlot.query.get_or_404(slot_id)
    if slot.examiner_id != g.current_user.id:
        return jsonify({"error": "You can remove only your own slots."}), 403
    error = cancel_slot(slot)
    if error:
        return jsonify({"error": error}), 400
    return jsonify({"message": "Slot cancelled."})


@examiner_bp.get("/slots/<int:slot_id>/bookings")
@roles_required("examiner")
def slot_bookings(slot_id):
    slot = ExamSlot.query.get_or_404(slot_id)
    if slot.examiner_id != g.current_user.id:
        return jsonify({"error": "You can view only your own slots."}), 403
    key = f"emp:examiner:rubrics:{slot.examination_id}"
    rubrics = cache_get(key)
    if rubrics is None:
        rubrics = [r.to_dict() for r in Rubric.query.filter_by(examination_id=slot.examination_id).all()]
        cache_set(key, rubrics)
    bookings = Booking.query.filter(
        Booking.slot_id == slot.id, Booking.status != "cancelled"
    ).all()
    return jsonify(
        {
            "slot": slot.to_dict(),
            "rubrics": rubrics,
            "bookings": [b.to_dict(include_evaluation=True, results_visible=True) for b in bookings],
        }
    )


@examiner_bp.post("/bookings/<int:booking_id>/evaluate")
@roles_required("examiner")
def evaluate(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    payload = request.get_json(silent=True) or {}
    evaluation, error = submit_evaluation(booking, g.current_user, payload)
    if error:
        return jsonify({"error": error}), 400
    return jsonify({"message": "Evaluation submitted.", "evaluation": evaluation.to_dict(include_items=True)})


@examiner_bp.post("/slots/<int:slot_id>/complete")
@roles_required("examiner")
def mark_complete(slot_id):
    slot = ExamSlot.query.get_or_404(slot_id)
    if slot.examiner_id != g.current_user.id:
        return jsonify({"error": "You can complete only your own slots."}), 403
    if slot.examination.results_published:
        return jsonify({
            "error": "Published examination slots cannot be completed."
        }), 400
    scheduled_end = slot_end_utc(slot)
    if datetime.utcnow() < scheduled_end:
        return jsonify({
            "error": "A slot cannot be completed before its scheduled end time."
        }), 400
    completed, error = complete_slot(slot)
    if error:
        return jsonify({"error": error}), 400
    return jsonify({"message": "Slot marked as completed.", "slot": completed.to_dict()})
