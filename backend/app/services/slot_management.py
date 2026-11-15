from datetime import datetime

from app.models import Booking, db
from app.services.rules import can_update_slots
from app.services.slot_time import IST_NAME, calendar_date, slot_timezone_name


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


def validate_slot_schedule(payload, slot=None, *, today=calendar_date):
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
    if day < today(time_basis):
        return None, "Slot date cannot be in the past."

    return (day, start, end), None


def slot_management_error(slot, action):
    if slot.examination.results_published:
        return "Published examination slots cannot be modified."
    if slot.status not in ("available", "full"):
        return "Only available or full slots can be managed."
    if not can_update_slots(slot.examination):
        return f"Slots cannot be {action} after booking has started."
    return None


def edit_slot(slot, payload):
    if not isinstance(payload, dict):
        return "Invalid slot details."
    error = slot_management_error(slot, "changed")
    if error:
        return error
    schedule, error = validate_slot_schedule(payload, slot)
    if error:
        return error

    if payload.get("max_capacity") is not None:
        try:
            capacity = int(payload["max_capacity"])
        except (TypeError, ValueError, OverflowError):
            return "Capacity must be an integer."
        if capacity < 1:
            return "Capacity must be at least 1."
        booked = slot.max_capacity - slot.available_seats
        if capacity < booked:
            return "Capacity cannot be less than already booked seats."
        slot.max_capacity = capacity
        slot.available_seats = capacity - booked
        slot.status = "full" if slot.available_seats == 0 else "available"

    slot.slot_date, slot.start_time, slot.end_time = schedule
    if "meeting_link" in payload:
        slot.meeting_link = str(payload["meeting_link"]).strip()
    db.session.commit()
    return None


def cancel_slot(slot):
    error = slot_management_error(slot, "removed")
    if error:
        return error
    if Booking.query.filter(Booking.slot_id == slot.id, Booking.status != "cancelled").first():
        return "Cannot remove a slot that already has bookings."
    slot.status = "cancelled"
    db.session.commit()
    return None
