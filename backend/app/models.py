from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # admin, examiner, student
    phone = db.Column(db.String(20), default="")
    department = db.Column(db.String(80), default="")
    status = db.Column(db.String(20), default="active")  # active, inactive
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self, include_private=False):
        data = {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "phone": self.phone,
            "department": self.department,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_private:
            data["password_set"] = bool(self.password_hash)
        return data


class ExaminerProfile(db.Model):
    __tablename__ = "examiner_profiles"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    invited_at = db.Column(db.DateTime, nullable=True)
    approved_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User", backref=db.backref("examiner_profile", uselist=False))


@event.listens_for(User, "after_insert")
def create_examiner_profile(mapper, connection, user):
    if user.role == "examiner":
        connection.execute(ExaminerProfile.__table__.insert().values(user_id=user.id))


class Course(db.Model):
    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String(20), default="active")

    examinations = db.relationship("Examination", backref="course", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "status": self.status,
        }


class Examination(db.Model):
    __tablename__ = "examinations"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)
    name = db.Column(db.String(160), nullable=False)
    exam_type = db.Column(db.String(40), nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False, default=30)
    max_marks = db.Column(db.Integer, nullable=False, default=100)
    slot_creation_start = db.Column(db.DateTime, nullable=True)
    slot_creation_end = db.Column(db.DateTime, nullable=True)
    booking_start = db.Column(db.DateTime, nullable=True)
    booking_end = db.Column(db.DateTime, nullable=True)
    instructions = db.Column(db.Text, default="")
    status = db.Column(db.String(30), default="draft")
    results_published = db.Column(db.Boolean, default=False)

    rubrics = db.relationship("Rubric", backref="examination", lazy=True, cascade="all, delete-orphan")
    slots = db.relationship("ExamSlot", backref="examination", lazy=True, cascade="all, delete-orphan")
    assignments = db.relationship(
        "ExamAssignment", backref="examination", lazy=True, cascade="all, delete-orphan"
    )

    def to_dict(self, include_course=True):
        data = {
            "id": self.id,
            "course_id": self.course_id,
            "name": self.name,
            "exam_type": self.exam_type,
            "duration_minutes": self.duration_minutes,
            "max_marks": self.max_marks,
            "slot_creation_start": iso(self.slot_creation_start),
            "slot_creation_end": iso(self.slot_creation_end),
            "booking_start": iso(self.booking_start),
            "booking_end": iso(self.booking_end),
            "instructions": self.instructions,
            "status": self.status,
            "results_published": self.results_published,
        }
        if include_course and self.course:
            data["course"] = self.course.to_dict()
        return data


class ExamAssignment(db.Model):
    """Links an examiner to an examination they may create slots for."""

    __tablename__ = "exam_assignments"
    __table_args__ = (db.UniqueConstraint("examination_id", "examiner_id"),)

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    examiner = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "examination_id": self.examination_id,
            "examiner_id": self.examiner_id,
            "examiner": self.examiner.to_dict() if self.examiner else None,
        }


class Rubric(db.Model):
    __tablename__ = "rubrics"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    criterion_name = db.Column(db.String(120), nullable=False)
    max_marks = db.Column(db.Integer, nullable=False)
    weightage = db.Column(db.Float, nullable=False, default=1.0)
    description = db.Column(db.Text, default="")

    def to_dict(self):
        return {
            "id": self.id,
            "examination_id": self.examination_id,
            "criterion_name": self.criterion_name,
            "max_marks": self.max_marks,
            "weightage": self.weightage,
            "description": self.description,
        }


class ExamSlot(db.Model):
    __tablename__ = "exam_slots"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    slot_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    max_capacity = db.Column(db.Integer, nullable=False, default=1)
    available_seats = db.Column(db.Integer, nullable=False, default=1)
    status = db.Column(db.String(20), default="available")
    meeting_link = db.Column(db.String(255), default="")

    examiner = db.relationship("User")
    bookings = db.relationship("Booking", backref="slot", lazy=True)
    timezone_metadata = db.relationship(
        "SlotTimezone",
        back_populates="slot",
        uselist=False,
        cascade="all, delete-orphan",
        single_parent=True,
    )

    def to_dict(self):
        # Import locally to avoid model/service import cycles.
        from app.services.slot_time import (
            slot_in_ist,
            slot_timezone_name,
        )

        timezone_name = slot_timezone_name(self)

        start_ist = (
            slot_in_ist(
                self.slot_date,
                self.start_time,
                timezone_name,
            )
            if self.slot_date is not None
            and self.start_time is not None
            else None
        )

        end_ist = (
            slot_in_ist(
                self.slot_date,
                self.end_time,
                timezone_name,
            )
            if self.slot_date is not None
            and self.end_time is not None
            else None
        )

        return {
            "id": self.id,
            "examination_id": self.examination_id,
            "examination": self.examination.to_dict() if self.examination else None,
            "examiner_id": self.examiner_id,
            "examiner": self.examiner.to_dict() if self.examiner else None,
            "slot_date": self.slot_date.isoformat() if self.slot_date else None,
            "start_time": self.start_time.strftime("%H:%M") if self.start_time else None,
            "end_time": self.end_time.strftime("%H:%M") if self.end_time else None,
            "max_capacity": self.max_capacity,
            "available_seats": self.available_seats,
            "status": self.status,
            "meeting_link": self.meeting_link,
            "timezone_name": timezone_name,
            "starts_at": iso(start_ist),
            "display_date": (
                start_ist.date().isoformat()
                if start_ist else None
            ),
            "display_start_time": (
                start_ist.strftime("%H:%M")
                if start_ist else None
            ),
            "display_end_time": (
                end_ist.strftime("%H:%M")
                if end_ist else None
            ),
            "display_end_date": (
                end_ist.date().isoformat()
                if end_ist else None
            ),
        }



