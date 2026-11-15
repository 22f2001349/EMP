from sqlalchemy import case, select, update

from app.models import Booking, ExamSlot, db
from app.services.rules import can_book, can_cancel_booking, now
from app.services.slot_time import slot_start_utc


def active_booking_for_exam(student_id, examination_id):
    return (
        Booking.query.join(ExamSlot)
        .filter(
            Booking.student_id == student_id,
            Booking.status.in_(("booked", "completed")),
            ExamSlot.examination_id == examination_id,
        )
        .first()
    )


def refresh_slot_status(slot):
    if slot.status == "cancelled":
        return
    if slot.available_seats <= 0:
        slot.status = "full"
        slot.available_seats = 0
    elif slot.status == "full" and slot.available_seats > 0:
        slot.status = "available"


def book_slot(student, slot):
    exam = slot.examination
    if not exam:
        return None, "Examination not found."
    if exam.results_published:
        return None, (
            "Bookings cannot be created after examination results are published."
        )
    current = now()
    if not can_book(exam, current):
        return None, "Slot booking is not open for this examination."
    if slot.status in ("cancelled", "completed"):
        return None, "This slot is not available."
    if slot_start_utc(slot) <= current:
        return None, "This examination slot has already started."
    if slot.available_seats <= 0 or slot.status == "full":
        return None, "This slot is full."
    existing = active_booking_for_exam(student.id, exam.id)
    if existing:
        return None, "You already have a booking for this examination."

    duplicate = (
        select(Booking.id).join(ExamSlot, Booking.slot_id == ExamSlot.id)
        .where(
            Booking.student_id == student.id,
            Booking.status.in_(("booked", "completed")),
            ExamSlot.examination_id == exam.id,
        )
        .correlate(None)
        .exists()
    )
    # Recheck capacity and duplicate bookings in the atomic seat update.
    reserved = db.session.execute(
        update(ExamSlot)
        .where(
            ExamSlot.id == slot.id,
            ExamSlot.status == "available",
            ExamSlot.available_seats > 0,
            ~duplicate,
        )
        .values(
            available_seats=ExamSlot.available_seats - 1,
            status=case((ExamSlot.available_seats == 1, "full"), else_="available"),
        )
        .execution_options(synchronize_session=False)
    )
    if reserved.rowcount != 1:
        db.session.rollback()
        return None, "The slot is no longer available or you already have a booking for this examination."

    booking = Booking(student_id=student.id, slot_id=slot.id, status="booked")
    db.session.add(booking)
    db.session.commit()
    return booking, None


def cancel_booking(student, booking):
    if booking.student_id != student.id:
        return None, "You can only cancel your own booking."
    if booking.status != "booked":
        return None, "Only an active booking can be cancelled."
    exam = booking.slot.examination
    if exam.results_published:
        return None, (
            "Bookings cannot be cancelled after examination results are published."
        )
    if not can_cancel_booking(exam):
        return None, "The booking deadline has passed."
    booking.status = "cancelled"
    slot = booking.slot
    if slot.status != "cancelled":
        slot.available_seats += 1
        if slot.available_seats > slot.max_capacity:
            slot.available_seats = slot.max_capacity
        refresh_slot_status(slot)
    db.session.commit()
    return booking, None


def move_booking_to_slot(booking, new_slot, *, require_different_examiner=False):
    if booking.status != "booked":
        return None, "Only an active booking can be moved."
    if booking.slot.examination.results_published:
        return None, (
            "Bookings cannot be rescheduled after examination results are published."
        )
    if new_slot.status in ("cancelled", "completed"):
        return None, "Target slot is not available."
    if new_slot.available_seats <= 0:
        return None, "Target slot is full."
    if new_slot.examination_id != booking.slot.examination_id:
        return None, "The new slot must belong to the same examination."
    if new_slot.id == booking.slot_id:
        return None, "Booking is already on this slot."

    old_slot = booking.slot
    if require_different_examiner and new_slot.examiner_id == old_slot.examiner_id:
        return None, "Choose a slot with a different examiner."
    if slot_start_utc(new_slot) <= now():
        return None, "The target examination slot has already started."

    old_slot.available_seats += 1
    if old_slot.available_seats > old_slot.max_capacity:
        old_slot.available_seats = old_slot.max_capacity
    refresh_slot_status(old_slot)

    new_slot.available_seats -= 1
    refresh_slot_status(new_slot)
    booking.slot_id = new_slot.id
    db.session.commit()
    return booking, None


def complete_slot(slot):
    if slot.examination.results_published:
        return None, "Published examination slots cannot be completed."

    if slot.status == "completed":
        return None, "Slot is already completed."

    if slot.status == "cancelled":
        return None, "Cancelled slots cannot be completed."

    for booking in slot.bookings:
        if booking.status == "cancelled":
            continue
        evaluation = booking.evaluation
        if evaluation is None or evaluation.status != "submitted":
            return None, (
                "All non-cancelled slot bookings must have "
                "submitted evaluations before slot completion."
            )

    slot.status = "completed"
    for booking in slot.bookings:
        if booking.status == "booked":
            booking.status = "completed"

    db.session.commit()
    return slot, None
