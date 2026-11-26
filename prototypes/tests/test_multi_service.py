"""Extra tests that only make sense for the multi-service version:
the failure case from the handout, and the data-ownership boundary."""
import sqlite3

import httpx

DAY = "2026-12-01"


def book(stack, name="Test User A", room_id=1, start="10:00"):
    return httpx.post(f"{stack.api}/bookings", timeout=5,
                      json={"name": name, "room_id": room_id, "date": DAY, "start": start})


def test_notification_down_booking_still_works(multi):
    """Handout Part 7: what does the user experience when the
    notification component is unavailable?"""
    multi.stop("notification")
    res = book(multi)
    # The booking itself succeeds: the booking API owns it.
    assert res.status_code == 201
    conf = res.json()["confirmation"]
    assert conf["delivered"] is False
    assert conf["message"].startswith("Booked: Aurora")
    # The gap is recorded, so it can be found and repaired later.
    rows = httpx.get(f"{multi.api}/bookings", params={"date": DAY}).json()
    assert rows[0]["notification_status"] == "failed"
    # The feed cannot be read at all while its service is down.
    try:
        httpx.get(multi.feed, timeout=1)
        reachable = True
    except httpx.HTTPError:
        reachable = False
    assert reachable is False
    # Back up: new bookings are confirmed again, the missed one stays missing.
    multi.start("notification")
    assert book(multi, start="11:00").json()["confirmation"]["delivered"] is True
    feed = httpx.get(multi.feed).json()
    assert [c["booking_id"] for c in feed] == [2]


def test_each_service_owns_its_own_data(multi):
    """The notification service has no booking table, and the booking
    service has no confirmation table: data ownership is real."""
    book(multi)

    def tables(file):
        with sqlite3.connect(multi.data_dir / file) as con:
            return {r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
                " AND name NOT LIKE 'sqlite_%'")}

    assert tables("booking.db") == {"rooms", "bookings"}
    assert tables("notifications.db") == {"confirmations"}


def test_duplicate_event_is_stored_once(multi):
    """If the booking API retries the same event, the feed shows it once."""
    event = {"event": "booking.confirmed", "booking_id": 7, "name": "Test User A",
             "room": "Aurora", "date": DAY, "start": "10:00"}
    notify = multi.feed.rsplit("/", 1)[0]
    first = httpx.post(f"{notify}/events", json=event).json()
    second = httpx.post(f"{notify}/events", json=event).json()
    assert first["id"] == second["id"]
    assert len(httpx.get(multi.feed).json()) == 1
