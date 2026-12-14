from datetime import datetime


def overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    """True if the time range a overlaps the time range b.

    Uses half-open intervals [start, end) so that back-to-back bookings
    (where one ends exactly when another starts) are NOT considered overlapping.
    """
    return a_start < b_end and b_start < a_end
