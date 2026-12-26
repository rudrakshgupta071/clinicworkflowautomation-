/* CareWell Clinic — Patient Portal Dashboard */

const els = {
  authSection: document.getElementById("authSection"),
  dashboardSection: document.getElementById("dashboardSection"),
  logoutBtn: document.getElementById("logoutBtn"),
  tabSignIn: document.getElementById("tabSignIn"),
  tabRegister: document.getElementById("tabRegister"),
  loginForm: document.getElementById("loginForm"),
  registerForm: document.getElementById("registerForm"),
  authAlert: document.getElementById("authAlert"),
  loginEmail: document.getElementById("loginEmail"),
  loginPassword: document.getElementById("loginPassword"),
  regName: document.getElementById("regName"),
  regPhone: document.getElementById("regPhone"),
  regEmail: document.getElementById("regEmail"),
  regPassword: document.getElementById("regPassword"),
  welcomeName: document.getElementById("welcomeName"),
  patientMeta: document.getElementById("patientMeta"),
  kpiUpcoming: document.getElementById("kpiUpcoming"),
  kpiTotalAppts: document.getElementById("kpiTotalAppts"),
  kpiPrescriptions: document.getElementById("kpiPrescriptions"),
  kpiNextDate: document.getElementById("kpiNextDate"),
  kpiNextSub: document.getElementById("kpiNextSub"),
  nextVisitSpotlight: document.getElementById("nextVisitSpotlight"),
  viewApptsTab: document.getElementById("viewApptsTab"),
  viewRxTab: document.getElementById("viewRxTab"),
  apptsPanel: document.getElementById("apptsPanel"),
  rxPanel: document.getElementById("rxPanel"),
  portalApptsBody: document.getElementById("portalApptsBody"),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatDate(iso) {
  if (!iso) return "—";
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function showAuthError(msg) {
  if (!msg) {
    els.authAlert.classList.add("hidden");
    return;
  }
  els.authAlert.textContent = msg;
  els.authAlert.classList.remove("hidden");
}

function switchAuthTab(mode) {
  const isLogin = mode === "login";
  els.tabSignIn.classList.toggle("active", isLogin);
  els.tabRegister.classList.toggle("active", !isLogin);
  els.loginForm.classList.toggle("hidden", !isLogin);
  els.registerForm.classList.toggle("hidden", isLogin);
  showAuthError("");
}

function switchPortalTab(tab) {
  const showAppts = tab === "appts";
  els.viewApptsTab.classList.toggle("active", showAppts);
  els.viewRxTab.classList.toggle("active", !showAppts);
  els.apptsPanel.classList.toggle("hidden", !showAppts);
  els.rxPanel.classList.toggle("hidden", showAppts);
}

function renderDashboard(data) {
  const p = data.patient;
  const appts = data.appointments || [];
  const rxs = data.prescriptions || [];
  const nextVisit = data.next_visit || {};
  const upcomingAppt = nextVisit.upcoming_appointment;
  const followUpDate = nextVisit.recommended_follow_up_date;

  els.welcomeName.textContent = `Welcome, ${p.full_name}`;
  els.patientMeta.textContent = `${p.phone}${p.email ? " · " + p.email : ""}${p.age ? " · " + p.age + " yrs" : ""}`;

  const upcomingCount = appts.filter(
    (a) => a.status === "confirmed" || a.status === "checked_in"
  ).length;
  els.kpiUpcoming.textContent = String(upcomingCount);
  els.kpiTotalAppts.textContent = String(appts.length);
  els.kpiPrescriptions.textContent = String(rxs.length);

  if (upcomingAppt) {
    els.kpiNextDate.textContent = formatDate(upcomingAppt.appointment_date);
    els.kpiNextSub.textContent = `${upcomingAppt.slot_label} · ${upcomingAppt.doctor.name}`;
  } else if (followUpDate) {
    els.kpiNextDate.textContent = formatDate(followUpDate);
    els.kpiNextSub.textContent = "Recommended doctor follow-up";
  } else {
    els.kpiNextDate.textContent = "None";
    els.kpiNextSub.textContent = "Book anytime online";
  }

  // Spotlight
  if (upcomingAppt) {
    els.nextVisitSpotlight.innerHTML = `
      <div>
        <div style="font-size:0.75rem;font-weight:800;text-transform:uppercase;letter-spacing:0.05em;color:var(--primary);margin-bottom:4px;">
          Next Scheduled Visit
        </div>
        <div style="font-size:1.12rem;font-weight:800;color:var(--text);">
          ${escapeHtml(formatDate(upcomingAppt.appointment_date))} at ${escapeHtml(upcomingAppt.slot_label)}
        </div>
        <div style="font-size:0.88rem;color:var(--text-muted);margin-top:2px;">
          ${escapeHtml(upcomingAppt.doctor.name)} (${escapeHtml(upcomingAppt.doctor.specialty)}) · ${escapeHtml(upcomingAppt.doctor.room)} · Ref <span class="mono">${escapeHtml(upcomingAppt.reference_code)}</span>
        </div>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <a href="/queue" class="btn btn-secondary btn-sm">View Waiting Queue</a>
        <a href="/api/appointments/${encodeURIComponent(upcomingAppt.reference_code)}/ics?contact=${encodeURIComponent(p.phone || p.email)}" class="btn btn-primary btn-sm">Add to Calendar</a>
      </div>
    `;
  } else if (followUpDate) {
    els.nextVisitSpotlight.innerHTML = `
      <div>
        <div style="font-size:0.75rem;font-weight:800;text-transform:uppercase;letter-spacing:0.05em;color:var(--primary);margin-bottom:4px;">
          Recommended Follow-Up Date
        </div>
        <div style="font-size:1.12rem;font-weight:800;color:var(--text);">${escapeHtml(formatDate(followUpDate))}</div>
        <div style="font-size:0.88rem;color:var(--text-muted);margin-top:2px;">
          Your doctor suggested a follow-up visit on or around this date.
        </div>
      </div>
      <a href="/#book" class="btn btn-primary btn-sm">Book Follow-Up Slot →</a>
    `;
  } else {
    els.nextVisitSpotlight.innerHTML = `
      <div>
        <div style="font-size:1rem;font-weight:800;color:var(--text);">No upcoming visit scheduled</div>
        <div style="font-size:0.86rem;color:var(--text-muted);">Need a checkup? Pick an open slot online in under a minute.</div>
      </div>
      <a href="/#book" class="btn btn-primary btn-sm">Book Appointment →</a>
    `;
  }

  // Appointments Table
  if (!appts.length) {
    els.portalApptsBody.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--text-muted);padding:26px;">No appointments found for your account yet.</td></tr>`;
  } else {
    els.portalApptsBody.innerHTML = appts
      .map((a) => {
        const contact = p.phone || p.email;
        const icsUrl = `/api/appointments/${encodeURIComponent(a.reference_code)}/ics?contact=${encodeURIComponent(contact)}`;
        const canCancel = a.status === "confirmed";
        return `
          <tr>
            <td class="mono">${escapeHtml(a.reference_code)}</td>
            <td>
              <div style="font-weight:700;">${escapeHtml(formatDate(a.appointment_date))}</div>
              <div style="font-size:0.82rem;color:var(--primary);font-weight:700;">${escapeHtml(a.slot_label)}</div>
            </td>
            <td>
              <div style="font-weight:700;">${escapeHtml(a.doctor.name)}</div>
              <div style="font-size:0.78rem;color:var(--text-muted);">${escapeHtml(a.doctor.specialty)} · ${escapeHtml(a.doctor.room)}</div>
            </td>
            <td>
              <div style="font-weight:600;">${escapeHtml(a.visit_type)}</div>
              <div style="font-size:0.82rem;color:var(--text-muted);">${escapeHtml(a.reason)}</div>
            </td>
            <td><span class="status-badge status-${escapeHtml(a.status)}">${escapeHtml(a.status.replace("_", " "))}</span></td>
            <td>
              <div style="display:flex;gap:6px;flex-wrap:wrap;">
                <a href="${icsUrl}" class="btn btn-secondary btn-sm">.ics</a>
                ${canCancel ? `<button type="button" class="btn btn-danger btn-sm" data-cancel-ref="${escapeHtml(a.reference_code)}">Cancel</button>` : ""}
              </div>
            </td>
          </tr>
        `;
      })
      .join("");

    els.portalApptsBody.querySelectorAll("[data-cancel-ref]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("Cancel this appointment?")) return;
        const res = await fetch("/api/appointments/cancel", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            reference_code: btn.dataset.cancelRef,
            contact: p.phone || p.email,
          }),
        });
        if (res.ok) loadPortal();
      });
    });
  }

  // Prescriptions
  if (!rxs.length) {
    els.rxPanel.innerHTML = `<div class="card"><div class="empty-state">No prescriptions have been issued to your account yet.</div></div>`;
  } else {
    els.rxPanel.innerHTML = rxs
      .map((rx) => {
        const meds = rx.medications || [];
        const medsRows = meds.length
          ? meds
              .map(
                (m) => `
              <tr>
                <td><strong>${escapeHtml(m.name || "")}</strong></td>
                <td>${escapeHtml(m.dosage || "—")}</td>
                <td>${escapeHtml(m.frequency || "—")}</td>
                <td>${escapeHtml(m.duration || "—")}</td>
              </tr>
            `
              )
              .join("")
          : `<tr><td colspan="4" style="color:var(--text-muted);">No medications listed.</td></tr>`;

        return `
          <article class="rx-card">
            <div class="rx-head">
              <div>
                <div style="font-size:1.04rem;font-weight:800;">${escapeHtml(rx.diagnosis)}</div>
                <div style="font-size:0.84rem;color:var(--text-muted);">
                  Prescribed by <strong>${escapeHtml(rx.doctor_name)}</strong> (${escapeHtml(rx.doctor_specialty)}) · ${escapeHtml(rx.created_at)}
                </div>
              </div>
              <div style="display:flex;gap:8px;align-items:center;">
                ${rx.next_visit_date ? `<span class="status-badge status-confirmed">Next Visit: ${escapeHtml(formatDate(rx.next_visit_date))}</span>` : ""}
                <button type="button" class="btn btn-secondary btn-sm" onclick="window.print()">Print</button>
              </div>
            </div>
            <div class="table-scroll">
              <table class="med-table">
                <thead>
                  <tr><th>Medication</th><th>Dosage</th><th>Frequency</th><th>Duration</th></tr>
                </thead>
                <tbody>${medsRows}</tbody>
              </table>
            </div>
            ${rx.instructions ? `<div style="font-size:0.86rem;color:var(--text);background:var(--surface-alt);padding:10px 12px;border-radius:10px;border:1px solid var(--border);"><strong>Instructions:</strong> ${escapeHtml(rx.instructions)}</div>` : ""}
          </article>
        `;
      })
      .join("");
  }
}

