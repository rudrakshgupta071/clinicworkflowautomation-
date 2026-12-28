/* CareWell Clinic — Live Queue Announcer & Check-In Desk */

const els = {
  queueDoctorFilter: document.getElementById("queueDoctorFilter"),
  voiceToggleBtn: document.getElementById("voiceToggleBtn"),
  liveClock: document.getElementById("liveClock"),
  calledList: document.getElementById("calledList"),
  servingList: document.getElementById("servingList"),
  waitingCountBadge: document.getElementById("waitingCountBadge"),
  completedCountLabel: document.getElementById("completedCountLabel"),
  waitingTableBody: document.getElementById("waitingTableBody"),
  checkinTableBody: document.getElementById("checkinTableBody"),
  refreshQueueBtn: document.getElementById("refreshQueueBtn"),
};

let voiceEnabled = false;
const announcedTokens = new Set();

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function updateClock() {
  els.liveClock.textContent = new Date().toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function announceToken(item) {
  if (!voiceEnabled || !("speechSynthesis" in window)) return;
  const text = `Token ${item.token_label}, ${item.display_name}, please proceed to ${item.doctor_room} for ${item.doctor_name}.`;
  const utter = new SpeechSynthesisUtterance(text);
  utter.rate = 0.95;
  window.speechSynthesis.speak(utter);
}

async function loadDoctors() {
  const res = await fetch("/api/doctors");
  if (!res.ok) return;
  const data = await res.json();
  els.queueDoctorFilter.innerHTML =
    `<option value="">All Doctors</option>` +
    data.doctors
      .map((d) => `<option value="${d.id}">${escapeHtml(d.name)} (${escapeHtml(d.specialty)})</option>`)
      .join("");
}

async function updateStatus(queueId, status) {
  await fetch(`/api/queue/${queueId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });
  await refreshAll();
}

async function loadQueue() {
  const params = new URLSearchParams();
  if (els.queueDoctorFilter.value) params.set("doctor_id", els.queueDoctorFilter.value);

  const res = await fetch(`/api/queue/active?${params.toString()}`);
  if (!res.ok) return;
  const data = await res.json();

  // Called Next
  if (!data.called_next.length) {
    els.calledList.innerHTML = `<div style="opacity:0.8;font-size:0.92rem;padding:12px 0;">No token currently being called.</div>`;
  } else {
    els.calledList.innerHTML = data.called_next
      .map((item) => {
        if (!announcedTokens.has(item.id + ":" + item.called_at)) {
          announcedTokens.add(item.id + ":" + item.called_at);
          announceToken(item);
        }
        return `
          <div class="token-card">
            <div>
              <div class="token-num">${escapeHtml(item.token_label)}</div>
              <div style="font-weight:700;font-size:1rem;margin-top:2px;">${escapeHtml(item.display_name)}</div>
              <div style="font-size:0.8rem;opacity:0.88;">${escapeHtml(item.doctor_name)}</div>
            </div>
            <div style="display:flex;flex-direction:column;align-items:flex-end;gap:8px;">
              <span class="token-room">${escapeHtml(item.doctor_room)}</span>
              <button type="button" class="btn btn-secondary btn-sm" data-q-id="${item.id}" data-q-next="in_consultation">Start Consult</button>
            </div>
          </div>
        `;
      })
      .join("");
  }

  // Now Serving
  if (!data.now_serving.length) {
    els.servingList.innerHTML = `<div style="color:var(--text-muted);font-size:0.92rem;padding:12px 0;">No active consultation in progress.</div>`;
  } else {
    els.servingList.innerHTML = data.now_serving
      .map(
        (item) => `
        <div class="token-card">
          <div>
            <div class="token-num" style="color:var(--primary);">${escapeHtml(item.token_label)}</div>
            <div style="font-weight:700;font-size:1rem;margin-top:2px;">${escapeHtml(item.display_name)}</div>
            <div style="font-size:0.8rem;color:var(--text-muted);">${escapeHtml(item.doctor_name)} · ${escapeHtml(item.doctor_room)}</div>
          </div>
          <button type="button" class="btn btn-primary btn-sm" data-q-id="${item.id}" data-q-next="completed">Complete</button>
        </div>
      `
      )
      .join("");
  }

  // Waiting List
  els.waitingCountBadge.textContent = `${data.counts.waiting} waiting`;
  els.waitingCountBadge.classList.toggle("none", data.counts.waiting === 0);
  els.completedCountLabel.textContent = `${data.counts.completed} completed today`;

  if (!data.waiting.length) {
    els.waitingTableBody.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--text-muted);padding:24px;">Waiting queue is empty.</td></tr>`;
  } else {
    els.waitingTableBody.innerHTML = data.waiting
      .map(
        (item) => `
        <tr>
          <td><span class="mono" style="font-size:1rem;">${escapeHtml(item.token_label)}</span></td>
          <td style="font-weight:700;">${escapeHtml(item.display_name)}</td>
          <td>${escapeHtml(item.doctor_name)} · <span style="color:var(--text-muted);">${escapeHtml(item.doctor_room)}</span></td>
          <td>${escapeHtml(item.slot_time)}</td>
          <td>~${item.estimated_wait_minutes} min</td>
          <td>
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              <button type="button" class="btn btn-primary btn-sm" data-q-id="${item.id}" data-q-next="called">Call Next</button>
              <button type="button" class="btn btn-secondary btn-sm" data-q-id="${item.id}" data-q-next="skipped">Skip</button>
            </div>
          </td>
        </tr>
      `
      )
      .join("");
  }

  document.querySelectorAll("[data-q-id]").forEach((btn) => {
    btn.addEventListener("click", () => updateStatus(btn.dataset.qId, btn.dataset.qNext));
  });
}

async function loadConfirmedForCheckin() {
  const today = new Date().toISOString().slice(0, 10);
  const res = await fetch(`/api/admin/appointments?date=${today}&status=confirmed`, { credentials: "same-origin" });
  if (res.status === 401 || res.status === 403) {
    els.checkinTableBody.innerHTML = `<tr><td colspan="5" style="text-align:center;color:var(--text-muted);padding:20px;">Sign in at <a href="/admin" style="color:var(--primary);font-weight:700;">Staff Portal</a> to check in patients from this desk.</td></tr>`;
    return;
  }
  if (!res.ok) return;
  const data = await res.json();
  const rows = data.appointments || [];

  if (!rows.length) {
    els.checkinTableBody.innerHTML = `<tr><td colspan="5" style="text-align:center;color:var(--text-muted);padding:20px;">No remaining confirmed appointments waiting to check in today.</td></tr>`;
    return;
  }

  els.checkinTableBody.innerHTML = rows
    .map(
      (a) => `
      <tr>
        <td class="mono">${escapeHtml(a.reference_code)}</td>
        <td><strong>${escapeHtml(a.slot_label)}</strong></td>
        <td>${escapeHtml(a.patient.full_name)}</td>
        <td>${escapeHtml(a.doctor.name)} (${escapeHtml(a.doctor.room)})</td>
        <td><button type="button" class="btn btn-primary btn-sm" data-checkin-id="${a.id}">Check In &amp; Assign Token</button></td>
      </tr>
    `
    )
    .join("");

  els.checkinTableBody.querySelectorAll("[data-checkin-id]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      await fetch("/api/queue/check-in", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ appointment_id: Number(btn.dataset.checkinId) }),
      });
      await refreshAll();
    });
  });
}

async function refreshAll() {
  await Promise.all([loadQueue(), loadConfirmedForCheckin()]);
}

els.voiceToggleBtn.addEventListener("click", () => {
  voiceEnabled = !voiceEnabled;
  els.voiceToggleBtn.textContent = voiceEnabled ? "🔊 Voice Alerts: On" : "🔊 Voice Alerts: Off";
});
els.queueDoctorFilter.addEventListener("change", loadQueue);
els.refreshQueueBtn.addEventListener("click", refreshAll);

updateClock();
setInterval(updateClock, 1000);
loadDoctors().then(refreshAll);
setInterval(refreshAll, 4000);
