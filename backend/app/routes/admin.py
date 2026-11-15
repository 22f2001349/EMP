from datetime import datetime, time

from pathlib import Path

from flask import Blueprint, g, jsonify, request, send_file
from sqlalchemy import or_

from app.auth import roles_required
from app.cache import cache_get, cache_set
from app.models import (
    Booking,
    Course,
    ExamAssignment,
    ExamSlot,
    Examination,
    Evaluation,
    EvaluationItem,
    ExportJob,
    Rubric,
    User,
    db,
)
from app.services.booking_service import move_booking_to_slot
from app.services.examiner_invitation import create_invited_examiner
from app.services.export_service import ALLOWED_EXPORT_TYPES, create_export_job, resolve_export_path
from app.services.rules import EXAM_STATUSES, EXAM_TYPES, parse_datetime, required_fields
from config import Config
from app.services.slot_time import slot_end_utc
from app.services.slot_management import cancel_slot, edit_slot, slot_management_error

admin_bp = Blueprint("admin", __name__)


def parse_date(value):
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%d").date()


def parse_time(value):
    if not value:
        return None
    parts = value.split(":")
    return time(int(parts[0]), int(parts[1]))


@admin_bp.get("/dashboard")
@roles_required("admin")
def dashboard():
    cached = cache_get("emp:admin:dashboard:v2")
    if cached is not None:
        cached["from_cache"] = True
        return jsonify(cached)
    exam_type_counts = {}
    for exam in Examination.query.all():
        exam_type_counts[exam.exam_type] = exam_type_counts.get(exam.exam_type, 0) + 1
    status_counts = {}
    for exam in Examination.query.all():
        status_counts[exam.status] = status_counts.get(exam.status, 0) + 1
    payload = {
        "totals": {
            "courses": Course.query.count(),
            "examinations": Examination.query.count(),
            "students": User.query.filter_by(role="student").count(),
            "examiners": User.query.filter_by(role="examiner").count(),
            "slots": ExamSlot.query.count(),
            "bookings": Booking.query.count(),
        },
        "exam_type_counts": exam_type_counts,
        "exam_status_counts": status_counts,
        "from_cache": False,
    }
    cache_set("emp:admin:dashboard:v2", payload)
    return jsonify(payload)


@admin_bp.get("/courses")
@roles_required("admin")
def list_courses():
    courses = Course.query.order_by(Course.code).all()
    return jsonify({"courses": [c.to_dict() for c in courses]})


@admin_bp.post("/courses")
@roles_required("admin")
def create_course():
    payload = request.get_json(silent=True) or {}
    missing = required_fields(payload, ["code", "name"])
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400
    code = payload["code"].strip().upper()
    if Course.query.filter_by(code=code).first():
        return jsonify({"error": "Course code already exists."}), 400
    course = Course(
        code=code,
        name=payload["name"].strip(),
        description=str(payload.get("description") or "").strip(),
        status=payload.get("status") or "active",
    )
    db.session.add(course)
    db.session.commit()
    return jsonify({"message": "Course created.", "course": course.to_dict()}), 201


@admin_bp.put("/courses/<int:course_id>")
@roles_required("admin")
def update_course(course_id):
    course = Course.query.get_or_404(course_id)
    payload = request.get_json(silent=True) or {}
    if payload.get("code"):
        code = payload["code"].strip().upper()
        existing = Course.query.filter(Course.code == code, Course.id != course.id).first()
        if existing:
            return jsonify({"error": "Course code already exists."}), 400
        course.code = code
    if payload.get("name"):
        course.name = payload["name"].strip()
    if "description" in payload:
        course.description = str(payload["description"]).strip()
    if payload.get("status"):
        course.status = payload["status"]
    db.session.commit()
    return jsonify({"message": "Course updated.", "course": course.to_dict()})


@admin_bp.delete("/courses/<int:course_id>")
@roles_required("admin")
def delete_course(course_id):
    course = Course.query.get_or_404(course_id)
    if course.examinations:
        return jsonify({"error": "Cannot delete a course that still has examinations."}), 400
    db.session.delete(course)
    db.session.commit()
    return jsonify({"message": "Course deleted."})


