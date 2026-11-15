from datetime import datetime, timezone


EXAM_TYPES = ("viva", "practical", "project_demo", "assessment")
EXAM_STATUSES = ("draft", "slot_creation", "booking_open", "closed", "completed")
SLOT_STATUSES = ("available", "full", "cancelled", "completed")
BOOKING_STATUSES = ("booked", "cancelled", "completed")


def parse_datetime(value):
    if not value:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1]
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None

    # Existing examination windows use naive UTC in SQLite.
    # Normalize explicit offsets without changing legacy naive values.
    if parsed.tzinfo is not None:
        return parsed.astimezone(timezone.utc).replace(tzinfo=None)

    return parsed


def now():
    return datetime.utcnow()


def can_create_slots(exam, current=None):
    if getattr(exam, "results_published", False):
        return False
    current = current or now()
    if exam.status != "slot_creation":
        return False
    if exam.slot_creation_start and current < exam.slot_creation_start:
        return False
    if exam.slot_creation_end and current > exam.slot_creation_end:
        return False
    return True


def can_update_slots(exam, current=None):
    # Examiners may edit slots only before student booking begins.
    if getattr(exam, "results_published", False):
        return False
    current = current or now()
    if exam.booking_start and current >= exam.booking_start:
        return False
    if exam.status in ("booking_open", "closed", "completed"):
        return False
    return True


def can_book(exam, current=None):
    current = current or now()
    if exam.status != "booking_open":
        return False
    if exam.booking_start and current < exam.booking_start:
        return False
    if exam.booking_end and current > exam.booking_end:
        return False
    return True


def can_cancel_booking(exam, current=None):
    current = current or now()
    if exam.status in ("closed", "completed"):
        return False
    if exam.booking_end and current > exam.booking_end:
        return False
    return True


def required_fields(payload, fields):
    missing = [field for field in fields if payload.get(field) in (None, "")]
    return missing
