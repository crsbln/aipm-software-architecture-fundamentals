"""Optional extension 1 from the handout: cancel a booking and make the
room available again. Same new acceptance test for both variants."""
import httpx

DAY = "2026-12-01"


def book(stack, name="Test User A", room_id=1, start="10:00"):
    return httpx.post(f"{stack.api}/bookings", timeout=5,
                      json={"name": name, "room_id": room_id, "date": DAY, "start": start})


def aurora_free(stack, start):
    day = httpx.get(f"{stack.api}/availability", params={"date": DAY}).json()
    return {s["start"]: s["free"] for s in day["rooms"][0]["slots"]}[start]


def test_ext_cancel_frees_the_slot(stack):
    """New AC6: a participant can cancel a booking; the slot is free
    again, the cancellation is confirmed, and someone else can book it."""
    booking_id = book(stack).json()["booking"]["id"]
    assert aurora_free(stack, "10:00") is False
    res = httpx.delete(f"{stack.api}/bookings/{booking_id}", timeout=5)
    assert res.status_code == 200
    msg = res.json()["confirmation"]["message"]
    assert msg == f"Cancelled: Aurora on {DAY} at 10:00 for Test User A."
    assert aurora_free(stack, "10:00") is True
    assert httpx.get(f"{stack.api}/bookings", params={"date": DAY}).json() == []
    # The feed keeps both events, newest first.
    feed = [c["message"] for c in httpx.get(stack.feed).json()]
    assert feed[0] == msg and feed[1].startswith("Confirmed: Aurora")
    # The freed slot can be booked again.
    assert book(stack, name="Test User B").status_code == 201


def test_ext_cancel_unknown_booking(stack):
    """Cancelling twice (or a made-up id) gives a clear 404."""
    booking_id = book(stack).json()["booking"]["id"]
    assert httpx.delete(f"{stack.api}/bookings/{booking_id}").status_code == 200
    again = httpx.delete(f"{stack.api}/bookings/{booking_id}")
    assert again.status_code == 404
    assert "does not exist" in again.json()["detail"]


def test_ext_cancel_while_notification_down(multi):
    """Multi-service only: the cancellation still works when the
    notification service is down, but the feed never hears about it."""
    booking_id = book(multi).json()["booking"]["id"]
    multi.stop("notification")
    res = httpx.delete(f"{multi.api}/bookings/{booking_id}", timeout=5)
    assert res.status_code == 200
    assert res.json()["confirmation"]["delivered"] is False
    assert aurora_free(multi, "10:00") is True
    multi.start("notification")
    feed = [c["message"] for c in httpx.get(multi.feed).json()]
    # The feed still shows the booking as confirmed: it is now out of date.
    assert len(feed) == 1 and feed[0].startswith("Confirmed: Aurora")