async function loadPortal() {
  const res = await fetch("/api/patient/me", { credentials: "same-origin" });
  if (res.status === 401) {
    els.authSection.classList.remove("hidden");
    els.dashboardSection.classList.add("hidden");
    els.logoutBtn.classList.add("hidden");
    return false;
  }
  const data = await res.json();
  if (!res.ok) return false;

  els.authSection.classList.add("hidden");
  els.dashboardSection.classList.remove("hidden");
  els.logoutBtn.classList.remove("hidden");
  renderDashboard(data);
  return true;
}

// Listeners
els.tabSignIn.addEventListener("click", () => switchAuthTab("login"));
els.tabRegister.addEventListener("click", () => switchAuthTab("register"));
els.viewApptsTab.addEventListener("click", () => switchPortalTab("appts"));
els.viewRxTab.addEventListener("click", () => switchPortalTab("rx"));

els.loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  showAuthError("");
  const res = await fetch("/api/patient/login", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email: els.loginEmail.value.trim(),
      password: els.loginPassword.value,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    showAuthError(data.error || "Login failed.");
    return;
  }
  loadPortal();
});

els.registerForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  showAuthError("");
  const res = await fetch("/api/patient/register", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      full_name: els.regName.value.trim(),
      phone: els.regPhone.value.trim(),
      email: els.regEmail.value.trim(),
      password: els.regPassword.value,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    showAuthError(data.error || "Registration failed.");
    return;
  }
  loadPortal();
});

els.logoutBtn.addEventListener("click", async () => {
  await fetch("/api/patient/logout", { method: "POST", credentials: "same-origin" });
  loadPortal();
});

loadPortal();
