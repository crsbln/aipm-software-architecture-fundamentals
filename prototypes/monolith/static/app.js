// Room booking page. The SAME file runs in both prototypes.
// Only config.js differs: it says where the API and the feed live.
const CFG = window.APP_CONFIG;
const $ = (id) => document.getElementById(id);
// Names come from users: escape them before they go into the page,
// so a name like "<b>x</b>" is shown as text, never run as HTML.
const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

// The chosen day sits in the address (#date=2026-12-01),
// so a browser refresh shows the same day again.
function dayFromUrl() {
  const m = location.hash.match(/date=(\d{4}-\d{2}-\d{2})/);
  return m ? m[1] : new Date().toISOString().slice(0, 10);
}

function show(kind, text) {
  const box = $("message");
  box.className = "message " + kind;
  box.textContent = text;
}

async function getJson(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(res.status);
  return res.json();
}

async function loadRooms() {
  const rooms = await getJson(`${CFG.api}/rooms`);
  $("room").innerHTML = rooms
    .map((r) => `<option value="${r.id}">${esc(r.name)} (${r.capacity} seats)</option>`)
    .join("");
}

async function loadDay() {
  const day = $("day").value;
  const data = await getJson(`${CFG.api}/availability?date=${day}`);
  const slots = data.rooms[0].slots.map((s) => s.start);
  $("start").innerHTML = slots.map((s) => `<option>${s}</option>`).join("");
  $("grid").innerHTML = data.rooms
    .map((room) => {
      const cells = room.slots
        .map((s) => `<button type="button" class="slot ${s.free ? "free" : "taken"}"
          data-room="${room.id}" data-start="${s.start}" ${s.free ? "" : "disabled"}
          >${s.start.slice(0, 2)}</button>`)
        .join("");
      return `<div class="room"><b>${esc(room.name)}</b>${cells}</div>`;
    })
    .join("");
  const list = await getJson(`${CFG.api}/bookings?date=${day}`);
  $("bookings").innerHTML = list.length
    ? list.map((b) => `<li><span class="grow">${b.start} · ${esc(b.room)} · ${esc(b.name)}</span>
        <button type="button" class="cancel" data-id="${b.id}">Cancel</button></li>`).join("")
    : `<li class="empty">No bookings yet.</li>`;
}

async function loadFeed() {
  try {
    const items = await getJson(CFG.feed);
    $("feed").innerHTML = items.length
      ? items.map((c) => `<li>${esc(c.message)}</li>`).join("")
      : `<li class="empty">No confirmations yet.</li>`;
  } catch (err) {
    // Only possible when the feed lives in another component.
    $("feed").innerHTML = `<li class="down">Confirmation feed is unavailable right now.</li>`;
  }
}

async function book(event) {
  event.preventDefault();
  const body = {
    name: $("name").value,
    room_id: Number($("room").value),
    date: $("date").value,
    start: $("start").value,
  };
  const res = await fetch(`${CFG.api}/bookings`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (res.ok) {
    const c = data.confirmation;
    if (c.delivered) show("ok", c.message);
    else show("warn", `${c.message} (The confirmation feed is down: it will not list this booking.)`);
  } else if (res.status === 409) {
    show("bad", data.detail);
  } else {
    show("bad", "Please check the form: " + JSON.stringify(data.detail));
  }
  await loadDay();
  await loadFeed();
}

// Extension: cancel a booking. The slot turns green again.
async function cancel(id) {
  const res = await fetch(`${CFG.api}/bookings/${id}`, { method: "DELETE" });
  const data = await res.json();
  if (res.ok) {
    const c = data.confirmation;
    if (c.delivered) show("ok", c.message);
    else show("warn", `${c.message} (The confirmation feed is down: it will not list this cancellation.)`);
  } else {
    show("bad", data.detail);
  }
  await loadDay();
  await loadFeed();
}

function setDay(day) {
  $("day").value = day;
  $("date").value = day;
  location.hash = `date=${day}`;
}

async function start() {
  $("variant").textContent = CFG.variant;
  setDay(dayFromUrl());
  await loadRooms();
  await loadDay();
  await loadFeed();
  $("day").addEventListener("change", async () => { setDay($("day").value); await loadDay(); });
  $("form").addEventListener("submit", book);
  $("bookings").addEventListener("click", (e) => {
    const b = e.target.closest("button.cancel");
    if (b) cancel(b.dataset.id);
  });
  $("grid").addEventListener("click", (e) => {
    const b = e.target.closest(".slot.free");
    if (!b) return;
    $("room").value = b.dataset.room;
    $("start").value = b.dataset.start;
    $("date").value = $("day").value;
    $("name").focus();
  });
}

start();
