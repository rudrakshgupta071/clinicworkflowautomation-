/* CareWell Clinic — Doctor Portal & Medical File Workspace */

const state = {
  user: null,
  doctors: [],
  activeDoctorId: null,
  patients: [],
  selectedPatientId: null,
  medicalFile: null,
  activeTab: "photos", // "photos" | "add_rx" | "rx_history" | "visits"
};

const els = {
  doctorLoginSection: document.getElementById("doctorLoginSection"),
  doctorAppSection: document.getElementById("doctorAppSection"),
  doctorLoginForm: document.getElementById("doctorLoginForm"),
  doctorLoginAlert: document.getElementById("doctorLoginAlert"),
  docLoginEmail: document.getElementById("docLoginEmail"),
  docLoginPassword: document.getElementById("docLoginPassword"),
  doctorLogoutBtn: document.getElementById("doctorLogoutBtn"),
  loggedInDoctorBadge: document.getElementById("loggedInDoctorBadge"),
  doctorSelectWrap: document.getElementById("doctorSelectWrap"),
  activeDoctorSelect: document.getElementById("activeDoctorSelect"),
  onlyMyPatientsToggle: document.getElementById("onlyMyPatientsToggle"),
  patientSearchInput: document.getElementById("patientSearchInput"),
  patientList: document.getElementById("patientList"),
  medicalFilePanel: document.getElementById("medicalFilePanel"),
  doctorAlert: document.getElementById("doctorAlert"),
  photoLightbox: document.getElementById("photoLightbox"),
  lightboxImg: document.getElementById("lightboxImg"),
  lightboxCaption: document.getElementById("lightboxCaption"),
  closeLightboxBtn: document.getElementById("closeLightboxBtn"),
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

function showAlert(msg, type = "success") {
  if (!msg) {
    els.doctorAlert.classList.add("hidden");
    return;
  }
  els.doctorAlert.className = `alert ${type === "success" ? "alert-success" : "alert-error"}`;
  els.doctorAlert.textContent = msg;
  els.doctorAlert.classList.remove("hidden");
  setTimeout(() => els.doctorAlert.classList.add("hidden"), 4200);
}

async function loadDoctors() {
  const res = await fetch("/api/doctors");
  if (!res.ok) return;
  const data = await res.json();
  state.doctors = data.doctors || [];
  els.activeDoctorSelect.innerHTML = state.doctors
    .map((d) => `<option value="${d.id}">${escapeHtml(d.name)} (${escapeHtml(d.specialty)})</option>`)
    .join("");
  if (state.doctors.length) {
    state.activeDoctorId = state.doctors[0].id;
  }
}

async function loadPatients() {
  const params = new URLSearchParams();
  if (els.onlyMyPatientsToggle.checked && state.activeDoctorId) {
    params.set("doctor_id", String(state.activeDoctorId));
  }
  if (els.patientSearchInput.value.trim()) {
    params.set("search", els.patientSearchInput.value.trim());
  }

  const res = await fetch(`/api/doctor/patients?${params.toString()}`);
  if (!res.ok) {
    showAlert("Failed to load patient directory.", "error");
    return;
  }
  const data = await res.json();
  state.patients = data.patients || [];
  renderPatientList();

  if (state.patients.length && !state.patients.some((p) => p.id === state.selectedPatientId)) {
    selectPatient(state.patients[0].id);
  } else if (!state.patients.length) {
    state.selectedPatientId = null;
    els.medicalFilePanel.innerHTML = `<div class="empty-state">No matching patients found.</div>`;
  }
}

function renderPatientList() {
  if (!state.patients.length) {
    els.patientList.innerHTML = `<div class="empty-state">No patients found.</div>`;
    return;
  }
  els.patientList.innerHTML = state.patients
    .map((p) => {
      const active = p.id === state.selectedPatientId;
      return `
        <button type="button" class="patient-item ${active ? "active" : ""}" data-pid="${p.id}">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
            <strong style="font-size:0.94rem;color:var(--text);">${escapeHtml(p.full_name)}</strong>
            <span style="font-size:0.72rem;color:var(--text-subtle);">${p.prescription_count} Rx · ${p.photo_count} Photos</span>
          </div>
          <div style="font-size:0.79rem;color:var(--text-muted);margin-top:2px;">${escapeHtml(p.phone)}</div>
          <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:6px;font-size:0.72rem;color:var(--text-muted);">
            <span>Last: <strong>${escapeHtml(p.last_visit_date ? formatDate(p.last_visit_date) : "None")}</strong></span>
            <span>Next: <strong style="color:var(--primary);">${escapeHtml(p.next_visit_date ? formatDate(p.next_visit_date) : "None")}</strong></span>
          </div>
        </button>
      `;
    })
    .join("");

  els.patientList.querySelectorAll(".patient-item").forEach((btn) => {
    btn.addEventListener("click", () => selectPatient(Number(btn.dataset.pid)));
  });
}

async function selectPatient(patientId) {
  state.selectedPatientId = patientId;
  renderPatientList();
  const res = await fetch(`/api/doctor/patients/${patientId}/file`);
  if (!res.ok) {
    showAlert("Could not load medical file.", "error");
    return;
  }
  state.medicalFile = await res.json();
  renderMedicalFile();
}

function renderMedicalFile() {
  const mf = state.medicalFile;
  if (!mf) return;
  const p = mf.patient;
  const lastVisit = mf.last_visit;
  const nextAppt = mf.next_visit?.upcoming_appointment;
  const followUp = mf.next_visit?.recommended_follow_up_date;

  const lastVisitHtml = lastVisit
    ? `<strong style="font-size:0.98rem;">${escapeHtml(formatDate(lastVisit.appointment_date))} · ${escapeHtml(lastVisit.slot_label)}</strong>
       <div style="font-size:0.83rem;color:var(--text-muted);margin-top:3px;">${escapeHtml(lastVisit.doctor.name)} (${escapeHtml(lastVisit.doctor.specialty)})</div>
       <div style="font-size:0.82rem;color:var(--text);margin-top:2px;">Reason: ${escapeHtml(lastVisit.reason)}</div>`
    : `<span style="color:var(--text-muted);font-size:0.88rem;">No previous completed visit recorded.</span>`;

  const nextVisitHtml = nextAppt
    ? `<strong style="font-size:0.98rem;color:var(--primary);">${escapeHtml(formatDate(nextAppt.appointment_date))} · ${escapeHtml(nextAppt.slot_label)}</strong>
       <div style="font-size:0.83rem;color:var(--text-muted);margin-top:3px;">${escapeHtml(nextAppt.doctor.name)} · ${escapeHtml(nextAppt.doctor.room)}</div>
       <div style="font-size:0.82rem;color:var(--text);margin-top:2px;">Ref: <span class="mono">${escapeHtml(nextAppt.reference_code)}</span></div>`
    : followUp
    ? `<strong style="font-size:0.98rem;color:var(--primary);">${escapeHtml(formatDate(followUp))}</strong>
       <div style="font-size:0.83rem;color:var(--text-muted);margin-top:3px;">Recommended follow-up from prescription</div>`
    : `<span style="color:var(--text-muted);font-size:0.88rem;">No next visit scheduled yet.</span>`;

  els.medicalFilePanel.innerHTML = `
    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-start;gap:12px;padding-bottom:14px;border-bottom:1px solid var(--border);">
      <div>
        <div style="font-size:0.74rem;font-weight:800;text-transform:uppercase;letter-spacing:0.06em;color:var(--primary);">Patient Medical File #${p.id}</div>
        <h2 style="margin:2px 0 4px;font-size:1.38rem;font-weight:800;">${escapeHtml(p.full_name)}</h2>
        <div style="font-size:0.85rem;color:var(--text-muted);">
          ${escapeHtml(p.phone)}${p.email ? " · " + escapeHtml(p.email) : ""} · ${p.age !== null && p.age !== undefined ? p.age + " yrs" : "Age N/A"} · ${escapeHtml(p.gender)}
        </div>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <span class="status-badge status-confirmed">${mf.prescriptions.length} Prescriptions</span>
        <span class="status-badge status-checked_in">${mf.medical_files.length} Photos</span>
      </div>
    </div>

    <div class="visit-cards">
      <div class="visit-box">
        <span class="k">Last Visit</span>
        ${lastVisitHtml}
      </div>
      <div class="visit-box next">
        <span class="k">Next Visit</span>
        ${nextVisitHtml}
      </div>
    </div>

    <div class="chip-row" role="tablist">
      <button type="button" class="chip ${state.activeTab === "photos" ? "active" : ""}" data-tab="photos">Medical Photos (${mf.medical_files.length})</button>
      <button type="button" class="chip ${state.activeTab === "add_rx" ? "active" : ""}" data-tab="add_rx">+ Add Prescription</button>
      <button type="button" class="chip ${state.activeTab === "rx_history" ? "active" : ""}" data-tab="rx_history">Prescriptions (${mf.prescriptions.length})</button>
      <button type="button" class="chip ${state.activeTab === "visits" ? "active" : ""}" data-tab="visits">All Visits (${mf.appointments.length})</button>
    </div>

    <div id="tabBody"></div>
  `;

  els.medicalFilePanel.querySelectorAll("[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeTab = btn.dataset.tab;
      renderMedicalFile();
    });
  });

  renderTabBody();
}

