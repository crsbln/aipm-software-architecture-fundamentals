# Room-booking prototypes: one product, two architectures

Both prototypes implement the same approved brief
([../prototype-brief.md](../prototype-brief.md)) and pass the same acceptance
tests. Stack (as the handout recommends): plain HTML, CSS and JavaScript,
FastAPI, SQLite via Python's `sqlite3`.

```text
monolith/                      ONE process, port 8000
  app.py                       page + API + booking rule + confirmations
  static/                      browser page (index.html, app.js, style.css, config.js)
  data/monolith.db             created on start: rooms, bookings, confirmations

multi-service/                 THREE processes
  frontend/server.py           port 8100: serves the page only, no data
  booking_api/app.py           port 8101: rooms, bookings, the booking rule
  booking_api/data/booking.db  owned by the booking API only
  notification_api/app.py      port 8102: confirmation feed
  notification_api/data/notifications.db   owned by the notification API only
  run_all.py                   starts all three

tests/                         the shared acceptance tests (run against both)
```

The browser page (`app.js`, `index.html`, `style.css`) is the same file in both
variants. Only its config differs: where the API and the confirmation feed live.

## Run

Needs [uv](https://docs.astral.sh/uv/). From this `prototypes` folder:

```bash
uv sync

# Monolith: open http://localhost:8000
cd monolith && uv run uvicorn app:app --port 8000

# Multi-service, all three at once: open http://localhost:8100
uv run python multi-service/run_all.py

# Multi-service, one by one (to test the failure case, leave out the
# notification API), each in its own terminal:
cd multi-service/notification_api && uv run uvicorn app:app --port 8102
cd multi-service/booking_api      && uv run uvicorn app:app --port 8101
cd multi-service/frontend         && uv run uvicorn server:app --port 8100
```

Every API has interactive docs at `/docs` (for example
http://localhost:8101/docs).

## Test

```bash
uv run pytest -v
```

The tests start the real processes on test ports (18000, 18100-18102) with
fresh databases in a temporary folder, so they never touch your local data.
`tests/test_acceptance.py` runs every acceptance criterion against both
variants. `tests/test_multi_service.py` adds the multi-service-only checks: the
notification service is down, each service owns its own data, a repeated event
is stored once. `tests/test_extension_cancel.py` tests the optional extension
(cancel a booking) in both variants, plus a cancellation while the notification
service is down. Result on 2026-11-26: 20 passed (about 2 minutes, because every
test starts real processes).

## API contract

| Method and path | Monolith (8000) | Booking API (8101) | Notification API (8102) |
|---|---|---|---|
| `GET /api/rooms` | yes | yes | |
| `GET /api/availability?date=` | yes | yes | |
| `GET /api/bookings?date=` | yes | yes | |
| `POST /api/bookings` | yes | yes | |
| `DELETE /api/bookings/{id}` (extension) | yes | yes | |
| `GET /api/confirmations` | yes | | |
| `POST /events` | | | yes (called by the booking API) |
| `GET /confirmations` | | | yes |
| `GET /health` | yes | yes | yes |

Event the booking API sends to the notification API (`POST /events`):

```json
{"event": "booking.confirmed", "booking_id": 1, "name": "Test User A",
 "room": "Aurora", "date": "2026-12-01", "start": "10:00"}
```

The extension adds a second event type, `booking.cancelled`, with the same
fields.

Built by Claude Code (delegated pass, 2026-11-26). Owner review pending.
