from datetime import date, datetime, time

from flask import Blueprint, g, jsonify, request

from app.auth import roles_required
from app.models import Booking, ExamAssignment, ExamSlot, Examination, Evaluation, Rubric, db
from app.services.booking_service import complete_slot
from app.services.evaluation_service import submit_evaluation
from app.services.rules import can_create_slots, can_update_slots, required_fields
from app.services.slot_time import slot_end_utc
from app.models import SlotTimezone
from app.services.slot_time import IST_NAME
from app.services.slot_time import calendar_date, slot_timezone_name

examiner_bp = Blueprint("examiner", __name__)


def parse_date(value):
    if not isinstance(value, str):
        raise ValueError("Invalid date.")
    parsed = datetime.strptime(value, "%Y-%m-%d").date()
    if parsed.isoformat() != value:
        raise ValueError("Invalid date.")
    return parsed


def parse_time(value):
    if not isinstance(value, str):
        raise ValueError("Invalid time.")
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            parsed = datetime.strptime(value, fmt).time()
        except ValueError:
            continue
        if parsed.strftime(fmt) == value:
            return parsed
    raise ValueError("Invalid time.")


def validate_slot_schedule(payload, slot=None):
    try:
        day = (
            parse_date(payload["slot_date"])
            if "slot_date" in payload
            else slot.slot_date if slot is not None else None
        )
        start = (
            parse_time(payload["start_time"])
            if "start_time" in payload
            else slot.start_time if slot is not None else None
        )
        end = (
            parse_time(payload["end_time"])
            if "end_time" in payload
            else slot.end_time if slot is not None else None
        )
    except (ValueError, TypeError, AttributeError):
        return None, "Invalid slot date or time. Use YYYY-MM-DD and HH:MM."

    if day is None or start is None or end is None:
        return None, "Slot date, start time and end time are required."
    if start >= end:
        return None, "End time must be later than start time."
    time_basis = (
        IST_NAME if slot is None else slot_timezone_name(slot)
    )
    if day < calendar_date(time_basis):
        return None, "Slot date cannot be in the past."

    return (day, start, end), None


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
    exam = slot.examination
    if exam.results_published:
        return jsonify({"error": "Published examination slots cannot be modified."}), 400
    if not can_update_slots(exam):
        return jsonify({"error": "Slots cannot be changed after booking has started."}), 400
    payload = request.get_json(silent=True) or {}
    schedule, error = validate_slot_schedule(payload, slot)
    if error:
        return jsonify({"error": error}), 400

    new_cap = None
    if payload.get("max_capacity") is not None:
        try:
            new_cap = int(payload["max_capacity"])
        except (TypeError, ValueError, OverflowError):
            return jsonify({"error": "Capacity must be an integer."}), 400
        if new_cap < 1:
            return jsonify({"error": "Capacity must be at least 1."}), 400
        booked = slot.max_capacity - slot.available_seats
        if new_cap < booked:
            return jsonify({"error": "Capacity cannot be less than already booked seats."}), 400

    slot.slot_date, slot.start_time, slot.end_time = schedule
    if new_cap is not None:
        slot.max_capacity = new_cap
        slot.available_seats = new_cap - booked
        slot.status = "full" if slot.available_seats <= 0 else "available"
    if "meeting_link" in payload:
        slot.meeting_link = str(payload["meeting_link"]).strip()
    db.session.commit()
    return jsonify({"message": "Slot updated.", "slot": slot.to_dict()})


@examiner_bp.delete("/slots/<int:slot_id>")
@roles_required("examiner")
def delete_slot(slot_id):
    slot = ExamSlot.query.get_or_404(slot_id)
    if slot.examiner_id != g.current_user.id:
        return jsonify({"error": "You can remove only your own slots."}), 403
    if slot.examination.results_published:
        return jsonify({"error": "Published examination slots cannot be modified."}), 400
    if not can_update_slots(slot.examination):
        return jsonify({"error": "Slots cannot be removed after booking has started."}), 400
    if Booking.query.filter_by(slot_id=slot.id, status="booked").first():
        return jsonify({"error": "Cannot remove a slot that already has bookings."}), 400
    slot.status = "cancelled"
    db.session.commit()
    return jsonify({"message": "Slot cancelled."})


@examiner_bp.get("/slots/<int:slot_id>/bookings")
@roles_required("examiner")
def slot_bookings(slot_id):
    slot = ExamSlot.query.get_or_404(slot_id)
    if slot.examiner_id != g.current_user.id:
        return jsonify({"error": "You can view only your own slots."}), 403
    rubrics = [r.to_dict() for r in Rubric.query.filter_by(examination_id=slot.examination_id).all()]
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