function renderTabBody() {
  const tabBody = document.getElementById("tabBody");
  const mf = state.medicalFile;
  if (!tabBody || !mf) return;

  const apptOptions = mf.appointments
    .map((a) => `<option value="${a.id}">${escapeHtml(formatDate(a.appointment_date))} · ${escapeHtml(a.slot_label)} (${escapeHtml(a.doctor.name)})</option>`)
    .join("");

  if (state.activeTab === "photos") {
    const gallery = mf.medical_files.length
      ? mf.medical_files
          .map(
            (f) => `
          <div class="photo-card">
            <div class="photo-thumb" data-zoom-url="${escapeHtml(f.url)}" data-zoom-title="${escapeHtml(f.title)}">
              <img src="${escapeHtml(f.url)}" alt="${escapeHtml(f.title)}" loading="lazy" />
            </div>
            <div class="photo-meta">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
                <strong>${escapeHtml(f.title)}</strong>
                <span class="fee-tag" style="font-size:0.68rem;">${escapeHtml(f.category)}</span>
              </div>
              <div style="color:var(--text-muted);font-size:0.75rem;">By ${escapeHtml(f.doctor_name)} · ${escapeHtml(f.created_at)}</div>
              ${f.notes ? `<div style="color:var(--text);font-size:0.78rem;margin-top:2px;">${escapeHtml(f.notes)}</div>` : ""}
              <div style="margin-top:auto;padding-top:8px;display:flex;justify-content:space-between;align-items:center;">
                <a href="${escapeHtml(f.url)}" target="_blank" rel="noopener" style="font-size:0.76rem;color:var(--primary);font-weight:700;">Open Full</a>
                <button type="button" class="btn btn-danger btn-sm" style="padding:3px 8px;font-size:0.72rem;" data-del-photo="${f.id}">Delete</button>
              </div>
            </div>
          </div>
        `
          )
          .join("")
      : `<div class="empty-state" style="margin-top:14px;">No photos or scans uploaded for this patient yet.</div>`;

    tabBody.innerHTML = `
      <form id="photoUploadForm" class="form-grid two-col" style="background:var(--surface-alt);border:1px solid var(--border);border-radius:14px;padding:16px;">
        <div class="field">
          <label for="photoFile">Upload Image (JPG, PNG, WEBP) <span class="req">*</span></label>
          <input type="file" id="photoFile" accept="image/jpeg,image/png,image/webp,image/gif" required />
        </div>
        <div class="field">
          <label for="photoTitle">Title <span class="req">*</span></label>
          <input type="text" id="photoTitle" placeholder="e.g., Chest X-Ray, Blood Panel, Skin Rash" required />
        </div>
        <div class="field">
          <label for="photoCategory">Category</label>
          <select id="photoCategory">
            <option value="Clinical Photo">Clinical Photo</option>
            <option value="Lab Report">Lab Report</option>
            <option value="X-Ray / Scan">X-Ray / Scan</option>
            <option value="External Rx">External Rx</option>
          </select>
        </div>
        <div class="field">
          <label for="photoAppt">Link to Visit (optional)</label>
          <select id="photoAppt">
            <option value="">Not linked to specific visit</option>
            ${apptOptions}
          </select>
        </div>
        <div class="field span-2">
          <label for="photoNotes">Clinical Notes</label>
          <input type="text" id="photoNotes" placeholder="Observations or summary..." />
        </div>
        <div class="span-2">
          <button type="submit" class="btn btn-primary btn-sm" id="uploadPhotoBtn">Upload Photo to Medical File</button>
        </div>
      </form>
      <div class="photo-grid">${gallery}</div>
    `;

    document.getElementById("photoUploadForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fileInput = document.getElementById("photoFile");
      if (!fileInput.files.length) return;
      const fd = new FormData();
      fd.append("file", fileInput.files[0]);
      fd.append("doctor_id", String(state.activeDoctorId));
      fd.append("title", document.getElementById("photoTitle").value.trim());
      fd.append("category", document.getElementById("photoCategory").value);
      fd.append("notes", document.getElementById("photoNotes").value.trim());
      const apptVal = document.getElementById("photoAppt").value;
      if (apptVal) fd.append("appointment_id", apptVal);

      const btn = document.getElementById("uploadPhotoBtn");
      btn.disabled = true;
      btn.textContent = "Uploading...";
      try {
        const res = await fetch(`/api/doctor/patients/${mf.patient.id}/photos`, {
          method: "POST",
          body: fd,
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Upload failed.");
        showAlert("Photo added to patient's medical file.", "success");
        await Promise.all([selectPatient(mf.patient.id), loadPatients()]);
      } catch (err) {
        showAlert(err.message, "error");
        btn.disabled = false;
        btn.textContent = "Upload Photo to Medical File";
      }
    });

    tabBody.querySelectorAll("[data-zoom-url]").forEach((el) => {
      el.addEventListener("click", () => {
        els.lightboxImg.src = el.dataset.zoomUrl;
        els.lightboxCaption.textContent = el.dataset.zoomTitle;
        els.photoLightbox.classList.remove("hidden");
      });
    });

    tabBody.querySelectorAll("[data-del-photo]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("Delete this photo from the medical file?")) return;
        const res = await fetch(`/api/medical-files/${btn.dataset.delPhoto}`, { method: "DELETE" });
        if (res.ok) {
          showAlert("Photo deleted.", "success");
          await Promise.all([selectPatient(mf.patient.id), loadPatients()]);
        }
      });
    });
  } else if (state.activeTab === "add_rx") {
    tabBody.innerHTML = `
      <form id="rxForm" class="form-grid two-col">
        <div class="field span-2">
          <label for="rxDiagnosis">Diagnosis / Assessment <span class="req">*</span></label>
          <input type="text" id="rxDiagnosis" placeholder="e.g., Acute sinusitis, Seasonal viral fever" required />
        </div>

        <div class="field">
          <label for="rxNextVisit">Recommended Next Visit Date</label>
          <input type="date" id="rxNextVisit" />
        </div>

        <div class="field">
          <label for="rxAppt">Link to Visit (optional)</label>
          <select id="rxAppt">
            <option value="">General prescription</option>
            ${apptOptions}
          </select>
        </div>

        <div class="field span-2">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <label style="margin:0;">Medications</label>
            <button type="button" class="btn btn-secondary btn-sm" id="addMedRowBtn">+ Add Medicine</button>
          </div>
          <div id="medRowsContainer"></div>
        </div>

        <div class="field span-2">
          <label for="rxInstructions">Doctor's Instructions</label>
          <textarea id="rxInstructions" placeholder="Rest, hydration, dietary advice, warning signs..."></textarea>
        </div>

        <div class="span-2">
          <button type="submit" class="btn btn-primary" id="saveRxBtn">Save Prescription to Medical File</button>
        </div>
      </form>
    `;

    const medContainer = document.getElementById("medRowsContainer");
    const addMedRow = () => {
      const row = document.createElement("div");
      row.className = "med-row";
      row.innerHTML = `
        <input type="text" class="med-name" placeholder="Medicine name" required />
        <input type="text" class="med-dosage" placeholder="Dosage (e.g. 500mg)" />
        <input type="text" class="med-freq" placeholder="Frequency (e.g. 2x/day)" />
        <input type="text" class="med-dur" placeholder="Duration (e.g. 5 days)" />
        <button type="button" class="btn btn-danger btn-sm remove-med-btn" title="Remove">×</button>
      `;
      row.querySelector(".remove-med-btn").addEventListener("click", () => {
        if (medContainer.children.length > 1) row.remove();
      });
      medContainer.appendChild(row);
    };
    addMedRow();
    document.getElementById("addMedRowBtn").addEventListener("click", addMedRow);

    document.getElementById("rxForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const medications = Array.from(medContainer.querySelectorAll(".med-row"))
        .map((row) => ({
          name: row.querySelector(".med-name").value.trim(),
          dosage: row.querySelector(".med-dosage").value.trim(),
          frequency: row.querySelector(".med-freq").value.trim(),
          duration: row.querySelector(".med-dur").value.trim(),
        }))
        .filter((m) => m.name);

      const payload = {
        patient_id: mf.patient.id,
        doctor_id: state.activeDoctorId,
        appointment_id: document.getElementById("rxAppt").value || null,
        diagnosis: document.getElementById("rxDiagnosis").value.trim(),
        medications,
        instructions: document.getElementById("rxInstructions").value.trim(),
        next_visit_date: document.getElementById("rxNextVisit").value || null,
      };

      const btn = document.getElementById("saveRxBtn");
      btn.disabled = true;
      btn.textContent = "Saving...";
      try {
        const res = await fetch("/api/prescriptions", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Could not save prescription.");
        showAlert("Prescription saved! Patient can also view it in /patient.", "success");
        state.activeTab = "rx_history";
        await Promise.all([selectPatient(mf.patient.id), loadPatients()]);
      } catch (err) {
        showAlert(err.message, "error");
        btn.disabled = false;
        btn.textContent = "Save Prescription to Medical File";
      }
    });
  } else if (state.activeTab === "rx_history") {
    if (!mf.prescriptions.length) {
      tabBody.innerHTML = `<div class="empty-state">No prescriptions recorded for this patient yet.</div>`;
      return;
    }
    tabBody.innerHTML = mf.prescriptions
      .map((rx) => {
        const medsRows = (rx.medications || [])
          .map(
            (m) => `<tr><td><strong>${escapeHtml(m.name)}</strong></td><td>${escapeHtml(m.dosage || "—")}</td><td>${escapeHtml(m.frequency || "—")}</td><td>${escapeHtml(m.duration || "—")}</td></tr>`
          )
          .join("");
        return `
          <div style="border:1px solid var(--border);border-radius:14px;padding:16px;margin-bottom:12px;">
            <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
              <div>
                <strong style="font-size:1.02rem;">${escapeHtml(rx.diagnosis)}</strong>
                <div style="font-size:0.8rem;color:var(--text-muted);">${escapeHtml(rx.doctor_name)} (${escapeHtml(rx.doctor_specialty)}) · ${escapeHtml(rx.created_at)}</div>
              </div>
              ${rx.next_visit_date ? `<span class="status-badge status-confirmed">Next Visit: ${escapeHtml(formatDate(rx.next_visit_date))}</span>` : ""}
            </div>
            <div class="table-scroll">
              <table>
                <thead><tr><th>Medication</th><th>Dosage</th><th>Frequency</th><th>Duration</th></tr></thead>
                <tbody>${medsRows || '<tr><td colspan="4">No medicines listed.</td></tr>'}</tbody>
              </table>
            </div>
            ${rx.instructions ? `<div style="margin-top:8px;font-size:0.84rem;color:var(--text-muted);"><strong>Instructions:</strong> ${escapeHtml(rx.instructions)}</div>` : ""}
          </div>
        `;
      })
      .join("");
  } else {
    if (!mf.appointments.length) {
      tabBody.innerHTML = `<div class="empty-state">No appointments recorded for this patient.</div>`;
      return;
    }
    tabBody.innerHTML = `
      <div class="table-scroll">
        <table>
          <thead><tr><th>Ref</th><th>Date &amp; Time</th><th>Doctor</th><th>Visit &amp; Reason</th><th>Status</th></tr></thead>
          <tbody>
            ${mf.appointments
              .map(
                (a) => `
              <tr>
                <td class="mono">${escapeHtml(a.reference_code)}</td>
                <td><strong>${escapeHtml(formatDate(a.appointment_date))}</strong><br /><span style="color:var(--primary);font-size:0.82rem;">${escapeHtml(a.slot_label)}</span></td>
                <td>${escapeHtml(a.doctor.name)}<br /><span style="font-size:0.78rem;color:var(--text-muted);">${escapeHtml(a.doctor.specialty)}</span></td>
                <td><strong>${escapeHtml(a.visit_type)}</strong><br /><span style="font-size:0.82rem;color:var(--text-muted);">${escapeHtml(a.reason)}</span></td>
                <td><span class="status-badge status-${escapeHtml(a.status)}">${escapeHtml(a.status.replace("_", " "))}</span></td>
              </tr>
            `
              )
              .join("")}
          </tbody>
        </table>
      </div>
    `;
  }
}

