import { useState, useEffect } from "react";
import { getRooms, getUsers, suggestSlots, createBooking } from "../api.js";
import { formatTime } from "../dates.js";

export default function FindSlot() {
  const [rooms, setRooms] = useState([]);
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  const [slots, setSlots] = useState([]);

  const [formData, setFormData] = useState({
    room_id: "",
    requester_id: "",
    attendee_ids: [],
    duration_minutes: 30,
    date: new Date().toISOString().split("T")[0],
  });

  // Fetch rooms and users on mount
  useEffect(() => {
    Promise.all([getRooms(), getUsers()])
      .then(([roomsData, usersData]) => {
        setRooms(roomsData);
        setUsers(usersData);
        if (roomsData.length > 0) {
          setFormData((prev) => ({ ...prev, room_id: roomsData[0].id }));
        }
        if (usersData.length > 0) {
          setFormData((prev) => ({ ...prev, requester_id: usersData[0].id }));
        }
      })
      .catch((err) => setError(err.message));
  }, []);

  const handleInputChange = (e) => {
    const { name, value, type } = e.target;
    if (type === "checkbox") {
      setFormData((prev) => ({
        ...prev,
        attendee_ids: prev.attendee_ids.includes(Number(value))
          ? prev.attendee_ids.filter((id) => id !== Number(value))
          : [...prev.attendee_ids, Number(value)],
      }));
    } else {
      setFormData((prev) => ({ ...prev, [name]: value }));
    }
  };

  const handleFindSlots = async (e) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setSlots([]);
    setLoading(true);

    try {
      const params = {
        requester_id: formData.requester_id,
        attendee_ids: formData.attendee_ids,
        duration_minutes: formData.duration_minutes,
        date: formData.date,
      };
      const data = await suggestSlots(formData.room_id, params);
      setSlots(data.slots);
      if (data.slots.length === 0) {
        setError("No available slots found for the selected criteria.");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleBookSlot = async (slot) => {
    setError(null);
    setSuccess(null);
    setLoading(true);

    try {
      // Re-verify slot availability by calling suggest again
      const params = {
        requester_id: formData.requester_id,
        attendee_ids: formData.attendee_ids,
        duration_minutes: formData.duration_minutes,
        date: formData.date,
      };
      const data = await suggestSlots(formData.room_id, params);
      const stillAvailable = data.slots.some(
        (s) => s.start === slot.start && s.end === slot.end
      );

      if (!stillAvailable) {
        setError("This slot was just booked by someone else. Please refresh slots.");
        setSlots(data.slots);
        return;
      }

      // Create the booking
      const attendeeIds = [Number(formData.requester_id), ...formData.attendee_ids];
      const uniqueAttendees = [...new Set(attendeeIds)];
      
      await createBooking({
        room_id: Number(formData.room_id),
        creator_id: Number(formData.requester_id),
        title: `Meeting (${formatTime(slot.start)}–${formatTime(slot.end)})`,
        attendee_ids: uniqueAttendees,
        start: slot.start,
        end: slot.end,
      });

      setSuccess(`Booked ${formatTime(slot.start)}–${formatTime(slot.end)} in ${rooms.find(r => r.id === Number(formData.room_id))?.name}`);
      setSlots(data.slots); // Refresh slots
    } catch (err) {
      if (err.message.includes("409")) {
        setError("Slot was just taken. Please try another slot.");
        // Refresh slots to show current availability
        try {
          const params = {
            requester_id: formData.requester_id,
            attendee_ids: formData.attendee_ids,
            duration_minutes: formData.duration_minutes,
            date: formData.date,
          };
          const data = await suggestSlots(formData.room_id, params);
          setSlots(data.slots);
        } catch (e) {
          // Ignore refresh error
        }
      } else {
        setError(err.message);
      }
    } finally {
      setLoading(false);
    }
  };

  const selectedRoom = rooms.find((r) => r.id === Number(formData.room_id));
  const selectedRequester = users.find((u) => u.id === Number(formData.requester_id));

  return (
    <section className="card">
      <h2>Find a Slot</h2>
      
      <form onSubmit={handleFindSlots} className="find-slot-form">
        <div className="form-row">
          <div className="form-group">
            <label htmlFor="room_id">Room</label>
            <select
              id="room_id"
              name="room_id"
              value={formData.room_id}
              onChange={handleInputChange}
              required
            >
              {rooms.map((room) => (
                <option key={room.id} value={room.id}>
                  {room.name} ({room.capacity} seats)
                </option>
              ))}
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="date">Date</label>
            <input
              type="date"
              id="date"
              name="date"
              value={formData.date}
              onChange={handleInputChange}
              required
            />
          </div>
        </div>

        <div className="form-row">
          <div className="form-group">
            <label htmlFor="requester_id">Requester</label>
            <select
              id="requester_id"
              name="requester_id"
              value={formData.requester_id}
              onChange={handleInputChange}
              required
            >
              {users.map((user) => (
                <option key={user.id} value={user.id}>
                  {user.name} ({user.role})
                </option>
              ))}
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="duration_minutes">Duration (minutes)</label>
            <select
              id="duration_minutes"
              name="duration_minutes"
              value={formData.duration_minutes}
              onChange={handleInputChange}
              required
            >
              {[15, 30, 45, 60, 90, 120, 180, 240].map((d) => (
                <option key={d} value={d}>
                  {d} min
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="form-group">
          <label>Attendees (in addition to requester)</label>
          <div className="attendee-checkboxes">
            {users
              .filter((u) => u.id !== Number(formData.requester_id))
              .map((user) => (
                <label key={user.id} className="checkbox-label">
                  <input
                    type="checkbox"
                    name="attendee_ids"
                    value={user.id}
                    checked={formData.attendee_ids.includes(user.id)}
                    onChange={handleInputChange}
                  />
                  {user.name} ({user.role})
                </label>
              ))}
          </div>
        </div>

        <button type="submit" disabled={loading} className="btn-primary">
          {loading ? "Finding slots..." : "Find Slots"}
        </button>
      </form>

      {error && <div className="error-message">{error}</div>}
      {success && <div className="success-message">{success}</div>}

      {slots.length > 0 && (
        <div className="slots-section">
          <h3>Available Slots</h3>
          <div className="slots-grid">
            {slots.map((slot, index) => (
              <button
                key={index}
                onClick={() => handleBookSlot(slot)}
                disabled={loading}
                className="slot-button"
              >
                <span className="slot-time">
                  {formatTime(slot.start)}–{formatTime(slot.end)}
                </span>
                <span className="slot-action">Book</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
