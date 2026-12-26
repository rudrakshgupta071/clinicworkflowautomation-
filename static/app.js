/* CareWell Clinic — Landing Page, Live Booking, Lookup & Confirmations */

const state = {
  doctors: [],
  specialties: [],
  selectedSpecialty: "All",
  selectedDoctor: null,
  selectedDate: "",
  selectedSlot: null,
  slotsData: null,
  visitType: "New Patient",
  nextAvailable: null,
  lastBooked: null,
  lastLookupContact: "",
};

const DOCTOR_PHOTOS = {
  "Dr. Priya Nair": "/static/images/doc-priya-nair.jpg",
  "Dr. Rohan Mehta": "/static/images/doc-rohan-mehta.jpg",
  "Dr. Sneha Kapoor": "/static/images/doc-sneha-kapoor.jpg",
};

const PATIENT_REVIEWS = [
  {
    name: "Neha Kulkarni",
    initials: "NK",
    color: "#0f766e",
    department: "General Medicine",
    doctor: "Dr. Priya Nair",
    date: "Dec 2026",
    rating: 5,
    quote:
      "Booked a same-day morning slot in under a minute and got both the WhatsApp and SMS confirmation immediately. Dr. Nair took a full 30 minutes to review my reports without rushing at all.",
  },
  {
    name: "Siddharth Joshi",
    initials: "SJ",
    color: "#0284c7",
    department: "Dental Care",
    doctor: "Dr. Rohan Mehta",
    date: "Nov 2026",
    rating: 5,
    quote:
      "The cleanest dental suite I have visited. Zero wait time when I arrived with my reference code, and Dr. Mehta explained every step before starting treatment. Completely painless.",
  },
  {
    name: "Pooja & Rajesh Menon",
    initials: "PM",
    color: "#7c3aed",
    department: "Pediatrics",
    doctor: "Dr. Ananya Verma",
    date: "Nov 2026",
    rating: 5,
    quote:
      "Our five-year-old actually looks forward to checkups with Dr. Verma! Being able to see exact evening openings online and get a text reminder makes life so much easier for working parents.",
  },
  {
    name: "Harish Malhotra",
    initials: "HM",
    color: "#e11d48",
    department: "Cardiology",
    doctor: "Dr. Vikram Rao",
    date: "Oct 2026",
    rating: 5,
    quote:
      "Dr. Rao walked me through my ECG and blood pressure plan with real clarity and patience. The reception lounge is calm, bright, and feels nothing like a stressful hospital.",
  },
  {
    name: "Divya Sengupta",
    initials: "DS",
    color: "#d97706",
    department: "Dermatology",
    doctor: "Dr. Sneha Kapoor",
    date: "Oct 2026",
    rating: 5,
    quote:
      "Transparent fees right on the booking page and super friendly staff. My skin allergy cleared up within two weeks of following Dr. Kapoor's plan. Highly recommend CareWell!",
  },
  {
    name: "Karan Bhatia",
    initials: "KB",
    color: "#0d9488",
    department: "General Medicine",
    doctor: "Dr. Priya Nair",
    date: "Sep 2026",
    rating: 5,
    quote:
      "Had to reschedule once due to travel — cancelling online with my reference code freed the slot instantly and I rebooked for Thursday morning in seconds. Best clinic workflow in the city.",
  },
];

let selectedReviewFilter = "All";

const SERVICE_META = {
  "General Medicine": {
    bg: "#e6f6f3",
    color: "#0f766e",
    icon: `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4.8 2.3A.3.3 0 1 0 5 2H4a2 2 0 0 0-2 2v5a6 6 0 0 0 6 6v0a6 6 0 0 0 6-6V4a2 2 0 0 0-2-2h-1a.2.2 0 1 0 .3.3"/><path d="M8 15v1a6 6 0 0 0 6 6v0a6 6 0 0 0 6-6v-4"/><circle cx="20" cy="10" r="2"/></svg>`,
    desc: "Primary care, preventive health checks, fever, diabetes, and blood pressure management.",
  },
  "Dental Care": {
    bg: "#e0f2fe",
    color: "#0284c7",
    icon: `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5.5c-1.8-2-5-2-6.5.5-1.3 2.1-.6 4.8.5 7.5.8 2 1.2 4.5 2 6.5.4 1 1.6 1 2 0l1.2-3.2a.9.9 0 0 1 1.6 0L14 20c.4 1 1.6 1 2 0 .8-2 1.2-4.5 2-6.5 1.1-2.7 1.8-5.4.5-7.5-1.5-2.5-4.7-2.5-6.5-.5Z"/></svg>`,
    desc: "Dental checkups, scaling, painless root canals, crowns, and cosmetic care.",
  },
  "Pediatrics": {
    bg: "#f3e8ff",
    color: "#7c3aed",
    icon: `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="4"/><path d="M6 20v-2a6 6 0 0 1 12 0v2"/></svg>`,
    desc: "Gentle care for newborns, children, and teens including immunizations and growth tracking.",
  },
  "Cardiology": {
    bg: "#ffe4e6",
    color: "#e11d48",
    icon: `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20.4 4.6a5.5 5.5 0 0 0-7.8 0L12 5.2l-.6-.6a5.5 5.5 0 0 0-7.8 7.8l.6.6L12 21l7.8-7.8.6-.6a5.5 5.5 0 0 0 0-7.8Z"/></svg>`,
    desc: "Heart checkups, ECG evaluation, lipid profiles, and cardiac risk screening.",
  },
  "Dermatology": {
    bg: "#fef3c7",
    color: "#d97706",
    icon: `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.9 4.6L18.5 9l-3.6 3.2L16 17l-4-2.4L8 17l1.1-4.8L5.5 9l4.6-1.4L12 3z"/></svg>`,
    desc: "Acne care, skin allergy relief, scalp treatments, and clinical dermatology.",
  },
};

