"""Room booking prototype - MULTI-SERVICE variant: the BOOKING API.

Owns: rooms, bookings and the booking rule (no double booking).
Data: its own SQLite file data/booking.db. Nobody else touches it.
After a booking is saved it tells the notification service over HTTP.
If that call fails, the booking still stands; it is marked
notification_status = 'failed' so the gap is visible.

Run:  uv run uvicorn app:app --port 8101   (from this folder)
"""
import os
import sqlite3
from datetime import date as Date
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

HERE = Path(__file__).parent
DATA_DIR = Path(os.environ.get("DATA_DIR", HERE / "data"))
DB_PATH = DATA_DIR / "booking.db"
NOTIFY_URL = os.environ.get("NOTIFY_URL", "http://localhost:8102")
NOTIFY_TIMEOUT = float(os.environ.get("NOTIFY_TIMEOUT", "1.0"))  # seconds
FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://localhost:8100")

SLOTS = ["09:00", "10:00", "11:00", "12:00", "13:00", "14:00", "15:00", "16:00"]
ROOMS = [
    (1, "Aurora", 4, "screen"),
    (2, "Harbor", 8, "whiteboard, screen"),
    (3, "Summit", 12, "video call kit"),
]


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS rooms (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL,
                capacity INTEGER NOT NULL, equipment TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                room_id INTEGER NOT NULL REFERENCES rooms(id),
                date TEXT NOT NULL, start TEXT NOT NULL,
                created_at TEXT NOT NULL,
                notification_status TEXT NOT NULL DEFAULT 'pending');
            CREATE UNIQUE INDEX IF NOT EXISTS one_booking_per_slot
                ON bookings(room_id, date, start);
            """
        )
        con.executemany("INSERT OR IGNORE INTO rooms VALUES (?, ?, ?, ?)", ROOMS)


class BookingIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    room_id: int
    date: Date
    start: str


app = FastAPI(title="Room booking - booking API")
# The page comes from another address (the frontend service),
# so the browser needs explicit permission to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN, FRONTEND_ORIGIN.replace("localhost", "127.0.0.1")],
    allow_methods=["*"],
    allow_headers=["*"],
)
init_db()


def notify(event: str, booking: dict) -> dict | None:
    """The contract with the notification service: one HTTP POST.
    Returns its answer, or None when it cannot be reached in time."""
    payload = {"event": event, "booking_id": booking["id"], "name": booking["name"],
               "room": booking["room"], "date": booking["date"], "start": booking["start"]}
    try:
        res = httpx.post(f"{NOTIFY_URL}/events", json=payload, timeout=NOTIFY_TIMEOUT)
        res.raise_for_status()
        return res.json()
    except httpx.HTTPError:
        return None


@app.get("/api/rooms")
def list_rooms():
    with connect() as con:
        return [dict(r) for r in con.execute("SELECT * FROM rooms ORDER BY id")]


@app.get("/api/availability")
def availability(date: Date):
    with connect() as con:
        taken = {
            (r["room_id"], r["start"])
            for r in con.execute(
                "SELECT room_id, start FROM bookings WHERE date = ?",
                (date.isoformat(),),
            )
        }
        rooms = [dict(r) for r in con.execute("SELECT * FROM rooms ORDER BY id")]
    for room in rooms:
        room["slots"] = [
            {"start": s, "free": (room["id"], s) not in taken} for s in SLOTS
        ]
    return {"date": date.isoformat(), "rooms": rooms}


@app.get("/api/bookings")
def list_bookings(date: Date):
    with connect() as con:
        rows = con.execute(
            "SELECT b.id, b.name, b.room_id, r.name AS room, b.date, b.start,"
            " b.notification_status FROM bookings b JOIN rooms r ON r.id = b.room_id"
            " WHERE b.date = ? ORDER BY b.start, r.id",
            (date.isoformat(),),
        )
        return [dict(r) for r in rows]


@app.post("/api/bookings", status_code=201)
def create_booking(b: BookingIn):
    """The booking rule lives here, and only here."""
    if b.start not in SLOTS:
        raise HTTPException(422, f"Start time must be one of {', '.join(SLOTS)}.")
    day = b.date.isoformat()
    with connect() as con:
        room = con.execute("SELECT * FROM rooms WHERE id = ?", (b.room_id,)).fetchone()
        if room is None:
            raise HTTPException(404, "This room does not exist.")
        clash = con.execute(
            "SELECT 1 FROM bookings WHERE room_id = ? AND date = ? AND start = ?",
            (b.room_id, day, b.start),
        ).fetchone()
        if clash:
            raise HTTPException(
                409, f"{room['name']} is already booked on {day} at {b.start}. "
                "Please pick another room or time.")
        try:
            cur = con.execute(
                "INSERT INTO bookings (name, room_id, date, start, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (b.name.strip(), b.room_id, day, b.start, now()),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, f"{room['name']} was just booked by someone else.")
        booking = {"id": cur.lastrowid, "name": b.name.strip(), "room_id": b.room_id,
                   "room": room["name"], "date": day, "start": b.start}
    # The booking is saved (committed) BEFORE we call the other service.
    answer = notify("booking.confirmed", booking)
    status = "sent" if answer else "failed"
    with connect() as con:
        con.execute("UPDATE bookings SET notification_status = ? WHERE id = ?",
                    (status, booking["id"]))
    message = (answer or {}).get(
        "message", f"Booked: {room['name']} on {day} at {b.start} for {booking['name']}.")
    return {"booking": booking,
            "confirmation": {"message": message, "delivered": answer is not None}}


@app.delete("/api/bookings/{booking_id}")
def cancel_booking(booking_id: int):
    """Extension: cancel a booking. The booking API frees the slot in its
    own data, then tells the notification service with a second event."""
    with connect() as con:
        row = con.execute(
            "SELECT b.id, b.name, b.room_id, r.name AS room, b.date, b.start"
            " FROM bookings b JOIN rooms r ON r.id = b.room_id WHERE b.id = ?",
            (booking_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(404, "This booking does not exist (any more).")
        booking = dict(row)
        con.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
    # The cancellation is saved (committed) BEFORE we call the other service.
    answer = notify("booking.cancelled", booking)
    message = (answer or {}).get(
        "message", f"Cancelled: {booking['room']} on {booking['date']}"
                   f" at {booking['start']} for {booking['name']}.")
    return {"cancelled": booking,
            "confirmation": {"message": message, "delivered": answer is not None}}


@app.get("/health")
def health():
    return {"status": "ok", "component": "booking-api"}
