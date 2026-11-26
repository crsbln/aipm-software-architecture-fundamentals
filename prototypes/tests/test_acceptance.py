"""The five shared acceptance criteria from the prototype brief.

Every test runs twice: once against the monolith, once against the
multi-service version. Same product, same contract, same tests.
"""
import httpx

DAY = "2026-12-01"


def book(stack, name="Test User A", room_id=1, day=DAY, start="10:00"):
    return httpx.post(f"{stack.api}/bookings", timeout=5,
                      json={"name": name, "room_id": room_id, "date": day, "start": start})


def test_ac1_browse_rooms_and_slots(stack):
    """AC1: a participant can see available rooms and time slots."""
    page = httpx.get(stack.page)
    assert page.status_code == 200 and "Room booking" in page.text
    rooms = httpx.get(f"{stack.api}/rooms").json()
    assert [r["name"] for r in rooms] == ["Aurora", "Harbor", "Summit"]
    day = httpx.get(f"{stack.api}/availability", params={"date": DAY}).json()
    assert len(day["rooms"]) == 3
    assert all(len(r["slots"]) == 8 and all(s["free"] for s in r["slots"])
               for r in day["rooms"])


def test_ac2_create_booking(stack):
    """AC2: a participant can book with a name, room, date and time."""
    res = book(stack)
    assert res.status_code == 201
    b = res.json()["booking"]
    assert (b["name"], b["room"], b["date"], b["start"]) == ("Test User A", "Aurora", DAY, "10:00")
    day = httpx.get(f"{stack.api}/availability", params={"date": DAY}).json()
    aurora = {s["start"]: s["free"] for s in day["rooms"][0]["slots"]}
    assert aurora["10:00"] is False and aurora["11:00"] is True


def test_ac3_conflict_is_rejected_clearly(stack):
    """AC3: a conflicting booking is rejected with a clear message."""
    assert book(stack).status_code == 201
    clash = book(stack, name="Test User B")
    assert clash.status_code == 409
    assert "already booked" in clash.json()["detail"]
    # Same time, other room: allowed. The rule is room + date + time.
    assert book(stack, name="Test User B", room_id=2).status_code == 201


def test_ac3b_bad_input_is_rejected(stack):
    """Not a conflict, but the same clear-message idea for bad input."""
    assert book(stack, start="08:30").status_code == 422
    assert book(stack, name="").status_code == 422
    assert book(stack, room_id=99).status_code == 404


def test_ac4_booking_survives_refresh_and_restart(stack):
    """AC4: refreshing the browser does not lose a confirmed booking.
    We go further: we also restart the component that owns the data."""
    book(stack)
    refreshed = httpx.get(f"{stack.api}/bookings", params={"date": DAY}).json()
    assert [b["name"] for b in refreshed] == ["Test User A"]
    owner = "monolith" if stack.variant == "monolith" else "booking"
    stack.stop(owner)
    stack.start(owner)
    after = httpx.get(f"{stack.api}/bookings", params={"date": DAY}).json()
    assert [b["name"] for b in after] == ["Test User A"]


def test_ac5_confirmation_after_success(stack):
    """AC5: the application shows a confirmation after a booking."""
    res = book(stack).json()
    msg = res["confirmation"]["message"]
    assert res["confirmation"]["delivered"] is True
    assert msg == f"Confirmed: Aurora on {DAY} at 10:00 for Test User A."
    feed = httpx.get(stack.feed).json()
    assert feed[0]["message"] == msg