const els = {
  navBook: document.getElementById("navBook"),
  navLookup: document.getElementById("navLookup"),
  sectionAnchors: document.getElementById("sectionAnchors"),
  landingFlow: document.getElementById("landingFlow"),
  confirmationView: document.getElementById("confirmationView"),
  lookupView: document.getElementById("lookupView"),
  heroDoctorCount: document.getElementById("heroDoctorCount"),
  heroLookupBtn: document.getElementById("heroLookupBtn"),
  footerLookupBtn: document.getElementById("footerLookupBtn"),
  liveOpenToday: document.getElementById("liveOpenToday"),
  nextSlotDoctor: document.getElementById("nextSlotDoctor"),
  nextSlotMeta: document.getElementById("nextSlotMeta"),
  grabNextSlotBtn: document.getElementById("grabNextSlotBtn"),
  servicesGrid: document.getElementById("servicesGrid"),
  showcaseDoctorsGrid: document.getElementById("showcaseDoctorsGrid"),
  reviewFilterChips: document.getElementById("reviewFilterChips"),
  reviewsGrid: document.getElementById("reviewsGrid"),
  specialtyChips: document.getElementById("specialtyChips"),
  doctorGrid: document.getElementById("doctorGrid"),
  dateStrip: document.getElementById("dateStrip"),
  datePicker: document.getElementById("datePicker"),
  selectedDateLabel: document.getElementById("selectedDateLabel"),
  availabilityCount: document.getElementById("availabilityCount"),
  slotsContainer: document.getElementById("slotsContainer"),
  bookingForm: document.getElementById("bookingForm"),
  bookingError: document.getElementById("bookingError"),
  visitTypePills: document.getElementById("visitTypePills"),
  confirmBtn: document.getElementById("confirmBtn"),
  sumDoctor: document.getElementById("sumDoctor"),
  sumSpecialty: document.getElementById("sumSpecialty"),
  sumDate: document.getElementById("sumDate"),
  sumSlot: document.getElementById("sumSlot"),
  sumRoom: document.getElementById("sumRoom"),
  sumPatient: document.getElementById("sumPatient"),
  sumVisitType: document.getElementById("sumVisitType"),
  sumFee: document.getElementById("sumFee"),
  stepBadge1: document.getElementById("stepBadge1"),
  stepBadge2: document.getElementById("stepBadge2"),
  stepBadge3: document.getElementById("stepBadge3"),
  confirmRef: document.getElementById("confirmRef"),
  confirmDetails: document.getElementById("confirmDetails"),
  notifGrid: document.getElementById("notifGrid"),
  notifModeNote: document.getElementById("notifModeNote"),
  copyRefBtn: document.getElementById("copyRefBtn"),
  downloadIcsBtn: document.getElementById("downloadIcsBtn"),
  bookAnotherBtn: document.getElementById("bookAnotherBtn"),
  lookupForm: document.getElementById("lookupForm"),
  lookupRef: document.getElementById("lookupRef"),
  lookupContact: document.getElementById("lookupContact"),
  lookupAlert: document.getElementById("lookupAlert"),
  lookupResult: document.getElementById("lookupResult"),
  fullName: document.getElementById("fullName"),
  phone: document.getElementById("phone"),
  email: document.getElementById("email"),
  age: document.getElementById("age"),
  gender: document.getElementById("gender"),
  reason: document.getElementById("reason"),
  notes: document.getElementById("notes"),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function toIsoDate(d) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function formatLongDate(iso) {
  if (!iso) return "Not selected";
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(y, m - 1, d);
  return dt.toLocaleDateString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function formatCurrency(amount) {
  return `₹${Number(amount).toLocaleString("en-IN")}`;
}

function pythonWeekday(jsDate) {
  return (jsDate.getDay() + 6) % 7;
}

function showView(view) {
  const isLanding = view === "booking";
  els.landingFlow.classList.toggle("hidden", !isLanding);
  els.sectionAnchors.classList.toggle("hidden", !isLanding);
  els.confirmationView.classList.toggle("hidden", view !== "confirmation");
  els.lookupView.classList.toggle("hidden", view !== "lookup");

  els.navBook.classList.toggle("active", view === "booking" || view === "confirmation");
  els.navLookup.classList.toggle("active", view === "lookup");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function scrollToBooking() {
  if (els.landingFlow.classList.contains("hidden")) {
    showView("booking");
  }
  const el = document.getElementById("book");
  if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
}

function showBookingError(msg) {
  if (!msg) {
    els.bookingError.classList.add("hidden");
    els.bookingError.textContent = "";
    return;
  }
  els.bookingError.textContent = msg;
  els.bookingError.classList.remove("hidden");
  els.bookingError.scrollIntoView({ behavior: "smooth", block: "center" });
}

async function fetchOverview() {
  try {
    const res = await fetch("/api/overview");
    if (!res.ok) return;
    const data = await res.json();
    els.liveOpenToday.textContent = String(data.open_slots_today);
    els.heroDoctorCount.textContent = String(data.doctor_count);

    if (data.next_available) {
      state.nextAvailable = data.next_available;
      const na = data.next_available;
      els.nextSlotDoctor.textContent = `${na.doctor_name} · ${na.specialty}`;
      els.nextSlotMeta.textContent = `${formatLongDate(na.date)} at ${na.slot_label}`;
      els.grabNextSlotBtn.disabled = false;
    } else {
      els.nextSlotDoctor.textContent = "Check upcoming dates";
      els.nextSlotMeta.textContent = "Browse all doctors in the booking section below.";
      els.grabNextSlotBtn.disabled = true;
    }
  } catch {
    els.nextSlotDoctor.textContent = "See open slots below";
  }
}

async function fetchDoctors() {
  const res = await fetch("/api/doctors");
  if (!res.ok) throw new Error("Failed to load clinic doctors.");
  const data = await res.json();
  state.doctors = data.doctors || [];
  state.specialties = ["All", ...(data.specialties || [])];
  els.heroDoctorCount.textContent = String(state.doctors.length);

  renderServices();
  renderShowcaseDoctors();
  renderSpecialtyChips();
  renderDoctors();

  if (state.doctors.length && !state.selectedDoctor) {
    selectDoctor(state.doctors[0].id);
  }
}

function renderServices() {
  const specialties = state.specialties.filter((s) => s !== "All");
  els.servicesGrid.innerHTML = specialties
    .map((spec) => {
      const meta = SERVICE_META[spec] || SERVICE_META["General Medicine"];
      const matchingDocs = state.doctors.filter((d) => d.specialty === spec);
      const minFee = matchingDocs.length
        ? Math.min(...matchingDocs.map((d) => d.consultation_fee))
        : 600;
      return `
        <div class="service-card">
          <div class="service-icon" style="background:${meta.bg};color:${meta.color};">${meta.icon}</div>
          <h3>${escapeHtml(spec)}</h3>
          <p>${escapeHtml(meta.desc)}</p>
          <div style="font-size:0.8rem;color:var(--text-subtle);font-weight:600;">From ${formatCurrency(minFee)}</div>
          <button type="button" class="service-link" data-service="${escapeHtml(spec)}">
            Book ${escapeHtml(spec)} →
          </button>
        </div>
      `;
    })
    .join("");

  els.servicesGrid.querySelectorAll(".service-link").forEach((btn) => {
    btn.addEventListener("click", () => {
      const spec = btn.dataset.service;
      state.selectedSpecialty = spec;
      renderSpecialtyChips();
      renderDoctors();
      const firstDoc = state.doctors.find((d) => d.specialty === spec);
      if (firstDoc) selectDoctor(firstDoc.id);
      scrollToBooking();
    });
  });
}

function renderReviews() {
  const categories = ["All", "General Medicine", "Dental Care", "Pediatrics", "Cardiology", "Dermatology"];
  if (els.reviewFilterChips) {
    els.reviewFilterChips.innerHTML = categories
      .map(
        (cat) => `
        <button type="button" class="chip ${cat === selectedReviewFilter ? "active" : ""}" data-review-cat="${escapeHtml(cat)}">
          ${escapeHtml(cat)}
        </button>
      `
      )
      .join("");

    els.reviewFilterChips.querySelectorAll(".chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedReviewFilter = btn.dataset.reviewCat;
        renderReviews();
      });
    });
  }

  if (!els.reviewsGrid) return;
  const filtered =
    selectedReviewFilter === "All"
      ? PATIENT_REVIEWS
      : PATIENT_REVIEWS.filter((r) => r.department === selectedReviewFilter);

  els.reviewsGrid.innerHTML = filtered
    .map(
      (r) => `
      <article class="review-card">
        <div class="review-top">
          <span class="review-stars" aria-label="${r.rating} out of 5 stars">${"★".repeat(r.rating)}</span>
          <span class="verified-chip">Sample Visit · ${escapeHtml(r.date)}</span>
        </div>
        <p class="review-quote">“${escapeHtml(r.quote)}”</p>
        <div class="review-author">
          <div class="review-avatar" style="background:${escapeHtml(r.color)}">${escapeHtml(r.initials)}</div>
          <div>
            <strong>${escapeHtml(r.name)}</strong>
            <span>${escapeHtml(r.department)} · ${escapeHtml(r.doctor)}</span>
          </div>
        </div>
      </article>
    `
    )
    .join("");
}