function showLoginError(msg) {
  if (!msg) {
    els.doctorLoginAlert.classList.add("hidden");
    return;
  }
  els.doctorLoginAlert.textContent = msg;
  els.doctorLoginAlert.classList.remove("hidden");
}

async function checkDoctorSession() {
  const res = await fetch("/api/staff/me", { credentials: "same-origin" });
  if (!res.ok) {
    state.user = null;
    els.doctorLoginSection.classList.remove("hidden");
    els.doctorAppSection.classList.add("hidden");
    els.doctorLogoutBtn.classList.add("hidden");
    return false;
  }
  const data = await res.json();
  state.user = data.user;
  els.doctorLoginSection.classList.add("hidden");
  els.doctorAppSection.classList.remove("hidden");
  els.doctorLogoutBtn.classList.remove("hidden");
  els.loggedInDoctorBadge.textContent = `${state.user.full_name} (${state.user.role})`;

  await loadDoctors();
  if (state.user.role === "doctor" && state.user.doctor_id) {
    state.activeDoctorId = state.user.doctor_id;
    els.activeDoctorSelect.value = String(state.user.doctor_id);
    els.doctorSelectWrap.classList.add("hidden");
  } else {
    els.doctorSelectWrap.classList.remove("hidden");
  }
  await loadPatients();
  return true;
}

// Listeners
els.doctorLoginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  showLoginError("");
  const res = await fetch("/api/staff/login", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email: els.docLoginEmail.value.trim(),
      password: els.docLoginPassword.value,
      role: "doctor",
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    showLoginError(data.error || "Invalid credentials.");
    return;
  }
  els.docLoginPassword.value = "";
  checkDoctorSession();
});

els.doctorLogoutBtn.addEventListener("click", async () => {
  await fetch("/api/staff/logout", { method: "POST", credentials: "same-origin" });
  checkDoctorSession();
});

els.activeDoctorSelect.addEventListener("change", () => {
  state.activeDoctorId = Number(els.activeDoctorSelect.value);
  loadPatients();
});
els.onlyMyPatientsToggle.addEventListener("change", loadPatients);
let searchTimer;
els.patientSearchInput.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadPatients, 200);
});
els.closeLightboxBtn.addEventListener("click", () => els.photoLightbox.classList.add("hidden"));
els.photoLightbox.addEventListener("click", (e) => {
  if (e.target === els.photoLightbox) els.photoLightbox.classList.add("hidden");
});

// Boot
checkDoctorSession();
