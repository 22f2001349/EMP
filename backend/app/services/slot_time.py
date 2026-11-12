"""Pure date/time conversion helpers for examination slots.

Time interpretation must be explicit. Legacy records are currently
interpreted as UTC; newly tagged IST slots will use Asia/Kolkata.
These helpers do not query or modify the application database.
"""

from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

UTC_NAME = "UTC"
IST_NAME = "Asia/Kolkata"

UTC = timezone.utc
IST = ZoneInfo(IST_NAME)

ZONES = {
    UTC_NAME: UTC,
    IST_NAME: IST,
}


def _zone(name):
    if not isinstance(name, str) or name not in ZONES:
        raise ValueError("Unsupported examination slot timezone.")
    return ZONES[name]


def _local_datetime(day, clock, timezone_name):
    zone = _zone(timezone_name)

    if not isinstance(day, date) or isinstance(day, datetime):
        raise TypeError("Slot date must be a date.")

    if not isinstance(clock, time):
        raise TypeError("Slot clock must be a time.")

    if clock.tzinfo is not None:
        raise ValueError("Slot clock must not contain timezone information.")

    return datetime.combine(day, clock).replace(tzinfo=zone)


def slot_in_utc(day, clock, timezone_name):
    """Return a naive UTC datetime for existing backend comparisons."""
    return (
        _local_datetime(day, clock, timezone_name)
        .astimezone(UTC)
        .replace(tzinfo=None)
    )


def slot_in_ist(day, clock, timezone_name):
    """Return an aware IST datetime for display and reminders."""
    return _local_datetime(day, clock, timezone_name).astimezone(IST)



def slot_timezone_name(slot):
    """Resolve the timezone of an ExamSlot-like object.

    Missing metadata preserves the historical UTC interpretation.
    """
    metadata = getattr(slot, "timezone_metadata", None)

    name = (
        UTC_NAME
        if metadata is None
        else metadata.timezone_name
    )

    _zone(name)
    return name


def slot_start_utc(slot):
    """Return a slot's scheduled start as naive UTC."""
    return slot_in_utc(
        slot.slot_date,
        slot.start_time,
        slot_timezone_name(slot),
    )


def slot_end_utc(slot):
    """Return a slot's scheduled end as naive UTC."""
    return slot_in_utc(
        slot.slot_date,
        slot.end_time,
        slot_timezone_name(slot),
    )


def calendar_date(timezone_name, *, instant=None):
    """Return the calendar date in an explicitly selected timezone."""
    zone = _zone(timezone_name)

    if instant is None:
        instant = datetime.now(UTC)

    if (
        not isinstance(instant, datetime)
        or instant.tzinfo is None
        or instant.utcoffset() is None
    ):
        raise ValueError("Instant must be a timezone-aware datetime.")

    return instant.astimezone(zone).date()