function getDoctorPhoto(doc) {
  return DOCTOR_PHOTOS[doc.name] || "";
}

function renderShowcaseDoctors() {
  els.showcaseDoctorsGrid.innerHTML = state.doctors
    .map((doc) => {
      const photo = getDoctorPhoto(doc);
      return `
      <div class="showcase-doctor-card">
        <div class="doc-portrait-wrap">
          ${
            photo
              ? `<img src="${escapeHtml(photo)}" alt="Portrait of ${escapeHtml(doc.name)}, ${escapeHtml(doc.specialty)}" loading="lazy" />`
              : `<div style="width:100%;height:100%;display:grid;place-items:center;background:${escapeHtml(doc.accent_color)};color:#fff;font-size:2.4rem;font-weight:800;">${escapeHtml(doc.avatar_initials)}</div>`
          }
          <span class="doc-spec-badge">${escapeHtml(doc.specialty)}</span>
        </div>
        <div class="doc-card-body">
          <div>
            <div class="doctor-name">${escapeHtml(doc.name)}</div>
            <div class="doctor-qual">${escapeHtml(doc.qualification)} · ${doc.experience_years} yrs exp</div>
          </div>
          <p class="doctor-bio">${escapeHtml(doc.bio)}</p>
          <div class="showcase-doc-meta">
            <span>${escapeHtml(doc.work_days_label)} · ${escapeHtml(doc.room)}</span>
            <span class="fee-tag">${formatCurrency(doc.consultation_fee)}</span>
          </div>
          <button type="button" class="btn btn-secondary btn-sm btn-full" data-showcase-doc="${doc.id}">
            Book with ${escapeHtml(doc.name.split(" ").slice(0, 2).join(" "))}
          </button>
        </div>
      </div>
    `;
    })
    .join("");

  els.showcaseDoctorsGrid.querySelectorAll("[data-showcase-doc]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedSpecialty = "All";
      renderSpecialtyChips();
      selectDoctor(Number(btn.dataset.showcaseDoc));
      scrollToBooking();
    });
  });
}

