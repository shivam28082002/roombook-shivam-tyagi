from datetime import datetime, time


def test_list_rooms(client):
    res = client.get("/rooms")
    assert res.status_code == 200
    assert [r["name"] for r in res.json()] == ["Focus Room", "Board Room", "Huddle"]


def test_create_room(client):
    res = client.post("/rooms", json={"name": "Phone Booth", "capacity": 1})
    assert res.status_code == 201
    assert res.json()["name"] == "Phone Booth"


def test_create_room_duplicate_name(client):
    res = client.post("/rooms", json={"name": "Huddle", "capacity": 3})
    assert res.status_code == 409


def test_list_users(client):
    res = client.get("/users")
    assert res.status_code == 200
    roles = {u["name"]: u["role"] for u in res.json()}
    assert roles["Divya"] == "intern"
    assert roles["Chen"] == "manager"


# --- Task 2: /rooms/{room_id}/suggest tests ---

def test_suggest_slots_basic(client):
    """Basic suggest endpoint returns available slots."""
    res = client.get("/rooms/1/suggest", params={
        "date": "2026-12-08",
        "duration_min": 30,
        "creator_id": 1,
    })
    assert res.status_code == 200
    data = res.json()
    assert data["room_id"] == 1
    assert data["room_name"] == "Focus Room"
    assert data["date"] == "2026-12-08"
    assert isinstance(data["slots"], list)
    # Should have slots available
    assert len(data["slots"]) > 0
    # Check slot structure
    slot = data["slots"][0]
    assert "start" in slot
    assert "end" in slot


def test_suggest_slots_15_min_boundaries(client):
    """Slots should align to 15-minute boundaries."""
    res = client.get("/rooms/1/suggest", params={
        "date": "2026-12-08",
        "duration_min": 30,
        "creator_id": 1,
    })
    data = res.json()
    for slot in data["slots"]:
        start = datetime.fromisoformat(slot["start"])
        end = datetime.fromisoformat(slot["end"])
        assert start.minute % 15 == 0
        assert end.minute % 15 == 0


def test_suggest_slots_within_working_hours(client):
    """All slots should be within 09:30-18:30."""
    res = client.get("/rooms/1/suggest", params={
        "date": "2026-12-08",
        "duration_min": 60,
        "creator_id": 1,
    })
    data = res.json()
    for slot in data["slots"]:
        start = datetime.fromisoformat(slot["start"])
        end = datetime.fromisoformat(slot["end"])
        assert start.time() >= time(9, 30)
        assert end.time() <= time(18, 30)


def test_suggest_slots_respects_existing_bookings(client):
    """Slots should not overlap with existing bookings."""
    # Room 1 has bookings on 2026-12-07: 09:30-10:00, 10:00-11:30, 14:00-14:30, 16:00-16:30
    res = client.get("/rooms/1/suggest", params={
        "date": "2026-12-07",
        "duration_min": 30,
        "creator_id": 1,
    })
    data = res.json()
    # Should not have slots during booked times
    booked_times = [(9, 30, 10, 0), (10, 0, 11, 30), (14, 0, 14, 30), (16, 0, 16, 30)]
    for slot in data["slots"]:
        start = datetime.fromisoformat(slot["start"])
        end = datetime.fromisoformat(slot["end"])
        for bs_h, bs_m, be_h, be_m in booked_times:
            booked_start = time(bs_h, bs_m)
            booked_end = time(be_h, be_m)
            # Half-open: slot should not overlap
            assert not (start.time() < booked_end and end.time() > booked_start)


def test_suggest_slots_cleaning_buffer_after_long_meeting(client):
    """15-min cleaning buffer after meetings > 60 min."""
    # Room 1 has "Hiring panel" 10:00-11:30 (90 min) on 2026-12-07
    # Should have buffer until 11:45
    res = client.get("/rooms/1/suggest", params={
        "date": "2026-12-07",
        "duration_min": 30,
        "creator_id": 1,
    })
    data = res.json()
    # No slot should start before 11:45 (after cleaning buffer)
    for slot in data["slots"]:
        start = datetime.fromisoformat(slot["start"])
        if start.time() < time(11, 45):
            # This would be during the cleaning buffer
            assert start.time() >= time(11, 45), f"Slot at {start.time()} should be after cleaning buffer"


def test_suggest_slots_interns_cannot_book_board_room(client):
    """Interns (Divya, id=4) cannot book Board Room (id=2)."""
    res = client.get("/rooms/2/suggest", params={
        "date": "2026-12-08",
        "duration_min": 30,
        "creator_id": 4,  # Divya is intern
    })
    assert res.status_code == 200
    data = res.json()
    assert data["slots"] == []  # No slots available for interns


def test_suggest_slots_intern_attendee_blocks_board_room(client):
    """Intern attendee blocks Board Room booking."""
    res = client.get("/rooms/2/suggest", params={
        "date": "2026-12-08",
        "duration_min": 30,
        "creator_id": 1,  # Asha is employee
        "attendee_ids": [4],  # Divya is intern
    })
    assert res.status_code == 200
    data = res.json()
    assert data["slots"] == []


def test_suggest_slots_lunch_blocked_for_long_meetings(client):
    """Lunch hour (13:00-14:00) blocked for meetings > 30 min."""
    res = client.get("/rooms/1/suggest", params={
        "date": "2026-12-08",
        "duration_min": 60,  # > 30 min
        "creator_id": 1,
    })
    data = res.json()
    for slot in data["slots"]:
        start = datetime.fromisoformat(slot["start"])
        end = datetime.fromisoformat(slot["end"])
        # Should not overlap with lunch 13:00-14:00
        assert not (start.time() < time(14, 0) and end.time() > time(13, 0))


def test_suggest_slots_lunch_allowed_for_short_meetings(client):
    """Lunch hour allowed for meetings <= 30 min."""
    res = client.get("/rooms/1/suggest", params={
        "date": "2026-12-08",
        "duration_min": 30,  # <= 30 min
        "creator_id": 1,
    })
    data = res.json()
    # Should have slots during lunch
    lunch_slots = [
        s for s in data["slots"]
        if datetime.fromisoformat(s["start"]).time() >= time(13, 0)
        and datetime.fromisoformat(s["end"]).time() <= time(14, 0)
    ]
    assert len(lunch_slots) > 0


def test_suggest_slots_unknown_room_returns_404(client):
    """Unknown room returns 404."""
    res = client.get("/rooms/999/suggest", params={
        "date": "2026-12-08",
        "duration_min": 30,
        "creator_id": 1,
    })
    assert res.status_code == 404


def test_suggest_slots_invalid_date_returns_400(client):
    """Invalid date format returns 400."""
    res = client.get("/rooms/1/suggest", params={
        "date": "invalid-date",
        "duration_min": 30,
        "creator_id": 1,
    })
    assert res.status_code == 400


def test_suggest_slots_back_to_back_allowed(client):
    """Back-to-back slots should be allowed (end == start)."""
    # Room 3 has Standup sync 11:45-12:15 on 2026-12-07
    # Next available should be 12:15
    res = client.get("/rooms/3/suggest", params={
        "date": "2026-12-07",
        "duration_min": 30,
        "creator_id": 1,
    })
    data = res.json()
    # Should have a slot starting at 12:15 (right after Standup sync)
    slot_starts = [datetime.fromisoformat(s["start"]).time() for s in data["slots"]]
    assert time(12, 15) in slot_starts
