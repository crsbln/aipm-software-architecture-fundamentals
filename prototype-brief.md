# Prototype Brief: Room Booking

Deliverable 2 of the [session handout](06-session-handout.md), using
[templates/prototype-brief.md](templates/prototype-brief.md). One brief, used
unchanged for both variants. The code is in [prototypes/](prototypes/).

> Who did this: Claude Code did a delegated pass on 2026-11-26 (brief, both
> prototypes, tests). Owner review is pending. All numbers come from the test
> run and a measurement script on one Windows 11 PC on 2026-11-26.

## Product

- **Product name:** Room booking (shared office)
- **Target user:** a person in a shared office who needs a meeting room for an hour.
- **Problem to solve:** two people turn up for the same room at the same time because
  nobody can see who booked what.
- **Success moment:** the person sees "Confirmed: Aurora on 2026-12-01 at 10:00 for ..."
  and the slot turns grey for everybody else.

## Core User Journey

1. Pick a day and see three rooms (Aurora 4 seats, Harbor 8, Summit 12) with eight
   one-hour slots each (09:00 to 16:00); free slots are green.
2. Enter a name, pick room, date and time (or click a green slot), press **Book**.
3. See a confirmation; the slot turns grey; the booking appears in the day's list and
   in the confirmation feed.
4. Someone else tries the same room and time and gets a clear "already booked" message.
5. Refresh the browser: the booking is still there.

## Required Capabilities

- A browser-based interface: plain HTML, CSS and JavaScript (`static/` folders).
- A backend API: FastAPI (`app.py` files), with automatic docs at `/docs`.
- Persistent storage for bookings: SQLite via Python's `sqlite3` (a local `.db` file).
- A visible confirmation after a successful booking (message box + confirmation feed).

## Acceptance Criteria

The five criteria from the template, each turned into an automatic test in
[prototypes/tests/test_acceptance.py](prototypes/tests/test_acceptance.py). Every
test runs twice: once against each variant.

| # | Criterion | Test | Monolith | Multi-service |
|---|---|---|---|---|
| AC1 | A participant can see available rooms and time slots | `test_ac1_browse_rooms_and_slots` | pass | pass |
| AC2 | A participant can create a booking with a name, room, date and time | `test_ac2_create_booking` | pass | pass |
| AC3 | A conflicting booking is rejected with a clear message | `test_ac3_conflict_is_rejected_clearly` (+ `test_ac3b_bad_input_is_rejected`) | pass | pass |
| AC4 | Refreshing the browser does not lose a confirmed booking | `test_ac4_booking_survives_refresh_and_restart` (also restarts the data owner) | pass | pass |
| AC5 | The application shows a confirmation after a successful booking | `test_ac5_confirmation_after_success` | pass | pass |

Result: **12 of 12** acceptance test runs pass (6 tests x 2 variants). Screens were
also checked in a real (headless) Chrome browser: booking, conflict message, refresh,
cancel, and the "notification down" warning.

## Constraints

- Only the core journey (plus one optional extension, see below). No sign-in,
  payments, calendars, email delivery or deployment.
- Local test data only ("Test User A", "Test User B"); no personal data.
- Run and test instructions: [prototypes/README.md](prototypes/README.md).
- Nothing committed or pushed by the agent before the work was reviewed against the
  tests (in this delegated pass, the owner's approval step is replaced by the tests;
  owner review is pending).

## Architecture Variant

### Variant A: Monolith

- **Variant:** Monolith. One process (`prototypes/monolith/app.py`) serves the page,
  answers the API, checks the booking rule, stores everything in one SQLite file
  (`data/monolith.db`: rooms, bookings, confirmations) and writes the confirmation in
  the same database transaction as the booking.
- **Why this variant is being tested:** it is the simplest thing that can work; the
  handout and lesson 05 call it "often a sensible first architecture".
- **Expected trade-off:** fast to build, run and change; everything fails together.

### Variant B: Multi-service

- **Variant:** Multi-service. Three processes:
  `frontend/server.py` (port 8100, page only, no data),
  `booking_api/app.py` (port 8101, owns rooms, bookings and the booking rule, file
  `booking.db`), `notification_api/app.py` (port 8102, owns the confirmation feed,
  file `notifications.db`). The booking API sends one HTTP event
  (`POST /events`, `{"event": "booking.confirmed", ...}`) after a booking is saved.
  The notification API never touches `booking.db`.
- **Why this variant is being tested:** to see what an explicit boundary and data
  ownership cost and buy, on the same product.
- **Expected trade-off:** clearer ownership and independent change of notifications;
  more to run, a network contract, and a new failure mode.

## Evidence From Testing

- **What worked:** all five criteria in both variants (12/12 runs). Bookings survive a
  refresh and even a restart of the data-owning process. The database itself refuses a
  double booking (a unique index on room + date + time), as a safety net behind the
  API's own check.
- **What failed or was unclear:**
  - In the multi-service version, when the notification API is down, a booking still
    succeeds (the booking API owns it), the user sees a yellow warning, but that
    booking **never** reaches the confirmation feed, not even after the service is back
    (`test_notification_down_booking_still_works`). The gap is only recorded as
    `notification_status = 'failed'` on the booking.
  - That booking took a median of **1,044 ms** instead of **45 ms**, because the booking
    API waits for its 1-second timeout.
- **What changed between variants:**

| Measure (2026-11-26, one PC) | Monolith | Multi-service |
|---|---|---|
| Processes to run | 1 | 3 |
| Code files / non-empty lines | 5 / 384 | 7 / 520 |
| Time until everything answers | 1.95 s | 5.38 s (sum of three starts) |
| Median booking request | 20.5 ms | 45.2 ms |
| Median booking, notification down | not possible | 1,043.6 ms |
| Extra tests needed | 0 | 3 (failure case, data ownership, repeated event) |

## Optional extension: cancel a booking

Handout extension 1, added to **both** variants after the base criteria passed.

- **User behaviour:** a **Cancel** button next to each booking; the slot turns green
  again and a "Cancelled: ..." message appears in the feed.
- **New acceptance test (AC6):** cancel a booking: the slot is free again, the
  cancellation is confirmed, and someone else can book it
  ([test_extension_cancel.py](prototypes/tests/test_extension_cancel.py)); cancelling
  twice gives a clear 404.
- **Result:** 5 of 5 new test runs pass (2 tests x 2 variants + 1 multi-service-only).
  All 20 tests of the repo pass together.
- **What it changed:** see the extension section of
  [architecture-comparison.md](architecture-comparison.md).