function renderSpecialtyChips() {
  els.specialtyChips.innerHTML = state.specialties
    .map(
      (spec) => `
      <button type="button" class="chip ${spec === state.selectedSpecialty ? "active" : ""}" data-spec="${escapeHtml(spec)}">
        ${escapeHtml(spec)}
      </button>
    `
    )
    .join("");

  els.specialtyChips.querySelectorAll(".chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedSpecialty = btn.dataset.spec;
      renderSpecialtyChips();
      renderDoctors();
    });
  });
}

function renderDoctors() {
  const filtered =
    state.selectedSpecialty === "All"
      ? state.doctors
      : state.doctors.filter((d) => d.specialty === state.selectedSpecialty);

  if (!filtered.length) {
    els.doctorGrid.innerHTML = `<div class="empty-state">No doctors found for this department.</div>`;
    return;
  }

  els.doctorGrid.innerHTML = filtered
    .map((doc) => {
      const selected = state.selectedDoctor && state.selectedDoctor.id === doc.id;
      const photo = getDoctorPhoto(doc);
      const avatarHtml = photo
        ? `<div class="avatar has-photo"><img src="${escapeHtml(photo)}" alt="${escapeHtml(doc.name)}" loading="lazy" /></div>`
        : `<div class="avatar" style="background:${escapeHtml(doc.accent_color)}">${escapeHtml(doc.avatar_initials)}</div>`;
      return `
        <button type="button" class="doctor-card ${selected ? "selected" : ""}" data-doctor-id="${doc.id}">
          <span class="check-pill" aria-hidden="true">✓</span>
          <div class="doctor-top">
            ${avatarHtml}
            <div>
              <div class="doctor-name">${escapeHtml(doc.name)}</div>
              <div class="doctor-specialty">${escapeHtml(doc.specialty)}</div>
              <div class="doctor-qual">${escapeHtml(doc.qualification)} · ${doc.experience_years} yrs exp</div>
            </div>
          </div>
          <p class="doctor-bio">${escapeHtml(doc.bio)}</p>
          <div class="doctor-meta">
            <span>${escapeHtml(doc.room)} · ${escapeHtml(doc.work_days_label)}</span>
            <span class="fee-tag">${formatCurrency(doc.consultation_fee)}</span>
          </div>
        </button>
      `;
    })
    .join("");

  els.doctorGrid.querySelectorAll(".doctor-card").forEach((card) => {
    card.addEventListener("click", () => {
      selectDoctor(Number(card.dataset.doctorId));
    });
  });
}

function selectDoctor(doctorId, preselectDate = null, preselectSlot = null) {
  const doc = state.doctors.find((d) => d.id === doctorId);
  if (!doc) return;
  state.selectedDoctor = doc;
  if (preselectDate) state.selectedDate = preselectDate;
  state.selectedSlot = preselectSlot;

  renderDoctors();
  ensureWorkingDateSelected();
  renderDateStrip();
  updateSummary();
  loadSlots();
}

