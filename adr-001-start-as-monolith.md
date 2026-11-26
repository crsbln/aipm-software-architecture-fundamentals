# ADR 001: Start the room-booking product as a monolith

Deliverable 5 of the [session handout](06-session-handout.md), using
[templates/adr-template.md](templates/adr-template.md).

> Who did this: Claude Code did a delegated pass on 2026-11-26. Owner review is
> pending, so the status stays "Proposed".

## Status

Proposed

## Context

We built the same room-booking product twice from one brief
([prototype-brief.md](prototype-brief.md)): a monolith (1 process) and a
multi-service version (frontend, booking API, notification API: 3 processes, each
service with its own SQLite file). Both pass the same five acceptance criteria
(12/12 test runs) and the optional cancel extension (5/5).

What we observed ([architecture-comparison.md](architecture-comparison.md)):

- the multi-service version is about 35 % more code (520 vs 384 non-empty lines),
  needs 3 processes instead of 1, and takes about twice as long per booking
  (45 ms vs 21 ms median, both fast enough for a person);
- when the notification service is down, a booking still works but takes about 1 s,
  and its confirmation is lost for good; a cancellation leaves the feed showing
  "Confirmed";
- in the monolith, booking and confirmation are written in one transaction and can
  never disagree;
- adding notification wording or a new event type is a 2-line change in the
  multi-service version.

The product is at its first release: one office, three rooms, no measured load, no
separate notification team, no real notification channel (email, chat) yet.

## Decision

Release the first version as the **monolith**, with notifications kept as a clearly
separated module inside it (own functions, own table, only fed through one internal
function call with the same fields as the multi-service event). Extract it into its
own service only when one of the triggers below is measured.

## Options Considered

| Option | Pros | Cons |
|---|---|---|
| Monolith (chosen) | 1 process to run and monitor; booking and confirmation always agree; fewest lines; simplest for Claude Code and a small team to change safely | Everything fails together; notification work cannot be released on its own; one SQLite writer limits growth |
| Multi-service | Booking survives a notification outage; notification changes are tiny and isolated; data ownership is explicit and tested | 3 processes; lost confirmations without a retry mechanism; 1 s wait on a dead dependency; personal names stored twice; more tests needed |

## Consequences

- **Positive:** fastest path to a working first release; no consistency gap between
  bookings and confirmations; one health check.
- **Negative:** a bug in notifications can take the whole app down; notification
  changes ship with everything else.
- **Risks:** if notification grows (real email, reminders) inside the monolith without
  discipline, the module boundary erodes (Shopify reports the same risk at scale, see
  [architecture-brief-shopify.md](architecture-brief-shopify.md)).
- **Follow-up work:** keep the confirmation module behind one function; move from SQLite
  to a server database before more than one office uses it; add a basic error log.

## PM Notes

- **User or business impact:** users get a confirmation that always matches the real
  booking; first release ships sooner.
- **Metrics to monitor:** booking errors (500s), conflicts (409 count, a signal of room
  demand), median booking time, and, once a real channel exists, notification failures.
- **Stakeholders to inform:** office manager (owner of the rooms), whoever runs the
  server, a future notification owner.
- **Open questions / triggers to revisit:** extract notifications when (1) a real channel
  such as email is added and its outages must not block bookings, (2) a separate team
  owns notifications, or (3) notification volume or failures become measurable.
  Before extracting, decide how missed events are retried.
