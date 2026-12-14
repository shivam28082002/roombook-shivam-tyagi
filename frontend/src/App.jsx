import { useState } from "react";
import DateNav from "./components/DateNav.jsx";
import RoomList from "./components/RoomList.jsx";
import BookingList from "./components/BookingList.jsx";
import FindSlot from "./components/FindSlot.jsx";

const FIRST_SEEDED_DAY = "2026-12-07";

export default function App() {
  const [date, setDate] = useState(FIRST_SEEDED_DAY);
  const [activeTab, setActiveTab] = useState("bookings");

  return (
    <main>
      <header>
        <h1>RoomBook</h1>
        <DateNav date={date} onChange={setDate} />
      </header>
      <nav className="tab-nav" role="tablist">
        <button
          role="tab"
          aria-selected={activeTab === "bookings"}
          onClick={() => setActiveTab("bookings")}
          className={activeTab === "bookings" ? "active" : ""}
        >
          View Bookings
        </button>
        <button
          role="tab"
          aria-selected={activeTab === "find-slot"}
          onClick={() => setActiveTab("find-slot")}
          className={activeTab === "find-slot" ? "active" : ""}
        >
          Find a Slot
        </button>
      </nav>
      <div className="layout">
        {activeTab === "bookings" && (
          <>
            <RoomList />
            <BookingList date={date} />
          </>
        )}
        {activeTab === "find-slot" && <FindSlot />}
      </div>
    </main>
  );
}