function ensureWorkingDateSelected() {
  const today = new Date();
  if (!state.selectedDate) {
    state.selectedDate = toIsoDate(today);
  }
  if (!state.selectedDoctor) return;
  const workDays = new Set(state.selectedDoctor.work_days);
  const [y, m, d] = state.selectedDate.split("-").map(Number);
  const chosen = new Date(y, m - 1, d);
  if (
    chosen < new Date(today.getFullYear(), today.getMonth(), today.getDate()) ||
    !workDays.has(pythonWeekday(chosen))
  ) {
    const candidate = new Date(today.getFullYear(), today.getMonth(), today.getDate());
    for (let i = 0; i < 14; i++) {
      if (workDays.has(pythonWeekday(candidate))) {
        state.selectedDate = toIsoDate(candidate);
        break;
      }
      candidate.setDate(candidate.getDate() + 1);
    }
  }
  els.datePicker.min = toIsoDate(today);
  els.datePicker.value = state.selectedDate;
  els.selectedDateLabel.textContent = formatLongDate(state.selectedDate);
}

function renderDateStrip() {
  const today = new Date();
  const base = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const workDays = state.selectedDoctor
    ? new Set(state.selectedDoctor.work_days)
    : new Set([0, 1, 2, 3, 4, 5, 6]);

  const items = [];
  for (let i = 0; i < 14; i++) {
    const dt = new Date(base);
    dt.setDate(base.getDate() + i);
    const iso = toIsoDate(dt);
    const isWorking = workDays.has(pythonWeekday(dt));
    const selected = iso === state.selectedDate;
    const dow = i === 0 ? "Today" : dt.toLocaleDateString(undefined, { weekday: "short" });
    const dom = dt.getDate();
    const mon = dt.toLocaleDateString(undefined, { month: "short" });

    items.push(`
      <button
        type="button"
        class="date-pill ${selected ? "selected" : ""}"
        data-date="${iso}"
        ${isWorking ? "" : "disabled title='Doctor not available on this day'"}
      >
        <span class="dow">${escapeHtml(dow)}</span>
        <span class="dom">${dom}</span>
        <span class="mon">${escapeHtml(mon)}</span>
      </button>
    `);
  }
  els.dateStrip.innerHTML = items.join("");

  els.dateStrip.querySelectorAll(".date-pill:not(:disabled)").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedDate = btn.dataset.date;
      state.selectedSlot = null;
      els.datePicker.value = state.selectedDate;
      els.selectedDateLabel.textContent = formatLongDate(state.selectedDate);
      renderDateStrip();
      updateSummary();
      loadSlots();
    });
  });
}

async function loadSlots() {
  if (!state.selectedDoctor || !state.selectedDate) return;
  els.availabilityCount.textContent = "Checking schedule...";
  els.availabilityCount.classList.remove("none");
  els.slotsContainer.innerHTML = `<div class="empty-state">Loading available time slots...</div>`;

  try {
    const url = `/api/slots?doctor_id=${encodeURIComponent(state.selectedDoctor.id)}&date=${encodeURIComponent(state.selectedDate)}`;
    const res = await fetch(url);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Could not fetch slots.");
    state.slotsData = data;
    renderSlots(data);
  } catch (err) {
    els.availabilityCount.textContent = "Unavailable";
    els.availabilityCount.classList.add("none");
    els.slotsContainer.innerHTML = `<div class="empty-state">${escapeHtml(err.message)}</div>`;
  }
}

function renderSlots(data) {
  if (data.available_count === 0) {
    els.availabilityCount.textContent = "0 slots open";
    els.availabilityCount.classList.add("none");
  } else {
    els.availabilityCount.textContent = `${data.available_count} of ${data.total_count} slots open`;
    els.availabilityCount.classList.remove("none");
  }

  if (data.message || !data.slots.length) {
    els.slotsContainer.innerHTML = `<div class="empty-state">${escapeHtml(data.message || "No slots scheduled for this day. Please try another date.")}</div>`;
    return;
  }

  const periods = ["Morning", "Afternoon", "Evening"];
  const groupsHtml = periods
    .map((period) => {
      const groupSlots = data.slots.filter((s) => s.period === period);
      if (!groupSlots.length) return "";
      const buttons = groupSlots
        .map((slot) => {
          const isSelected = state.selectedSlot && state.selectedSlot.time === slot.time;
          const classes = ["slot-btn"];
          if (isSelected) classes.push("selected");
          if (slot.status === "booked") classes.push("booked");
          if (slot.status === "past") classes.push("past");
          const subLabel =
            slot.status === "booked"
              ? "Booked"
              : slot.status === "past"
              ? "Passed"
              : isSelected
              ? "Selected"
              : "Open";
          return `
            <button
              type="button"
              class="${classes.join(" ")}"
              data-time="${escapeHtml(slot.time)}"
              data-label="${escapeHtml(slot.label)}"
              ${slot.available ? "" : "disabled"}
            >
              <span>${escapeHtml(slot.label)}</span>
              <span class="slot-sub">${subLabel}</span>
            </button>
          `;
        })
        .join("");

      return `
        <div class="slot-group">
          <h4 class="slot-group-title">${period}</h4>
          <div class="slot-grid">${buttons}</div>
        </div>
      `;
    })
    .join("");

  els.slotsContainer.innerHTML = groupsHtml;

  els.slotsContainer.querySelectorAll(".slot-btn:not(:disabled)").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedSlot = { time: btn.dataset.time, label: btn.dataset.label };
      renderSlots(state.slotsData);
      updateSummary();
      showBookingError("");
    });
  });
}

