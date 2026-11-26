"""Room booking prototype - MONOLITH variant.

One process does everything: it serves the browser page, answers the API,
enforces the booking rule, stores bookings and writes the confirmation.
All data lives in one SQLite file: data/monolith.db.

Run:  uv run uvicorn app:app --port 8000   (from this folder)
Open: http://localhost:8000
"""
import os
import sqlite3
from datetime import date as Date
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

HERE = Path(__file__).parent
DATA_DIR = Path(os.environ.get("DATA_DIR", HERE / "data"))
DB_PATH = DATA_DIR / "monolith.db"

# The product's fixed catalogue: three rooms, eight one-hour slots a day.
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
    """Create the three tables once. Rooms, bookings and confirmations
    all live in the same database: the monolith owns everything."""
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
                created_at TEXT NOT NULL);
            -- Safety net: the database itself refuses a second booking
            -- for the same room, date and start time.
            CREATE UNIQUE INDEX IF NOT EXISTS one_booking_per_slot
                ON bookings(room_id, date, start);
            -- Extension (cancel): booking_id is a plain number here, not a
            -- foreign key, so a confirmation outlives a cancelled booking.
            CREATE TABLE IF NOT EXISTS confirmations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                booking_id INTEGER NOT NULL,
                message TEXT NOT NULL, created_at TEXT NOT NULL);
            """
        )
        con.executemany("INSERT OR IGNORE INTO rooms VALUES (?, ?, ?, ?)", ROOMS)


class BookingIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    room_id: int
    date: Date
    start: str


app = FastAPI(title="Room booking - monolith")
init_db()


@app.get("/api/rooms")
def list_rooms():
    with connect() as con:
        return [dict(r) for r in con.execute("SELECT * FROM rooms ORDER BY id")]


@app.get("/api/availability")
def availability(date: Date):
    """Every room with every slot of one day, marked free or taken."""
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
            "SELECT b.id, b.name, b.room_id, r.name AS room, b.date, b.start"
            " FROM bookings b JOIN rooms r ON r.id = b.room_id"
            " WHERE b.date = ? ORDER BY b.start, r.id",
            (date.isoformat(),),
        )
        return [dict(r) for r in rows]


@app.post("/api/bookings", status_code=201)
def create_booking(b: BookingIn):
    """The booking rule lives here: one room, one slot, one booking."""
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
            # Two requests raced past the check: the unique index caught it.
            raise HTTPException(409, f"{room['name']} was just booked by someone else.")
        booking_id = cur.lastrowid
        # Confirmation: written in the SAME transaction, same database.
        message = f"Confirmed: {room['name']} on {day} at {b.start} for {b.name.strip()}."
        con.execute(
            "INSERT INTO confirmations (booking_id, message, created_at) VALUES (?, ?, ?)",
            (booking_id, message, now()),
        )
    return {
        "booking": {"id": booking_id, "name": b.name.strip(), "room_id": b.room_id,
                    "room": room["name"], "date": day, "start": b.start},
        "confirmation": {"message": message, "delivered": True},
    }


@app.delete("/api/bookings/{booking_id}")
def cancel_booking(booking_id: int):
    """Extension: cancel a booking. The slot becomes free again and the
    cancellation is confirmed in the same transaction."""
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
        message = (f"Cancelled: {booking['room']} on {booking['date']}"
                   f" at {booking['start']} for {booking['name']}.")
        con.execute(
            "INSERT INTO confirmations (booking_id, message, created_at) VALUES (?, ?, ?)",
            (booking_id, message, now()),
        )
    return {"cancelled": booking,
            "confirmation": {"message": message, "delivered": True}}


@app.get("/api/confirmations")
def list_confirmations(limit: int = 10):
    with connect() as con:
        rows = con.execute(
            "SELECT id, booking_id, message, created_at FROM confirmations"
            " ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]


@app.get("/health")
def health():
    return {"status": "ok", "component": "monolith"}


# The browser page is served by the same process.
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")


@app.get("/")
def page():
    return FileResponse(HERE / "static" / "index.html")
