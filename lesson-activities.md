# Lesson Activities and Checks

The small activities and "Check your understanding" questions of lessons 01 to 07.
The big deliverables have their own files (see "My work" in the [README](README.md)).

> Who did this: Claude Code did a delegated pass on 2026-11-26. Owner review is pending.

## 01: Map a simple feature

Free choice of feature, so we use the owner's own data product **Kickstarter Launch
Check** (estimates a campaign's chance of being funded before launch; model trained on
372,293 campaigns, 36 % funded, ROC-AUC 0.754 vs 0.637 for a simple goal rule).
**Important:** only the model exists today, not an app. This map is a *design proposal*
for how the feature could work, not a description of a running system.

Feature: *a creator enters a planned campaign and sees its chance of being funded.*

1. **User action that starts the flow:** the creator fills in category, funding goal,
   campaign length and launch month, and presses "Check my launch".
2. **Frontend component:** a web form that collects those fields and shows the result
   as a percentage with a short "what drives it" note.
3. **Backend component:** a prediction API that checks the inputs (for example goal > 0)
   and runs the trained gradient-boosting model.
4. **Where the data is stored:** the model file is stored with the API; each check
   (inputs + estimate, no name or email) is stored in a small database for monitoring.
5. **Logs, metrics, alerts:** number of checks per day, share of failed requests,
   response time, and the spread of estimates over time (if all estimates drift, the
   inputs have changed); an alert if errors pass 1 %.
6. **PM concern:** **user trust.** The data ends in January 2018, so the estimate may be
   out of date, and a low score can discourage a creator. The page must say what the
   number is based on. Also **privacy**: store no personal data with the checks.

**Check (01):** what matters more for an AI PM, the exact framework or how architecture
choices affect delivery, data and risk? *The consequences.* A framework name is one piece
of evidence; decisions depend on dependencies, release speed, reliability, cost, data
quality and user impact. Our own prototypes show it: the same stack (FastAPI, SQLite)
gave two very different failure behaviours.

## 02: Reverse-engineer a public architecture

Done for Shopify in [architecture-brief-shopify.md](architecture-brief-shopify.md)
(7 sources, evidence matrix with Known / Likely / Possible / Unknown, AI challenge).

**Check (02):** why separate known facts from inferences? *Public research is incomplete.*
Labels keep the brief honest and reviewable. Our own case proves it: the AI challenger
called Google Cloud and Kubernetes "Known" without a source; the only source for them is
from 2018.

## 03: First prototype review (monolith)

| Review question | Our notes |
|---|---|
| Does the browser flow work from start to finish? | Yes: pick day, click a green slot, enter a name, Book, see the green confirmation (checked in headless Chrome and by `test_ac1` to `test_ac5`). |
| Is booking data still present after refresh? | Yes, and after a restart of the app (`test_ac4`). It lives in `data/monolith.db`. |
| Is a conflict handled clearly? | Yes: HTTP 409 and the message "Aurora is already booked on 2026-12-01 at 10:00. Please pick another room or time." |
| Which component owns the booking rule? | `create_booking` in `prototypes/monolith/app.py`, backed by a unique index in the database. |
| What would break first with ten times more traffic? | Not load-tested. Most likely SQLite, which lets only one writer at a time; then the single process. |

**Check (03):** what changes when Claude Code writes most of the prototype? *The PM moves
from producing lines to defining the outcome, setting limits, verifying and deciding.*
Accountability stays. In this repo the verification is 20 automatic tests plus a browser
check.

## 04: Review the build plan

| Question | Notes |
|---|---|
| Can we point to a frontend, API and database? | Yes: `static/` (page), `app.py` (API), `data/*.db` (SQLite) in each variant. |
| Does the plan implement all five acceptance criteria? | Yes, one test per criterion (`tests/test_acceptance.py`). |
| Does it avoid the deliberately excluded features? | Yes: no sign-in, calendar, email, payments or cloud. |
| Can we run it locally without cloud accounts? | Yes: `uv sync`, then one command per variant (`prototypes/README.md`). |
| Does it explain where the conflict rule is enforced? | Yes: in the (booking) API, with a unique database index as a safety net. |
| Does it explain what data persists after refresh? | Yes: rooms and bookings in SQLite; the chosen day is kept in the address (`#date=`). |

**Check (04):** why use the same brief for both prototypes? *Otherwise we compare two
products, not two architectures.* With one brief and one test file, every difference we
measured (processes, speed, failure behaviour) comes from the architecture.

## 05: Trace one booking

Done in [architecture-comparison.md](architecture-comparison.md), section "Trace one booking".

**Check (05):** why does the browser use an API instead of writing to the database? *The
API is the one controlled place for rules*, such as rejecting a double booking. It checks
inputs, decides what may be read or written and returns a clear answer. The page can
change without getting direct control over stored data.

## 06: Session handout

All five deliverables, the comparison, the optional extension and the presentation outline:
see "My work" in the [README](README.md).

## 07: Final review

Evidence quality review and peer review: in
[presentation-outline.md](presentation-outline.md).

**Check (07):** strongest sign that a group used AI well? *A trail of judgment*: a bounded
brief, identical acceptance tests, observed behaviour, a defensible recommendation, and
proof the generated work was tested rather than trusted.