function updateSummary() {
  if (state.selectedDoctor) {
    els.sumDoctor.textContent = state.selectedDoctor.name;
    els.sumDoctor.classList.remove("muted");
    els.sumSpecialty.textContent = state.selectedDoctor.specialty;
    els.sumSpecialty.classList.remove("muted");
    els.sumRoom.textContent = state.selectedDoctor.room;
    els.sumRoom.classList.remove("muted");
    els.sumFee.textContent = formatCurrency(state.selectedDoctor.consultation_fee);
    els.stepBadge1.classList.add("done");
    els.stepBadge1.textContent = "✓";
  } else {
    els.sumDoctor.textContent = "Not selected";
    els.sumDoctor.classList.add("muted");
    els.sumSpecialty.textContent = "—";
    els.sumRoom.textContent = "—";
    els.sumFee.textContent = "—";
    els.stepBadge1.classList.remove("done");
    els.stepBadge1.textContent = "1";
  }

  if (state.selectedDate) {
    els.sumDate.textContent = formatLongDate(state.selectedDate);
    els.sumDate.classList.remove("muted");
  } else {
    els.sumDate.textContent = "Not selected";
    els.sumDate.classList.add("muted");
  }

  if (state.selectedSlot) {
    els.sumSlot.textContent = `${state.selectedSlot.label} (30 min)`;
    els.sumSlot.classList.remove("muted");
    els.stepBadge2.classList.add("done");
    els.stepBadge2.textContent = "✓";
  } else {
    els.sumSlot.textContent = "Not selected";
    els.sumSlot.classList.add("muted");
    els.stepBadge2.classList.remove("done");
    els.stepBadge2.textContent = "2";
  }

  const nameVal = els.fullName.value.trim();
  if (nameVal) {
    els.sumPatient.textContent = nameVal;
    els.sumPatient.classList.remove("muted");
  } else {
    els.sumPatient.textContent = "Not entered";
    els.sumPatient.classList.add("muted");
  }

  const formReady =
    nameVal.length >= 2 &&
    els.phone.value.trim().length >= 7 &&
    els.reason.value.trim().length >= 2;
  els.stepBadge3.classList.toggle("done", formReady);
  els.stepBadge3.textContent = formReady ? "✓" : "3";

  els.sumVisitType.textContent = state.visitType;
}

function statusLabel(status) {
  if (status === "sent") return "Sent";
  if (status === "simulated") return "Ready (Demo)";
  return "Failed";
}

function renderNotificationCards(notifications) {
  const wa = notifications?.whatsapp;
  const sms = notifications?.sms;
  const cards = [];

  if (wa) {
    cards.push(`
      <div class="notif-card whatsapp">
        <div class="notif-header">
          <div class="notif-channel">
            <span class="channel-icon wa" aria-hidden="true">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>
            </span>
            <div>WhatsApp Confirmation<small>To ${escapeHtml(wa.recipient)}</small></div>
          </div>
          <span class="notif-status ${escapeHtml(wa.status)}">${escapeHtml(statusLabel(wa.status))}</span>
        </div>
        <div class="notif-bubble-wrap">
          <pre class="notif-bubble">${escapeHtml(wa.message)}</pre>
        </div>
        <div class="notif-footer">
          <span style="font-size:0.74rem;color:var(--text-subtle);">${wa.status === "sent" ? "Delivered via Twilio" : "Logged in clinic database"}</span>
          ${wa.deep_link ? `<a href="${escapeHtml(wa.deep_link)}" target="_blank" rel="noopener" class="btn btn-wa btn-sm">Open in WhatsApp</a>` : ""}
        </div>
      </div>
    `);
  }

  if (sms) {
    cards.push(`
      <div class="notif-card sms">
        <div class="notif-header">
          <div class="notif-channel">
            <span class="channel-icon sms" aria-hidden="true">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 10h10M7 14h6"/></svg>
            </span>
            <div>SMS Text Confirmation<small>To ${escapeHtml(sms.recipient)}</small></div>
          </div>
          <span class="notif-status ${escapeHtml(sms.status)}">${escapeHtml(statusLabel(sms.status))}</span>
        </div>
        <div class="notif-bubble-wrap">
          <pre class="notif-bubble">${escapeHtml(sms.message)}</pre>
        </div>
        <div class="notif-footer">
          <span style="font-size:0.74rem;color:var(--text-subtle);">${sms.status === "sent" ? "Delivered via Twilio" : "Logged in clinic database"}</span>
          ${sms.deep_link ? `<a href="${escapeHtml(sms.deep_link)}" class="btn btn-sms btn-sm">Open SMS App</a>` : ""}
        </div>
      </div>
    `);
  }

  els.notifGrid.innerHTML = cards.join("");

  const anyDemo = (wa && wa.status === "simulated") || (sms && sms.status === "simulated");
  if (anyDemo) {
    els.notifModeNote.textContent =
      "Demo mode: Automatic background delivery activates once Twilio credentials are set in the server environment (see README). Use the buttons above to open either message right away.";
  } else {
    els.notifModeNote.textContent =
      "Both confirmation messages have been dispatched via Twilio and logged in the clinic database.";
  }
}

