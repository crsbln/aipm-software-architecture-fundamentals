# Architecture Comparison: Monolith vs Multi-Service

Handout Part 8 (data flow and non-functional risks), lesson 05's "Trace One
Booking" activity, and the optional extension. Everything here was observed on the
two prototypes in [prototypes/](prototypes/) on 2026-11-26: test results, file
paths, measured times. Not generic assumptions.

> Who did this: Claude Code did a delegated pass on 2026-11-26. Owner review is pending.

## Component maps

```text
MONOLITH (1 process, port 8000)
  Browser --HTTP--> monolith/app.py
                      |- page (static/)
                      |- API + booking rule
                      |- confirmations
                      '- data/monolith.db  (rooms, bookings, confirmations)

MULTI-SERVICE (3 processes)
  Browser --page--> frontend/server.py (8100)   no data
  Browser --API---> booking_api/app.py (8101) --> data/booking.db (rooms, bookings)
                        |
                        '--POST /events--> notification_api/app.py (8102)
                                              '--> data/notifications.db (confirmations)
  Browser --feed--> notification_api /confirmations
```

## Trace one booking (lesson 05 activity)

| Step | Monolith evidence | Multi-service evidence |
|---|---|---|
| The browser sends booking details | `POST /api/bookings` to port 8000 (`static/app.js`, function `book`) | `POST /api/bookings` to port 8101; the page itself came from port 8100 |
| The API validates the request | `create_booking` in `monolith/app.py`: slot list, room exists, no clash (else 409) | the same checks in `booking_api/app.py`; the only place the rule lives |
| The database stores the booking | `INSERT INTO bookings` in `data/monolith.db` | `INSERT INTO bookings` in `data/booking.db` |
| The browser receives a confirmation | in the same response; the confirmation row is written in the same transaction | the booking API calls `POST /events` on 8102, gets the message back, returns it |
| The notification component receives the booking | Not applicable | `receive` in `notification_api/app.py` stores it in `notifications.db` |

Same room and time again: in both variants the conflict is detected by the booking
API (HTTP 409, "Aurora is already booked on 2026-12-01 at 10:00. Please pick another
room or time."). A unique index in the database is the second line of defence.

## Journey map: one booking, layer by layer

| Layer | Monolith | Multi-service |
|---|---|---|
| User action | press **Book** | press **Book** |
| Frontend | `static/app.js` (same file in both) | `frontend/static/app.js`, served by `frontend/server.py` |
| Backend / API | `monolith/app.py` | `booking_api/app.py` |
| Services / modules | functions inside one file | booking API + notification API |
| Storage | one SQLite file | two SQLite files, one per service |
| Analytics / events | none (confirmations table only) | one event type per action: `booking.confirmed`, `booking.cancelled` |
| Monitoring | `/health` on one process | `/health` on three processes; `notification_status` per booking |
| Failure points | the one process | each process, plus the HTTP call between them |

## Risk table

| Risk area | What we observed |
|---|---|
| Reliability | Multi-service: with the notification API down, booking still works (good), but the confirmation is lost for good (bad). Monolith: one process; if it is down, nothing works, but nothing half-works either. |
| Scalability | The fastest-growing part is reading availability (every page load). In the monolith it shares a process with writes; in the multi-service version it is the booking API. SQLite allows one writer at a time, so neither version is ready for many simultaneous users (not load-tested). |
| Performance | Median booking 20.5 ms (monolith) vs 45.2 ms (multi-service, one extra HTTP hop) vs 1,043.6 ms when the notification API is down (1-second timeout). |
| Data quality | Multi-service: the feed can disagree with the bookings (a missed confirmation; a missed cancellation still shows "Confirmed"). Monolith: both are written in one transaction, so they cannot disagree. |
| Privacy / compliance | Names are stored in both databases in the multi-service version (the event carries the name). Deleting a person's data means deleting in two places. |
| AI readiness | The multi-service event stream (`booking.confirmed`, `booking.cancelled`) is a ready-made log of behaviour a future feature (for example "suggest a room") could learn from. The monolith would need such a log added. |

## Comparison table (handout Part 8)

| Question | Monolith | Multi-service |
|---|---|---|
| How many components must run locally? | 1 process (`uvicorn app:app --port 8000`) | 3 processes (ports 8100, 8101, 8102), or `run_all.py` |
| Who owns the booking rule and booking data? | the one app, `monolith/app.py`, file `monolith.db` | the booking API only, file `booking.db`; checked by `test_each_service_owns_its_own_data` |
| How does confirmation happen? | a row in the same database transaction | an HTTP event `POST /events` after the booking is saved |
| What changes to add cancellation notifications? | 2 files: a new route plus a schema change (the confirmations table had to lose its foreign key, or a cancelled booking could not be deleted) and the button | 3 files: a new route that sends a second event type, **2 lines** in the notification API (one message template), and the same button |
| What fails when one component is unavailable? | everything (one component) | notification down: booking works, feed empty, confirmation lost, 1-second wait; booking API down: nothing can be booked; frontend down: no page |
| What logs or metrics would you need first? | request errors (409 count = demand for full rooms), response time | the same, plus: failed notifications (`notification_status = 'failed'`), time of the `/events` call, health of each service |
| What is easier for Claude Code to change safely? | anything touching rules and data together (one file, one transaction, one test run) | the notification wording or channel: it changed with 2 lines and no risk to bookings |

## The three most meaningful risks / open questions

These are also recorded in the [architecture brief](architecture-brief-shopify.md).

1. **Lost side effects.** A confirmation or cancellation sent while the notification
   service is down is never delivered. Open question: retry queue, or a nightly repair
   job that re-sends every booking with `notification_status = 'failed'`?
2. **Waiting on a dead dependency.** The user waits about 1 second for a timeout.
   Open question: should the booking API answer first and notify afterwards (in the
   background)?
3. **Two copies of the truth.** The feed and the bookings can disagree, and personal
   names live in two databases. Open question: who is the source of truth for
   "is this booking still valid", and how is a deletion request handled in both?

## The extension: what it changed (cancel a booking)

| | Monolith | Multi-service |
|---|---|---|
| Files changed | 2 (`app.py` +27 -1, `static/app.js` +21 -1) | 3 (`booking_api/app.py` +23, `notification_api/app.py` +2, `frontend/static/app.js` +21 -1) |
| Schema change | yes: the confirmations table dropped its link to bookings | no |
| New tests | 2 (run in both) | 2 (run in both) + 1 (cancel while notification is down) |
| New failure mode | none | the feed keeps saying "Confirmed" for a cancelled booking |
| Did the trade-off change? | no: still the simplest | sharper: each new action adds one more event that can go missing |

Test result: 20 of 20 tests pass (12 acceptance runs, 3 multi-service checks, 5
extension runs).
