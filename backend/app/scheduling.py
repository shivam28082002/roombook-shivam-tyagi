from datetime import datetime, time, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Booking, Room, User


WORK_START = time(9, 30)
WORK_END = time(18, 30)
LUNCH_START = time(13, 0)
LUNCH_END = time(14, 0)
SLOT_MINUTES = 15
CLEANING_BUFFER_MINUTES = 15


def overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    """True if the time range a overlaps the time range b.

    Uses half-open intervals [start, end) so that back-to-back bookings
    (where one ends exactly when another starts) are NOT considered overlapping.
    """
    return a_start < b_end and b_start < a_end


def _round_up_to_slot(dt: datetime) -> datetime:
    """Round up datetime to next 15-minute boundary."""
    minutes = dt.minute
    remainder = minutes % SLOT_MINUTES
    if remainder == 0:
        return dt.replace(second=0, microsecond=0)
    return (dt + timedelta(minutes=SLOT_MINUTES - remainder)).replace(second=0, microsecond=0)


def _round_down_to_slot(dt: datetime) -> datetime:
    """Round down datetime to previous 15-minute boundary."""
    minutes = dt.minute
    remainder = minutes % SLOT_MINUTES
    if remainder == 0:
        return dt.replace(second=0, microsecond=0)
    return (dt - timedelta(minutes=remainder)).replace(second=0, microsecond=0)


def _is_within_work_hours(start: datetime, end: datetime) -> bool:
    """Check if the slot is within working hours (09:30-18:30)."""
    t_start = start.time()
    t_end = end.time()
    return t_start >= WORK_START and t_end <= WORK_END


def _is_lunch_blocked(start: datetime, end: datetime, duration_min: int) -> bool:
    """Check if slot overlaps lunch hour (13:00-14:00) for meetings >30 min."""
    if duration_min <= 30:
        return False
    t_start = start.time()
    t_end = end.time()
    # Overlaps lunch if start < 14:00 and end > 13:00
    return t_start < LUNCH_END and t_end > LUNCH_START


def _has_intern(attendee_ids: list[int], db: Session) -> bool:
    """Check if any attendee is an intern."""
    if not attendee_ids:
        return False
    stmt = select(User).where(User.id.in_(attendee_ids), User.role == "intern")
    return db.scalar(stmt) is not None


def _is_board_room(room: Room) -> bool:
    """Check if room is the Board Room."""
    return room.name.lower() == "board room"


def _get_existing_bookings(room_id: int, date: datetime, db: Session) -> list[Booking]:
    """Get all bookings for a room on a specific date."""
    day_start = datetime.combine(date.date(), time.min)
    day_end = day_start + timedelta(days=1)
    stmt = select(Booking).where(
        Booking.room_id == room_id,
        Booking.start >= day_start,
        Booking.start < day_end,
    ).order_by(Booking.start)
    return db.scalars(stmt).all()


def _slot_conflicts_with_bookings(
    slot_start: datetime,
    slot_end: datetime,
    bookings: list[Booking],
    duration_min: int,
) -> bool:
    """Check if a slot conflicts with any existing booking including cleaning buffer."""
    for booking in bookings:
        booking_end = booking.end
        # Add cleaning buffer if meeting > 60 minutes
        if (booking.end - booking.start).total_seconds() / 60 > 60:
            booking_end = booking.end + timedelta(minutes=CLEANING_BUFFER_MINUTES)

        if overlaps(slot_start, slot_end, booking.start, booking_end):
            return True
    return False


def suggest_slots_for_room(
    room_id: int,
    date: datetime,
    duration_min: int,
    creator_id: int,
    attendee_ids: list[int],
    db: Session,
) -> Optional[dict]:
    """Find available slots for a room on a given date.

    Business rules:
    - Working hours: 09:30-18:30
    - Slots on 15-minute boundaries
    - 15-min cleaning buffer after meetings >60 min
    - Interns cannot book Board Room
    - Lunch hour (13:00-14:00) blocked for meetings >30 min
    """
    room = db.get(Room, room_id)
    if room is None:
        return None

    # Interns cannot book Board Room
    if _is_board_room(room) and _has_intern(attendee_ids + [creator_id], db):
        return {"room_id": room.id, "room_name": room.name, "slots": []}

    # Get existing bookings for the room on this date
    bookings = _get_existing_bookings(room_id, date, db)

    # Generate all possible slots within working hours
    day_start = datetime.combine(date.date(), WORK_START)
    day_end = datetime.combine(date.date(), WORK_END)

    # Round start up to slot boundary, round end down
    current = _round_up_to_slot(day_start)
    end_boundary = _round_down_to_slot(day_end)

    available_slots = []

    while current + timedelta(minutes=duration_min) <= end_boundary:
        slot_start = current
        slot_end = current + timedelta(minutes=duration_min)

        # Check working hours
        if not _is_within_work_hours(slot_start, slot_end):
            current += timedelta(minutes=SLOT_MINUTES)
            continue

        # Check lunch block
        if _is_lunch_blocked(slot_start, slot_end, duration_min):
            current += timedelta(minutes=SLOT_MINUTES)
            continue

        # Check conflicts with existing bookings (including cleaning buffer)
        if _slot_conflicts_with_bookings(slot_start, slot_end, bookings, duration_min):
            current += timedelta(minutes=SLOT_MINUTES)
            continue

        available_slots.append({"start": slot_start, "end": slot_end})
        current += timedelta(minutes=SLOT_MINUTES)

    return {
        "room_id": room.id,
        "room_name": room.name,
        "slots": available_slots,
    }