function renderConfirmation(appt, notifications) {
  state.lastBooked = appt;
  els.confirmRef.textContent = appt.reference_code;
  const contact = appt.patient.phone || appt.patient.email;
  els.downloadIcsBtn.href = `/api/appointments/${encodeURIComponent(appt.reference_code)}/ics?contact=${encodeURIComponent(contact)}`;

  const details = [
    ["Doctor", appt.doctor.name],
    ["Department", appt.doctor.specialty],
    ["Date", formatLongDate(appt.appointment_date)],
    ["Time Slot", `${appt.slot_label} (${appt.duration_minutes} min)`],
    ["Location", `CareWell Clinic, ${appt.doctor.room}`],
    ["Consultation Fee", formatCurrency(appt.doctor.consultation_fee)],
    ["Patient Name", appt.patient.full_name],
    ["Phone", appt.patient.phone],
    ["Email", appt.patient.email || "—"],
    ["Visit Type", appt.visit_type],
    ["Reason for Visit", appt.reason],
    ["Status", appt.status.replace("_", " ").toUpperCase()],
  ];

  els.confirmDetails.innerHTML = details
    .map(
      ([k, v]) => `
      <div class="detail-item">
        <span class="k">${escapeHtml(k)}</span>
        <span class="v">${escapeHtml(v)}</span>
      </div>
    `
    )
    .join("");

  renderNotificationCards(notifications || {});
  showView("confirmation");
}

function renderLookupCard(appt, notifications = []) {
  const canCancel = appt.status === "confirmed" || appt.status === "checked_in";
  const contact = state.lastLookupContact;
  const icsUrl = `/api/appointments/${encodeURIComponent(appt.reference_code)}/ics?contact=${encodeURIComponent(contact)}`;

  const notifSummary = notifications.length
    ? `<div style="margin-top:12px;font-size:0.8rem;color:var(--text-muted);">
        Confirmations logged: ${notifications.map((n) => `<strong>${escapeHtml(n.channel.toUpperCase())}</strong> (${escapeHtml(statusLabel(n.status))})`).join(" · ")}
      </div>`
    : "";

  els.lookupResult.innerHTML = `
    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:14px;">
      <div>
        <div class="mono">${escapeHtml(appt.reference_code)}</div>
        <strong style="font-size:1.08rem;">${escapeHtml(appt.doctor.name)} — ${escapeHtml(appt.doctor.specialty)}</strong>
      </div>
      <span class="status-badge status-${escapeHtml(appt.status)}">${escapeHtml(appt.status.replace("_", " "))}</span>
    </div>
    <div class="confirm-details" style="margin-bottom:12px;">
      <div class="detail-item"><span class="k">Date</span><span class="v">${escapeHtml(formatLongDate(appt.appointment_date))}</span></div>
      <div class="detail-item"><span class="k">Time Slot</span><span class="v">${escapeHtml(appt.slot_label)}</span></div>
      <div class="detail-item"><span class="k">Patient</span><span class="v">${escapeHtml(appt.patient.full_name)}</span></div>
      <div class="detail-item"><span class="k">Room</span><span class="v">${escapeHtml(appt.doctor.room)}</span></div>
      <div class="detail-item"><span class="k">Visit Type</span><span class="v">${escapeHtml(appt.visit_type)}</span></div>
      <div class="detail-item"><span class="k">Reason</span><span class="v">${escapeHtml(appt.reason)}</span></div>
    </div>
    ${notifSummary}
    <div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:14px;">
      <a href="${icsUrl}" class="btn btn-secondary btn-sm">Download Calendar (.ics)</a>
      ${canCancel ? `<button type="button" class="btn btn-danger btn-sm" id="cancelApptBtn">Cancel Appointment</button>` : ""}
    </div>
  `;
  els.lookupResult.classList.remove("hidden");

  const cancelBtn = document.getElementById("cancelApptBtn");
  if (cancelBtn) {
    cancelBtn.addEventListener("click", async () => {
      if (!confirm("Cancel this appointment? This will immediately release the time slot.")) return;
      cancelBtn.disabled = true;
      cancelBtn.textContent = "Cancelling...";
      try {
        const res = await fetch("/api/appointments/cancel", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reference_code: appt.reference_code, contact }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Could not cancel appointment.");
        showLookupAlert("Appointment cancelled. The time slot is now available again.", "success");
        renderLookupCard(data.appointment, notifications);
        loadSlots();
        fetchOverview();
      } catch (err) {
        showLookupAlert(err.message, "error");
        cancelBtn.disabled = false;
        cancelBtn.textContent = "Cancel Appointment";
      }
    });
  }
}