class SlotTimezone(db.Model):
    """Timezone metadata for an examination slot.

    A missing metadata row means a legacy slot, whose stored
    date/time retains the existing UTC interpretation.
    """

    __tablename__ = "slot_timezones"

    __table_args__ = (
        db.CheckConstraint(
            "timezone_name IN ('UTC', 'Asia/Kolkata')",
            name="ck_slot_timezones_allowed_zone",
        ),
    )

    slot_id = db.Column(
        db.Integer,
        db.ForeignKey("exam_slots.id", ondelete="CASCADE"),
        primary_key=True,
    )
    timezone_name = db.Column(
        db.String(64),
        nullable=False,
    )

    slot = db.relationship(
        "ExamSlot",
        back_populates="timezone_metadata",
    )

class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey("exam_slots.id"), nullable=False)
    booked_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default="booked")  # booked, cancelled, completed

    student = db.relationship("User")
    evaluation = db.relationship("Evaluation", backref="booking", uselist=False)

    def to_dict(self, include_evaluation=False, results_visible=False):
        data = {
            "id": self.id,
            "student_id": self.student_id,
            "student": self.student.to_dict() if self.student else None,
            "slot_id": self.slot_id,
            "slot": self.slot.to_dict() if self.slot else None,
            "booked_at": iso(self.booked_at),
            "status": self.status,
        }
        if include_evaluation and self.evaluation:
            data["evaluation"] = self.evaluation.to_dict(include_items=True)
            if not results_visible:
                data["evaluation"] = {"status": self.evaluation.status, "published": False}
        return data


class Evaluation(db.Model):
    __tablename__ = "evaluations"

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), unique=True, nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    total_marks = db.Column(db.Float, default=0)
    remarks = db.Column(db.Text, default="")
    evaluated_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default="submitted")

    items = db.relationship("EvaluationItem", backref="evaluation", lazy=True, cascade="all, delete-orphan")

    def to_dict(self, include_items=False):
        data = {
            "id": self.id,
            "booking_id": self.booking_id,
            "student_id": self.student_id,
            "examiner_id": self.examiner_id,
            "total_marks": self.total_marks,
            "remarks": self.remarks,
            "evaluated_at": iso(self.evaluated_at),
            "status": self.status,
        }
        if include_items:
            data["items"] = [item.to_dict() for item in self.items]
        return data


class EvaluationItem(db.Model):
    __tablename__ = "evaluation_items"

    id = db.Column(db.Integer, primary_key=True)
    evaluation_id = db.Column(db.Integer, db.ForeignKey("evaluations.id"), nullable=False)
    rubric_id = db.Column(db.Integer, db.ForeignKey("rubrics.id"), nullable=False)
    marks_awarded = db.Column(db.Float, nullable=False)

    rubric = db.relationship("Rubric")

    def to_dict(self):
        return {
            "id": self.id,
            "evaluation_id": self.evaluation_id,
            "rubric_id": self.rubric_id,
            "criterion_name": self.rubric.criterion_name if self.rubric else None,
            "max_marks": self.rubric.max_marks if self.rubric else None,
            "marks_awarded": self.marks_awarded,
        }


class ExportJob(db.Model):
    __tablename__ = "export_jobs"

    id = db.Column(db.Integer, primary_key=True)
    requested_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    export_type = db.Column(db.String(40), nullable=False)
    status = db.Column(db.String(20), default="pending")  # pending, running, completed, failed
    stored_name = db.Column(db.String(80), default="")
    error_message = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)

    requester = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "requested_by": self.requested_by,
            "export_type": self.export_type,
            "status": self.status,
            "has_file": bool(self.stored_name) and self.status == "completed",
            "error_message": self.error_message,
            "created_at": iso(self.created_at),
            "completed_at": iso(self.completed_at),
        }


def iso(value):
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)