@admin_bp.get("/examinations")
@roles_required("admin")
def list_exams():
    exams = Examination.query.order_by(Examination.id.desc()).all()
    return jsonify({"examinations": [e.to_dict() for e in exams]})


EXAMINATION_NUMBER_FIELDS = ("duration_minutes", "max_marks")
EXAMINATION_WINDOWS = (
    ("slot_creation_start", "slot_creation_end", "Slot creation"),
    ("booking_start", "booking_end", "Booking"),
)


def validate_exam_fields(payload, exam=None):
    fields = {}
    if "name" in payload:
        name = payload["name"]
        if not isinstance(name, str) or not name.strip():
            return None, "Examination name must be a non-blank string."
        fields["name"] = name.strip()
    if "exam_type" in payload:
        if payload["exam_type"] not in EXAM_TYPES:
            return None, f"exam_type must be one of: {', '.join(EXAM_TYPES)}."
        fields["exam_type"] = payload["exam_type"]
    if "status" in payload:
        status = payload["status"]
        if status not in EXAM_STATUSES:
            return None, "Invalid examination status."
        fields["status"] = status
    if "instructions" in payload:
        fields["instructions"] = str(payload["instructions"] or "").strip()

    for key in EXAMINATION_NUMBER_FIELDS:
        if key not in payload:
            continue
        value = payload[key]
        if isinstance(value, str):
            digits = value.strip()
            try:
                value = int(digits) if digits.isascii() and digits.isdecimal() else None
            except ValueError:
                value = None
        if type(value) is not int or not 1 <= value <= 2**63 - 1:
            return None, f"{key} must be a positive integer in the supported range."
        fields[key] = value

    for start, end, label in EXAMINATION_WINDOWS:
        if start not in payload and end not in payload:
            continue
        for key in (start, end):
            if key not in payload:
                continue
            value = payload[key]
            if value is None or (isinstance(value, str) and not value.strip()):
                fields[key] = None
                continue
            try:
                parsed = parse_datetime(value) if isinstance(value, str) else None
            except OverflowError:
                parsed = None
            if parsed is None:
                return None, f"{key} must be a valid ISO date or date-time."
            fields[key] = parsed
        window_start = fields.get(start, getattr(exam, start, None))
        window_end = fields.get(end, getattr(exam, end, None))
        if window_start is not None and window_end is not None and window_end < window_start:
            return None, f"{label} window must end at or after its start."

    return fields, None


@admin_bp.post("/examinations")
@roles_required("admin")
def create_exam():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON object."}), 400
    missing = required_fields(payload, ["course_id", "name", "exam_type", "duration_minutes", "max_marks"])
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400
    fields, error = validate_exam_fields(payload)
    if error:
        return jsonify({"error": error}), 400
    course_id = payload["course_id"]
    if type(course_id) is not int and not isinstance(course_id, str):
        return jsonify({"error": "course_id must identify a course."}), 400
    course = db.session.get(Course, course_id)
    if not course:
        return jsonify({"error": "Course not found."}), 404
    exam = Examination(course_id=course.id, **fields)
    db.session.add(exam)
    db.session.commit()
    return jsonify({"message": "Examination created.", "examination": exam.to_dict()}), 201