function showLookupAlert(message, type) {
  if (!message) {
    els.lookupAlert.classList.add("hidden");
    return;
  }
  els.lookupAlert.className = `alert ${type === "success" ? "alert-success" : "alert-error"}`;
  els.lookupAlert.textContent = message;
  els.lookupAlert.classList.remove("hidden");
}

// Event Listeners
els.navBook.addEventListener("click", () => {
  showView("booking");
  scrollToBooking();
});
els.navLookup.addEventListener("click", () => showView("lookup"));
els.heroLookupBtn.addEventListener("click", () => showView("lookup"));
els.footerLookupBtn.addEventListener("click", () => showView("lookup"));

els.grabNextSlotBtn.addEventListener("click", () => {
  const na = state.nextAvailable;
  if (!na) return;
  state.selectedSpecialty = "All";
  renderSpecialtyChips();
  selectDoctor(na.doctor_id, na.date, { time: na.slot_time, label: na.slot_label });
  scrollToBooking();
});

els.datePicker.addEventListener("change", () => {
  if (!els.datePicker.value) return;
  state.selectedDate = els.datePicker.value;
  state.selectedSlot = null;
  els.selectedDateLabel.textContent = formatLongDate(state.selectedDate);
  renderDateStrip();
  updateSummary();
  loadSlots();
});

els.visitTypePills.querySelectorAll(".visit-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    state.visitType = pill.dataset.value;
    els.visitTypePills.querySelectorAll(".visit-pill").forEach((p) => {
      p.classList.toggle("active", p === pill);
    });
    updateSummary();
  });
});

[els.fullName, els.phone, els.reason].forEach((input) => {
  input.addEventListener("input", updateSummary);
});

els.bookingForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  showBookingError("");

  if (!state.selectedDoctor) {
    showBookingError("Please select a doctor first.");
    return;
  }
  if (!state.selectedDate || !state.selectedSlot) {
    showBookingError("Please select an available time slot before confirming.");
    return;
  }

  const payload = {
    doctor_id: state.selectedDoctor.id,
    appointment_date: state.selectedDate,
    slot_time: state.selectedSlot.time,
    full_name: els.fullName.value.trim(),
    phone: els.phone.value.trim(),
    email: els.email.value.trim(),
    age: els.age.value === "" ? null : Number(els.age.value),
    gender: els.gender.value,
    visit_type: state.visitType,
    reason: els.reason.value.trim(),
    notes: els.notes.value.trim(),
  };

  if (payload.full_name.length < 2) {
    showBookingError("Please enter the patient's full name.");
    els.fullName.focus();
    return;
  }
  if (payload.phone.replace(/\D/g, "").length < 7) {
    showBookingError("Please enter a valid mobile number for WhatsApp & SMS confirmation.");
    els.phone.focus();
    return;
  }
  if (payload.reason.length < 2) {
    showBookingError("Please briefly enter the reason for your visit.");
    els.reason.focus();
    return;
  }

  els.confirmBtn.disabled = true;
  els.confirmBtn.textContent = "Confirming & sending messages...";

  try {
    const res = await fetch("/api/appointments", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      if (res.status === 409) {
        state.selectedSlot = null;
        await loadSlots();
        updateSummary();
      }
      throw new Error(data.error || "Could not book appointment.");
    }
    fetchOverview();
    renderConfirmation(data.appointment, data.notifications);
  } catch (err) {
    showBookingError(err.message);
  } finally {
    els.confirmBtn.disabled = false;
    els.confirmBtn.textContent = "Confirm & Send Notification";
  }
});

els.copyRefBtn.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(els.confirmRef.textContent);
    els.copyRefBtn.textContent = "Copied!";
    setTimeout(() => (els.copyRefBtn.textContent = "Copy"), 1800);
  } catch {
    els.copyRefBtn.textContent = "Select & Copy";
  }
});

els.bookAnotherBtn.addEventListener("click", () => {
  els.bookingForm.reset();
  state.selectedSlot = null;
  state.visitType = "New Patient";
  els.visitTypePills.querySelectorAll(".visit-pill").forEach((p) => {
    p.classList.toggle("active", p.dataset.value === "New Patient");
  });
  showBookingError("");
  showView("booking");
  loadSlots();
  fetchOverview();
  updateSummary();
  scrollToBooking();
});

els.lookupForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  showLookupAlert("", "error");
  els.lookupResult.classList.add("hidden");

  const ref = els.lookupRef.value.trim();
  const contact = els.lookupContact.value.trim();
  state.lastLookupContact = contact;

  try {
    const url = `/api/appointments/lookup?reference=${encodeURIComponent(ref)}&contact=${encodeURIComponent(contact)}`;
    const res = await fetch(url);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Appointment not found.");
    renderLookupCard(data.appointment, data.notifications || []);
  } catch (err) {
    showLookupAlert(err.message, "error");
  }
});

// Boot
renderReviews();
fetchOverview();
fetchDoctors().catch((err) => {
  els.doctorGrid.innerHTML = `<div class="empty-state">${escapeHtml(err.message)}</div>`;
});
