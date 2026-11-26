# Presentation Outline (5 slides)

Handout Part 10 and lesson 07. Slide content plus speaker notes. The group
presentation and the peer review of other groups were not possible in this
delegated pass (no group, no live session); the slides are ready to build.

> Who did this: Claude Code did a delegated pass on 2026-11-26. Owner review is pending.

## Slide 1: Product scope and test contract

- Room booking for a shared office: 3 rooms, 8 one-hour slots a day.
- Five acceptance criteria, each an automatic test that runs against both versions:
  see rooms and slots; book; reject a clash clearly; survive a refresh; confirm.
- Left out on purpose: sign-in, calendars, email, payments, cloud deployment.
- Visual: the five criteria as five tick boxes, "x 2 versions = 12/12 pass".

## Slide 2: Monolith prototype

- Component map: Browser -> one app (page + API + rule + confirmations) -> one SQLite file.
- Demo: book Aurora 10:00, try again (red "already booked"), refresh (still there).
- Evidence: 6 acceptance tests pass; the booking survives even a restart.
- Where the rule and data live: `monolith/app.py`, `create_booking`; `data/monolith.db`.

## Slide 3: Multi-service prototype

- Component map: frontend (8100) | booking API (8101, `booking.db`) -> event -> notification API (8102, `notifications.db`).
- Contract: `POST /events` with `{"event": "booking.confirmed", "booking_id", "name", "room", "date", "start"}`.
- Data ownership, tested: `booking.db` has no confirmations, `notifications.db` has no bookings.
- Failure demo: stop the notification API, book Harbor 11:00: yellow warning, feed
  "unavailable", booking still saved, confirmation lost.

## Slide 4: Trade-offs, failure mode and recommendation

| | Monolith | Multi-service |
|---|---|---|
| Processes | 1 | 3 |
| Lines of code | 384 | 520 |
| Median booking | 21 ms | 45 ms (1,044 ms with notification down) |
| Can booking and confirmation disagree? | no | yes |

- Recommendation for the first release: monolith, with notifications as a separate
  module inside it ([ADR 001](adr-001-start-as-monolith.md)).
- First logs and metrics: booking errors, 409 conflicts (room demand), booking time.

## Slide 5: What the comparison taught us

- Claude Code wrote both prototypes and the tests; we verified with 20 automatic tests
  and a browser check, not by trusting the agent.
- Extension (cancel): monolith 2 files and a schema change; multi-service 3 files but only
  2 lines in the notification service, and a new way for the feed to be wrong.
- We would reconsider when: a real notification channel must not block bookings, a
  separate team owns notifications, or failures become measurable.
- Shopify does the same at huge scale: a modular monolith, with services split out only
  where a workload is clearly different.

## Speaker notes

```text
We built one room-booking product twice and ran the same twelve acceptance test runs
against both. The monolith was smaller, faster to start and simpler to reason about,
because booking, rule, data and confirmation live in one application and one
transaction. The multi-service version kept bookings working when notifications were
down, which is real resilience, but the confirmation was then lost and the user waited
a second. For a first release we recommend the monolith with a clean notification
module, and we would extract it once a real channel, a separate owner or measurable
failures justify the extra moving parts.
```

## Evidence quality review (lesson 07)

| Claim type | Our evidence | Strength |
|---|---|---|
| Prototype behaviour | 20 passing tests, browser screenshots | Good |
| Component boundary | file paths, three processes on three ports, the `/events` contract | Good |
| Data ownership | a test that reads both SQLite files' table lists | Good |
| Reliability priority | a tested failure (notification down) with the concrete user impact | Good |
| PM recommendation | tied to measured size, speed and failure behaviour, and to the product stage | Good, but untested with real users and real load |

## Peer review

Not possible: it needs other groups presenting. The checklist from lesson 07 was used
on our own work instead: same product and contract twice (yes), both demos show the
core journey (yes), boundaries and ownership clear (yes), a real failure mode shown
(yes), recommendation matches evidence (yes), generated work tested rather than trusted
(yes, 20 tests).
