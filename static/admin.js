/* CareWell Clinic — Staff Portal Logic */

const els = {
  staffLoginSection: document.getElementById("staffLoginSection"),
  staffAppSection: document.getElementById("staffAppSection"),
  staffLoginForm: document.getElementById("staffLoginForm"),
  staffLoginAlert: document.getElementById("staffLoginAlert"),
  staffLoginEmail: document.getElementById("staffLoginEmail"),
  staffLoginPassword: document.getElementById("staffLoginPassword"),
  staffLogoutBtn: document.getElementById("staffLogoutBtn"),
  tabAppointments: document.getElementById("tabAppointments"),
  tabPatients: document.getElementById("tabPatients"),
  appointmentsPanel: document.getElementById("appointmentsPanel"),
  patientsPanel: document.getElementById("patientsPanel"),
  statToday: document.getElementById("statToday"),
  statTodayDate: document.getElementById("statTodayDate"),
  statOpenSlots: document.getElementById("statOpenSlots"),
  statUpcoming: document.getElementById("statUpcoming"),
  statPatients: document.getElementById("statPatients"),
  adminAlert: document.getElementById("adminAlert"),
  apptSearch: document.getElementById("apptSearch"),
  apptDateFilter: document.getElementById("apptDateFilter"),
  apptDoctorFilter: document.getElementById("apptDoctorFilter"),
  apptStatusFilter: document.getElementById("apptStatusFilter"),
  clearFiltersBtn: document.getElementById("clearFiltersBtn"),
  refreshBtn: document.getElementById("refreshBtn"),
  appointmentsTableBody: document.getElementById("appointmentsTableBody"),
  patientSearch: document.getElementById("patientSearch"),
  refreshPatientsBtn: document.getElementById("refreshPatientsBtn"),
  patientsTableBody: document.getElementById("patientsTableBody"),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function showAlert(msg, type = "error") {
  if (!msg) {
    els.adminAlert.classList.add("hidden");
    return;
  }
  els.adminAlert.className = `alert ${type === "success" ? "alert-success" : "alert-error"}`;
  els.adminAlert.textContent = msg;
  els.adminAlert.classList.remove("hidden");
  setTimeout(() => els.adminAlert.classList.add("hidden"), 4000);
}

function formatDate(iso) {
  if (!iso) return "—";
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

async function loadStats() {
  const res = await fetch("/api/admin/stats");
  if (!res.ok) return;
  const s = await res.json();
  els.statToday.textContent = String(s.today_appointments);
  els.statTodayDate.textContent = formatDate(s.today_date);
  els.statOpenSlots.textContent = String(s.available_slots_today);
  els.statUpcoming.textContent = String(s.upcoming_appointments);
  els.statPatients.textContent = String(s.total_patients);
}

async function loadDoctorOptions() {
  const res = await fetch("/api/doctors");
  if (!res.ok) return;
  const data = await res.json();
  const options = data.doctors
    .map((d) => `<option value="${d.id}">${escapeHtml(d.name)} (${escapeHtml(d.specialty)})</option>`)
    .join("");
  els.apptDoctorFilter.innerHTML = `<option value="">All Doctors</option>${options}`;
}

async function loadAppointments() {
  const params = new URLSearchParams();
  if (els.apptSearch.value.trim()) params.set("search", els.apptSearch.value.trim());
  if (els.apptDateFilter.value) params.set("date", els.apptDateFilter.value);
  if (els.apptDoctorFilter.value) params.set("doctor_id", els.apptDoctorFilter.value);
  if (els.apptStatusFilter.value && els.apptStatusFilter.value !== "all") {
    params.set("status", els.apptStatusFilter.value);
  }

  const res = await fetch(`/api/admin/appointments?${params.toString()}`);
  if (!res.ok) {
    showAlert("Failed to load appointments.");
    return;
  }
  const data = await res.json();
  const rows = data.appointments || [];

  if (!rows.length) {
    els.appointmentsTableBody.innerHTML = `
      <tr><td colspan="7" style="text-align:center;color:var(--text-muted);padding:26px;">No appointments match the current filters.</td></tr>
    `;
    return;
  }

  els.appointmentsTableBody.innerHTML = rows
    .map(
      (a) => `
      <tr>
        <td>
          <div class="mono">${escapeHtml(a.reference_code)}</div>
          <div style="font-size:0.74rem;color:var(--text-subtle);">${escapeHtml(a.created_at)}</div>
        </td>
        <td>
          <div style="font-weight:700;">${escapeHtml(formatDate(a.appointment_date))}</div>
          <div style="font-size:0.82rem;color:var(--primary);font-weight:700;">${escapeHtml(a.slot_label)}</div>
        </td>
        <td>
          <div style="font-weight:700;">${escapeHtml(a.patient.full_name)}</div>
          <div style="font-size:0.8rem;color:var(--text-muted);">${escapeHtml(a.patient.phone)}</div>
          ${a.patient.email ? `<div style="font-size:0.76rem;color:var(--text-subtle);">${escapeHtml(a.patient.email)}</div>` : ""}
        </td>
        <td>
          <div style="font-weight:700;">${escapeHtml(a.doctor.name)}</div>
          <div style="font-size:0.78rem;color:var(--text-muted);">${escapeHtml(a.doctor.specialty)} · ${escapeHtml(a.doctor.room)}</div>
        </td>
        <td>
          <div style="font-weight:600;">${escapeHtml(a.visit_type)}</div>
          <div style="font-size:0.82rem;color:var(--text-muted);max-width:240px;">${escapeHtml(a.reason)}</div>
          ${a.notes ? `<div style="font-size:0.76rem;color:var(--text-subtle);margin-top:2px;">Note: ${escapeHtml(a.notes)}</div>` : ""}
        </td>
        <td>
          <span class="status-badge status-${escapeHtml(a.status)}">${escapeHtml(a.status.replace("_", " "))}</span>
        </td>
        <td>
          <select class="status-select" data-appt-id="${a.id}" aria-label="Update status for ${escapeHtml(a.reference_code)}">
            <option value="confirmed" ${a.status === "confirmed" ? "selected" : ""}>Confirmed</option>
            <option value="checked_in" ${a.status === "checked_in" ? "selected" : ""}>Checked In</option>
            <option value="completed" ${a.status === "completed" ? "selected" : ""}>Completed</option>
            <option value="cancelled" ${a.status === "cancelled" ? "selected" : ""}>Cancelled</option>
          </select>
        </td>
      </tr>
    `
    )
    .join("");

  els.appointmentsTableBody.querySelectorAll(".status-select").forEach((sel) => {
    sel.addEventListener("change", async () => {
      const id = sel.dataset.apptId;
      const status = sel.value;
      try {
        const res = await fetch(`/api/admin/appointments/${id}/status`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Could not update status.");
        showAlert(`Updated ${data.appointment.reference_code} to ${status.replace("_", " ")}.`, "success");
        await Promise.all([loadStats(), loadAppointments(), loadPatients()]);
      } catch (err) {
        showAlert(err.message);
        loadAppointments();
      }
    });
  });
}

async function loadPatients() {
  const params = new URLSearchParams();
  if (els.patientSearch.value.trim()) params.set("search", els.patientSearch.value.trim());

  const res = await fetch(`/api/admin/patients?${params.toString()}`);
  if (!res.ok) {
    showAlert("Failed to load patients.");
    return;
  }
  const data = await res.json();
  const rows = data.patients || [];

  if (!rows.length) {
    els.patientsTableBody.innerHTML = `
      <tr><td colspan="8" style="text-align:center;color:var(--text-muted);padding:26px;">No patients found.</td></tr>
    `;
    return;
  }

  els.patientsTableBody.innerHTML = rows
    .map(
      (p) => `
      <tr>
        <td class="mono">#${p.id}</td>
        <td style="font-weight:700;">${escapeHtml(p.full_name)}</td>
        <td>${escapeHtml(p.phone)}</td>
        <td>${escapeHtml(p.email || "—")}</td>
        <td>${p.age !== null && p.age !== undefined ? `${p.age} yrs` : "—"} · ${escapeHtml(p.gender)}</td>
        <td><strong>${p.active_appointments}</strong> active <span style="color:var(--text-subtle);">/ ${p.total_appointments} total</span></td>
        <td>${escapeHtml(formatDate(p.last_appointment_date))}</td>
        <td style="color:var(--text-muted);font-size:0.8rem;">${escapeHtml(p.created_at)}</td>
      </tr>
    `
    )
    .join("");
}

function switchTab(tab) {
  const showAppts = tab === "appointments";
  els.appointmentsPanel.classList.toggle("hidden", !showAppts);
  els.patientsPanel.classList.toggle("hidden", showAppts);
  els.tabAppointments.classList.toggle("active", showAppts);
  els.tabPatients.classList.toggle("active", !showAppts);
}

// Listeners
els.tabAppointments.addEventListener("click", () => switchTab("appointments"));
els.tabPatients.addEventListener("click", () => {
  switchTab("patients");
  loadPatients();
});

let searchTimer;
els.apptSearch.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadAppointments, 220);
});
els.apptDateFilter.addEventListener("change", loadAppointments);
els.apptDoctorFilter.addEventListener("change", loadAppointments);
els.apptStatusFilter.addEventListener("change", loadAppointments);
els.clearFiltersBtn.addEventListener("click", () => {
  els.apptSearch.value = "";
  els.apptDateFilter.value = "";
  els.apptDoctorFilter.value = "";
  els.apptStatusFilter.value = "all";
  loadAppointments();
});
els.refreshBtn.addEventListener("click", () => Promise.all([loadStats(), loadAppointments()]));

