"""Room booking prototype - MULTI-SERVICE variant: the NOTIFICATION API.

Owns: the confirmation feed. Data: its own SQLite file
data/notifications.db. It never reads or writes the booking database:
the event the booking API sends is the only thing it knows.

Run:  uv run uvicorn app:app --port 8102   (from this folder)
"""
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

HERE = Path(__file__).parent
DATA_DIR = Path(os.environ.get("DATA_DIR", HERE / "data"))
DB_PATH = DATA_DIR / "notifications.db"
FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://localhost:8100")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS confirmations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event TEXT NOT NULL,
                booking_id INTEGER NOT NULL,
                message TEXT NOT NULL,
                received_at TEXT NOT NULL,
                UNIQUE (event, booking_id));
            """
        )


class Event(BaseModel):
    """The contract: what the booking API sends after a booking."""
    event: str
    booking_id: int
    name: str
    room: str
    date: str
    start: str


TEMPLATES = {
    "booking.confirmed": "Confirmed: {room} on {date} at {start} for {name}.",
    # Extension (cancel): the only change this service needed.
    "booking.cancelled": "Cancelled: {room} on {date} at {start} for {name}.",
}

app = FastAPI(title="Room booking - notification API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN, FRONTEND_ORIGIN.replace("localhost", "127.0.0.1")],
    allow_methods=["GET"],
    allow_headers=["*"],
)
init_db()


@app.post("/events", status_code=201)
def receive(e: Event):
    template = TEMPLATES.get(e.event, "{event} for booking {booking_id}.")
    message = template.format(**e.model_dump())
    with connect() as con:
        # Same event twice (a retry) is stored once: UNIQUE(event, booking_id).
        con.execute(
            "INSERT OR IGNORE INTO confirmations (event, booking_id, message, received_at)"
            " VALUES (?, ?, ?, ?)",
            (e.event, e.booking_id, message, now()),
        )
        row = con.execute(
            "SELECT id, message FROM confirmations WHERE event = ? AND booking_id = ?",
            (e.event, e.booking_id),
        ).fetchone()
    return {"id": row["id"], "message": row["message"]}


@app.get("/confirmations")
def list_confirmations(limit: int = 10):
    with connect() as con:
        rows = con.execute(
            "SELECT id, event, booking_id, message, received_at FROM confirmations"
            " ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]


@app.get("/health")
def health():
    return {"status": "ok", "component": "notification-api"}