@admin_bp.put("/examinations/<int:exam_id>")
@roles_required("admin")
def update_exam(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    if exam.results_published:
        return jsonify({
            "error": "Published examination details cannot be modified."
        }), 400
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON object."}), 400
    fields, error = validate_exam_fields(payload, exam)
    if error:
        return jsonify({"error": error}), 400
    for key, value in fields.items():
        setattr(exam, key, value)
    db.session.commit()
    return jsonify({"message": "Examination updated.", "examination": exam.to_dict()})


@admin_bp.delete("/examinations/<int:exam_id>")
@roles_required("admin")
def delete_exam(exam_id):
    exam = Examination.query.get_or_404(exam_id)

    booking_count = (
        Booking.query
        .join(ExamSlot, Booking.slot_id == ExamSlot.id)
        .filter(ExamSlot.examination_id == exam_id)
        .count()
    )

    if booking_count:
        return jsonify({
            "error": (
                "Cannot delete an examination that has booking history. "
                "Historical bookings and evaluations must be preserved."
            )
        }), 400

    db.session.delete(exam)
    db.session.commit()
    return jsonify({"message": "Examination deleted."})


@admin_bp.post("/examinations/<int:exam_id>/status")
@roles_required("admin")
def set_exam_status(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    if exam.results_published:
        return jsonify({
            "error": "Published examination status cannot be modified."
        }), 400
    payload = request.get_json(silent=True) or {}
    status = payload.get("status")
    if status not in EXAM_STATUSES:
        return jsonify({"error": f"status must be one of: {', '.join(EXAM_STATUSES)}"}), 400
    exam.status = status
    db.session.commit()
    return jsonify({"message": f"Examination status set to {status}.", "examination": exam.to_dict()})


@admin_bp.post("/examinations/<int:exam_id>/publish")
@roles_required("admin")
def publish_results(exam_id):
    exam = Examination.query.get_or_404(exam_id)

    if exam.results_published:
        return jsonify({
            "message": "Results already published.",
            "examination": exam.to_dict()
        })

    active_slots = [
        slot for slot in exam.slots
        if slot.status != "cancelled"
    ]
    if not active_slots:
        return jsonify({
            "error": "Cannot publish results without active examination slots."
        }), 400

    now = datetime.utcnow()
    if any(
        slot_end_utc(slot) > now
        for slot in active_slots
    ):
        return jsonify({
            "error": (
                "Results cannot be published before all scheduled "
                "examination slots have ended."
            )
        }), 400

    existing_evaluation = (
        db.session.query(Evaluation.id)
        .join(Booking, Booking.id == Evaluation.booking_id)
        .join(ExamSlot, ExamSlot.id == Booking.slot_id)
        .filter(
            ExamSlot.examination_id == exam_id,
            ExamSlot.status != "cancelled",
            Booking.status != "cancelled",
            Evaluation.status == "submitted",
        )
        .first()
    )

    if existing_evaluation is None:
        return jsonify({
            "error": "Results cannot be published without submitted evaluations."
        }), 400

    incomplete_booking = (
        db.session.query(Booking.id)
        .join(ExamSlot, ExamSlot.id == Booking.slot_id)
        .filter(
            ExamSlot.examination_id == exam_id,
            ExamSlot.status != "cancelled",
            Booking.status != "cancelled",
            ~Booking.evaluation.has(
                Evaluation.status == "submitted"
            ),
        )
        .first()
    )

    if incomplete_booking is not None:
        return jsonify({
            "error": (
                "Results cannot be published until all active bookings "
                "have submitted evaluations."
            )
        }), 400

    exam.results_published = True
    db.session.commit()
    return jsonify({"message": "Results published.", "examination": exam.to_dict()})


@admin_bp.get("/examinations/<int:exam_id>/rubrics")
@roles_required("admin")
def list_rubrics(exam_id):
    Examination.query.get_or_404(exam_id)
    rubrics = Rubric.query.filter_by(examination_id=exam_id).all()
    return jsonify({"rubrics": [r.to_dict() for r in rubrics]})


@admin_bp.post("/examinations/<int:exam_id>/rubrics")
@roles_required("admin")
def create_rubric(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    if exam.results_published:
        return jsonify({
            "error": "Published examination rubrics cannot be modified."
        }), 400

    payload = request.get_json(silent=True) or {}
    missing = required_fields(payload, ["criterion_name", "max_marks"])
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400
    max_marks = int(payload["max_marks"])
    if max_marks < 1:
        return jsonify({"error": "max_marks must be at least 1."}), 400
    rubric = Rubric(
        examination_id=exam_id,
        criterion_name=payload["criterion_name"].strip(),
        max_marks=max_marks,
        weightage=float(payload.get("weightage") or 1),
        description=str(payload.get("description") or "").strip(),
    )
    db.session.add(rubric)
    db.session.commit()
    return jsonify({"message": "Rubric added.", "rubric": rubric.to_dict()}), 201


@admin_bp.put("/rubrics/<int:rubric_id>")
@roles_required("admin")
def update_rubric(rubric_id):
    rubric = Rubric.query.get_or_404(rubric_id)
    if rubric.examination.results_published:
        return jsonify({
            "error": "Published examination rubrics cannot be modified."
        }), 400

    # Preserve the criteria used by historical evaluations.
    if EvaluationItem.query.filter_by(rubric_id=rubric_id).first() is not None:
        return jsonify({
            "error": "Rubric is referenced by evaluation records and cannot be modified."
        }), 400

    payload = request.get_json(silent=True) or {}
    if payload.get("criterion_name"):
        rubric.criterion_name = payload["criterion_name"].strip()
    if payload.get("max_marks") is not None:
        rubric.max_marks = int(payload["max_marks"])
    if payload.get("weightage") is not None:
        rubric.weightage = float(payload["weightage"])
    if "description" in payload:
        rubric.description = str(payload["description"]).strip()
    db.session.commit()
    return jsonify({"message": "Rubric updated.", "rubric": rubric.to_dict()})


@admin_bp.delete("/rubrics/<int:rubric_id>")
@roles_required("admin")
def delete_rubric(rubric_id):
    rubric = Rubric.query.get_or_404(rubric_id)
    if rubric.examination.results_published:
        return jsonify({
            "error": "Published examination rubrics cannot be modified."
        }), 400

    # Avoid deleting rubrics referenced by evaluation items.
    # Return HTTP 400 before reaching the database foreign key.
    if EvaluationItem.query.filter_by(rubric_id=rubric_id).first() is not None:
        return jsonify({
            "error": "Rubric is referenced by evaluation records and cannot be deleted."
        }), 400

    db.session.delete(rubric)
    db.session.commit()
    return jsonify({"message": "Rubric deleted."})


@admin_bp.get("/examiners")
@roles_required("admin")
def list_examiners():
    examiners = User.query.filter_by(role="examiner").order_by(User.full_name).all()
    return jsonify({"examiners": [u.to_dict() for u in examiners]})


@admin_bp.post("/examiners")
@roles_required("admin")
def create_examiner():
    payload = request.get_json(silent=True) or {}
    if payload.get('invite_by_email') is True:
        examiner, error, status = create_invited_examiner(payload)
        if error:
            return jsonify({'error': error}), status
        return jsonify({
            'message': 'Examiner invitation sent.',
            'examiner': examiner.to_dict(),
        }), 201

    if not Config.ALLOW_MANUAL_EXAMINERS:
        return jsonify({"error": "Create examiner accounts through an email invitation."}), 400

    missing = required_fields(payload, ["email", "password", "full_name"])
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400
    if not isinstance(payload["email"], str) or not isinstance(payload["full_name"], str):
        return jsonify({"error": "Email and full_name must be strings."}), 400

    email = payload["email"].strip().lower()
    full_name = payload["full_name"].strip()
    password = payload["password"]

    if not email or not full_name:
        return jsonify({"error": "Email and full_name cannot be blank."}), 400
    if not isinstance(password, str) or len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters long."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already exists."}), 400

    phone = payload.get("phone", "")
    department = payload.get("department", "")
    if not isinstance(phone, str) or not isinstance(department, str):
        return jsonify({"error": "Phone and department must be strings."}), 400

    user = User(
        email=email,
        full_name=full_name,
        role="examiner",
        phone=phone.strip(),
        department=department.strip(),
        status="active",
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return jsonify({"message": "Examiner created.", "examiner": user.to_dict()}), 201


@admin_bp.put("/examiners/<int:user_id>")
@roles_required("admin")
def update_examiner(user_id):
    user = User.query.get_or_404(user_id)
    if user.role != "examiner":
        return jsonify({"error": "User is not an examiner."}), 400
    payload = request.get_json(silent=True) or {}

    # Validate every supplied field before changing the database object.
    full_name = payload.get("full_name")
    phone = payload.get("phone")
    department = payload.get("department")
    status = payload.get("status")
    password = payload.get("password")

    if "full_name" in payload:
        if not isinstance(full_name, str) or not full_name.strip():
            return jsonify({"error": "full_name must be a non-blank string."}), 400
    if "phone" in payload and not isinstance(phone, str):
        return jsonify({"error": "Phone must be a string."}), 400
    if "department" in payload and not isinstance(department, str):
        return jsonify({"error": "Department must be a string."}), 400
    if "status" in payload and status not in ("active", "inactive"):
        return jsonify({"error": "Status must be active or inactive."}), 400
    if user.status == "invited" and ("status" in payload or "password" in payload):
        return jsonify({"error": "The examiner must complete the emailed password setup first."}), 400
    if user.status == "pending_approval" and "status" in payload and status != "active":
        return jsonify({"error": "Approve this examiner before changing their account status."}), 400
    if "password" in payload and (
        not isinstance(password, str) or len(password) < 6
    ):
        return jsonify({"error": "Password must be at least 6 characters long."}), 400

    # Apply changes only after all supplied fields are valid.
    if "full_name" in payload:
        user.full_name = full_name.strip()
    if "phone" in payload:
        user.phone = phone.strip()
    if "department" in payload:
        user.department = department.strip()
    approved = user.status == "pending_approval" and status == "active"
    if "status" in payload:
        user.status = status
    if approved:
        user.examiner_profile.approved_at = datetime.utcnow()
    if "password" in payload:
        user.set_password(password)
    db.session.commit()
    message = "Examiner approved." if approved else "Examiner updated."
    return jsonify({"message": message, "examiner": user.to_dict()})


@admin_bp.get("/students")
@roles_required("admin")
def list_students():
    students = User.query.filter_by(role="student").order_by(User.full_name).all()
    return jsonify({"students": [u.to_dict() for u in students]})


@admin_bp.put("/students/<int:user_id>")
@roles_required("admin")
def update_student(user_id):
    user = User.query.get_or_404(user_id)
    if user.role != "student":
        return jsonify({"error": "User is not a student."}), 400
    payload = request.get_json(silent=True) or {}
    # Validate every supplied field before changing the database object.
    status = payload.get("status")
    full_name = payload.get("full_name")

    if "status" in payload and status not in ("active", "inactive"):
        return jsonify({"error": "Status must be active or inactive."}), 400
    if "full_name" in payload:
        if not isinstance(full_name, str) or not full_name.strip():
            return jsonify({"error": "full_name must be a non-blank string."}), 400

    # Apply changes only after all supplied fields are valid.
    if "status" in payload:
        user.status = status
    if "full_name" in payload:
        user.full_name = full_name.strip()
    db.session.commit()
    return jsonify({"message": "Student updated.", "student": user.to_dict()})


@admin_bp.post("/examinations/<int:exam_id>/assignments")
@roles_required("admin")
def assign_examiner(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    if exam.results_published:
        return jsonify({"error": "Published examination assignments cannot be modified."}), 400
    payload = request.get_json(silent=True) or {}
    examiner_id = payload.get("examiner_id")
    examiner = User.query.get(examiner_id)
    if not examiner or examiner.role != "examiner":
        return jsonify({"error": "Valid examiner_id is required."}), 400
    existing = ExamAssignment.query.filter_by(examination_id=exam.id, examiner_id=examiner.id).first()
    if existing:
        return jsonify({"error": "Examiner is already assigned."}), 400
    assignment = ExamAssignment(examination_id=exam.id, examiner_id=examiner.id)
    db.session.add(assignment)
    db.session.commit()
    return jsonify({"message": "Examiner assigned.", "assignment": assignment.to_dict()}), 201


@admin_bp.get("/examinations/<int:exam_id>/assignments")
@roles_required("admin")
def list_assignments(exam_id):
    Examination.query.get_or_404(exam_id)
    assignments = ExamAssignment.query.filter_by(examination_id=exam_id).all()
    return jsonify({"assignments": [a.to_dict() for a in assignments]})


@admin_bp.delete("/assignments/<int:assignment_id>")
@roles_required("admin")
def delete_assignment(assignment_id):
    assignment = ExamAssignment.query.get_or_404(assignment_id)
    exam = Examination.query.get_or_404(assignment.examination_id)
    if exam.results_published:
        return jsonify({"error": "Published examination assignments cannot be modified."}), 400
    db.session.delete(assignment)
    db.session.commit()
    return jsonify({"message": "Assignment removed."})


@admin_bp.get("/slots")
@roles_required("admin")
def list_slots():
    from app.services.slot_time import slot_start_utc
    slots = sorted(
        ExamSlot.query.all(),
        key=lambda slot: (slot_start_utc(slot), slot.id),
    )
    return jsonify({"slots": [
        {**slot.to_dict(), "can_manage": slot_management_error(slot, "changed") is None}
        for slot in slots
    ]})


@admin_bp.put("/slots/<int:slot_id>")
@roles_required("admin")
def update_slot(slot_id):
    slot = ExamSlot.query.get_or_404(slot_id)
    error = edit_slot(slot, request.get_json(silent=True) or {})
    if error:
        return jsonify({"error": error}), 400
    return jsonify({"message": "Slot updated.", "slot": slot.to_dict()})


@admin_bp.delete("/slots/<int:slot_id>")
@roles_required("admin")
def remove_slot(slot_id):
    slot = ExamSlot.query.get_or_404(slot_id)
    error = cancel_slot(slot)
    if error:
        return jsonify({"error": error}), 400
    return jsonify({"message": "Slot cancelled."})


@admin_bp.get("/bookings")
@roles_required("admin")
def list_bookings():
    bookings = Booking.query.order_by(Booking.booked_at.desc()).all()
    return jsonify({"bookings": [b.to_dict(include_evaluation=True, results_visible=True) for b in bookings]})


def move_booking(booking_id, *, require_different_examiner=False):
    booking = Booking.query.get_or_404(booking_id)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON object."}), 400
    slot_id = payload.get("slot_id")
    slot = db.session.get(ExamSlot, slot_id) if type(slot_id) is int or isinstance(slot_id, str) else None
    if not slot:
        return jsonify({"error": "Target slot not found."}), 404
    updated, error = move_booking_to_slot(
        booking, slot, require_different_examiner=require_different_examiner
    )
    if error:
        return jsonify({"error": error}), 400
    message = "Examiner reassigned." if require_different_examiner else "Booking rescheduled."
    return jsonify({"message": message, "booking": updated.to_dict()})


@admin_bp.post("/bookings/<int:booking_id>/reschedule")
@roles_required("admin")
def reschedule(booking_id):
    return move_booking(booking_id)


@admin_bp.post("/bookings/<int:booking_id>/reassign")
@roles_required("admin")
def reassign(booking_id):
    return move_booking(booking_id, require_different_examiner=True)


@admin_bp.get("/search")
@roles_required("admin")
def search():
    query = (request.args.get("q") or "").strip()
    kind = (request.args.get("type") or "all").strip()

    if not query:
        return jsonify({"error": "Search query q is required."}), 400

    like = f"%{query}%"

    # Numeric queries also match exact database record IDs.
    # Remove leading zeros before conversion, and avoid integer
    # overflow for values outside SQLite's signed 64-bit range.
    exact_id = None
    if query.isascii() and query.isdecimal():
        digits = query.lstrip("0") or "0"
        if len(digits) <= 19:
            candidate = int(digits)
            if 0 < candidate <= 9223372036854775807:
                exact_id = candidate

    def matches(id_column, *text_conditions):
        conditions = list(text_conditions)
        if exact_id is not None:
            conditions.append(id_column == exact_id)
        return or_(*conditions)

    result = {}

    if kind in ("all", "students"):
        students = User.query.filter(
            User.role == "student",
            matches(
                User.id,
                User.full_name.ilike(like),
                User.email.ilike(like),
            ),
        ).all()
        result["students"] = [u.to_dict() for u in students]

    if kind in ("all", "examiners"):
        examiners = User.query.filter(
            User.role == "examiner",
            matches(
                User.id,
                User.full_name.ilike(like),
                User.email.ilike(like),
                User.department.ilike(like),
            ),
        ).all()
        result["examiners"] = [u.to_dict() for u in examiners]

    if kind in ("all", "examinations"):
        examinations = Examination.query.filter(
            matches(
                Examination.id,
                Examination.name.ilike(like),
                Examination.exam_type.ilike(like),
                Examination.status.ilike(like),
            ),
        ).all()
        result["examinations"] = [
            examination.to_dict()
            for examination in examinations
        ]

    if kind in ("all", "bookings"):
        bookings = Booking.query.join(
            User, Booking.student_id == User.id
        ).filter(
            matches(
                Booking.id,
                User.full_name.ilike(like),
                User.email.ilike(like),
                Booking.status.ilike(like),
            )
        ).all()
        result["bookings"] = [booking.to_dict() for booking in bookings]

    return jsonify(result)


def _enqueue(task, *args, **kwargs):
    try:
        async_result = task.delay(*args, **kwargs)
        return async_result.id, None
    except Exception as exc:
        return None, str(exc)


@admin_bp.post("/jobs/reminders")
@roles_required("admin")
def queue_reminders():
    from app.tasks.jobs import send_daily_reminders

    task_id, error = _enqueue(send_daily_reminders)
    if error:
        return jsonify({"error": "Could not queue reminder job. Is Redis running?", "detail": error}), 503
    return jsonify({"message": "Daily reminder job queued.", "task_id": task_id}), 202


@admin_bp.post("/jobs/monthly-report")
@roles_required("admin")
def queue_monthly_report():
    from app.tasks.jobs import generate_monthly_report

    payload = request.get_json(silent=True) or {}
    task_id, error = _enqueue(
        generate_monthly_report, payload.get("year"), payload.get("month")
    )
    if error:
        return jsonify({"error": "Could not queue monthly report. Is Redis running?", "detail": error}), 503
    return jsonify({"message": "Monthly report job queued.", "task_id": task_id}), 202


@admin_bp.get("/reports")
@roles_required("admin")
def list_reports():
    Config.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(p.name for p in Config.REPORT_DIR.glob("monthly-*.html"))
    return jsonify({"reports": files})


@admin_bp.get("/reports/<name>")
@roles_required("admin")
def download_report(name):
    safe = Path(name).name
    if safe != name or not safe.endswith(".html") or not safe.startswith("monthly-"):
        return jsonify({"error": "Invalid report name."}), 400
    path = (Config.REPORT_DIR / safe).resolve()
    if Config.REPORT_DIR.resolve() not in path.parents:
        return jsonify({"error": "Invalid report name."}), 400
    if not path.is_file():
        return jsonify({"error": "Report not found."}), 404
    return send_file(path, as_attachment=True, download_name=safe, mimetype="text/html")


@admin_bp.post("/exports")
@roles_required("admin")
def request_export():
    payload = request.get_json(silent=True) or {}
    export_type = payload.get("export_type") or "bookings"
    job, error = create_export_job(g.current_user, export_type)
    if error:
        return jsonify({"error": error}), 400
    from app.tasks.jobs import run_csv_export

    task_id, queue_error = _enqueue(run_csv_export, job.id)
    if queue_error:
        job.status = "failed"
        job.error_message = "Broker unavailable: " + queue_error
        db.session.commit()
        return jsonify({"error": "Could not queue CSV export. Is Redis running?", "detail": queue_error}), 503
    return jsonify({"message": "Export queued.", "job": job.to_dict(), "task_id": task_id}), 202


@admin_bp.get("/exports")
@roles_required("admin")
def list_exports():
    jobs = ExportJob.query.order_by(ExportJob.id.desc()).limit(50).all()
    return jsonify({"jobs": [j.to_dict() for j in jobs]})


@admin_bp.get("/exports/<int:job_id>")
@roles_required("admin")
def export_status(job_id):
    job = ExportJob.query.get_or_404(job_id)
    return jsonify({"job": job.to_dict()})


@admin_bp.get("/exports/<int:job_id>/download")
@roles_required("admin")
def download_export(job_id):
    job = ExportJob.query.get_or_404(job_id)
    if job.status != "completed":
        return jsonify({"error": "Export is not ready."}), 400
    path = resolve_export_path(job)
    if path is None:
        return jsonify({"error": "Export file is not available."}), 404
    return send_file(path, as_attachment=True, download_name=f"{job.export_type}-{job.id}.csv", mimetype="text/csv")