let patientTimer;
els.patientSearch.addEventListener("input", () => {
  clearTimeout(patientTimer);
  patientTimer = setTimeout(loadPatients, 220);
});
els.refreshPatientsBtn.addEventListener("click", loadPatients);

// Boot
function showLoginError(msg) {
  if (!msg) {
    els.staffLoginAlert.classList.add("hidden");
    return;
  }
  els.staffLoginAlert.textContent = msg;
  els.staffLoginAlert.classList.remove("hidden");
}

async function checkStaffSession() {
  const res = await fetch("/api/staff/me", { credentials: "same-origin" });
  if (!res.ok) {
    showLoggedOut();
    return;
  }
  const data = await res.json();
  if (!data.user || data.user.role !== "staff") {
    showLoggedOut("Signed-in account is a doctor. Please sign in with a clinic staff account.");
    return;
  }

  els.staffLoginSection.classList.add("hidden");
  els.staffAppSection.classList.remove("hidden");
  els.tabAppointments.classList.remove("hidden");
  els.tabPatients.classList.remove("hidden");
  els.staffLogoutBtn.classList.remove("hidden");

  Promise.all([loadStats(), loadDoctorOptions(), loadAppointments(), loadPatients()]).catch(() => {
    showAlert("Failed to initialize staff dashboard.");
  });
}

function showLoggedOut(notice = "") {
  els.staffLoginSection.classList.remove("hidden");
  els.staffAppSection.classList.add("hidden");
  els.tabAppointments.classList.add("hidden");
  els.tabPatients.classList.add("hidden");
  els.staffLogoutBtn.classList.add("hidden");
  showLoginError(notice);
}

els.staffLoginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  showLoginError("");
  const res = await fetch("/api/staff/login", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email: els.staffLoginEmail.value.trim(),
      password: els.staffLoginPassword.value,
      role: "staff",
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    showLoginError(data.error || "Invalid staff credentials.");
    return;
  }
  els.staffLoginPassword.value = "";
  checkStaffSession();
});

els.staffLogoutBtn.addEventListener("click", async () => {
  await fetch("/api/staff/logout", { method: "POST", credentials: "same-origin" });
  checkStaffSession();
});

checkStaffSession();
