"""SQLite database layer for CareWell Clinic appointment scheduling."""

from __future__ import annotations

import csv
import io
import os
import secrets
import sqlite3
import string
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Iterator

import pg_compat

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("CLINIC_DB_PATH", str(BASE_DIR / "clinic.db")))

ALLOWED_STATUSES = ("confirmed", "checked_in", "completed", "cancelled")
ALLOWED_VISIT_TYPES = ("New Patient", "Follow-up", "Routine Checkup", "Urgent Care")
ALLOWED_GENDERS = ("Female", "Male", "Other", "Prefer not to say")

SEED_DOCTORS = [
    {
        "name": "Dr. Priya Nair",
        "specialty": "General Medicine",
        "qualification": "MBBS, MD (Internal Medicine)",
        "experience_years": 11,
        "consultation_fee": 600,
        "room": "Room 101",
        "bio": "Primary care, preventive health checks, diabetes and hypertension management.",
        "slot_duration": 30,
        "work_days": "0,1,2,3,4,5",  # Mon-Sat (Python weekday: Mon=0..Sun=6)
        "start_hour": 9,
        "start_minute": 0,
        "end_hour": 17,
        "end_minute": 0,
        "break_start": "13:00",
        "break_end": "14:00",
        "avatar_initials": "PN",
        "accent_color": "#0d9488",
    },
    {
        "name": "Dr. Rohan Mehta",
        "specialty": "Dental Care",
        "qualification": "BDS, MDS (Prosthodontics)",
        "experience_years": 9,
        "consultation_fee": 750,
        "room": "Room 204",
        "bio": "Preventive dentistry, painless root canal care, crowns, and cosmetic restoration.",
        "slot_duration": 30,
        "work_days": "0,1,2,3,4,5",
        "start_hour": 10,
        "start_minute": 0,
        "end_hour": 18,
        "end_minute": 0,
        "break_start": "13:30",
        "break_end": "14:30",
        "avatar_initials": "RM",
        "accent_color": "#0284c7",
    },
    {
        "name": "Dr. Ananya Verma",
        "specialty": "Pediatrics",
        "qualification": "MBBS, DCH, DNB (Pediatrics)",
        "experience_years": 8,
        "consultation_fee": 700,
        "room": "Room 108",
        "bio": "Newborn care, immunizations, growth monitoring, and childhood illness management.",
        "slot_duration": 30,
        "work_days": "0,1,2,3,4",
        "start_hour": 9,
        "start_minute": 30,
        "end_hour": 16,
        "end_minute": 30,
        "break_start": "13:00",
        "break_end": "14:00",
        "avatar_initials": "AV",
        "accent_color": "#7c3aed",
    },
    {
        "name": "Dr. Vikram Rao",
        "specialty": "Cardiology",
        "qualification": "MBBS, MD, DM (Cardiology)",
        "experience_years": 15,
        "consultation_fee": 1200,
        "room": "Room 302",
        "bio": "Cardiac risk assessment, ECG reviews, blood pressure and lipid management.",
        "slot_duration": 30,
        "work_days": "0,2,4,5",
        "start_hour": 10,
        "start_minute": 0,
        "end_hour": 16,
        "end_minute": 0,
        "break_start": "13:00",
        "break_end": "13:30",
        "avatar_initials": "VR",
        "accent_color": "#e11d48",
    },
    {
        "name": "Dr. Sneha Kapoor",
        "specialty": "Dermatology",
        "qualification": "MBBS, MD (Dermatology)",
        "experience_years": 7,
        "consultation_fee": 850,
        "room": "Room 210",
        "bio": "Skin allergy evaluation, acne treatment, scalp health, and clinical dermatology.",
        "slot_duration": 30,
        "work_days": "1,2,3,4,5",
        "start_hour": 11,
        "start_minute": 0,
        "end_hour": 19,
        "end_minute": 0,
        "break_start": "14:00",
        "break_end": "15:00",
        "avatar_initials": "SK",
        "accent_color": "#d97706",
    },
]


def _now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def _format_display_time(hhmm: str) -> str:
    hour, minute = map(int, hhmm.split(":"))
    suffix = "AM" if hour < 12 else "PM"
    display_hour = hour % 12 or 12
    return f"{display_hour}:{minute:02d} {suffix}"


def _slot_period(hhmm: str) -> str:
    hour = int(hhmm.split(":")[0])
    if hour < 12:
        return "Morning"
    if hour < 17:
        return "Afternoon"
    return "Evening"


def _generate_reference_code(appt_date: str) -> str:
    date_part = appt_date.replace("-", "")
    alphabet = string.ascii_uppercase + string.digits
    token = "".join(secrets.choice(alphabet) for _ in range(4))
    return f"CW-{date_part}-{token}"


@contextmanager
def get_connection() -> Iterator[Any]:
    if pg_compat.is_postgres():
        conn = pg_compat.open_postgres_connection()
    else:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create schema and seed initial doctors and sample appointments if empty."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS doctors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                specialty TEXT NOT NULL,
                qualification TEXT NOT NULL,
                experience_years INTEGER NOT NULL DEFAULT 5,
                consultation_fee INTEGER NOT NULL DEFAULT 500,
                room TEXT NOT NULL DEFAULT 'Room 101',
                bio TEXT NOT NULL DEFAULT '',
                slot_duration INTEGER NOT NULL DEFAULT 30,
                work_days TEXT NOT NULL DEFAULT '0,1,2,3,4,5',
                start_hour INTEGER NOT NULL DEFAULT 9,
                start_minute INTEGER NOT NULL DEFAULT 0,
                end_hour INTEGER NOT NULL DEFAULT 17,
                end_minute INTEGER NOT NULL DEFAULT 0,
                break_start TEXT,
                break_end TEXT,
                avatar_initials TEXT NOT NULL DEFAULT 'DR',
                accent_color TEXT NOT NULL DEFAULT '#0d9488',
                is_active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                email TEXT NOT NULL DEFAULT '',
                age INTEGER,
                gender TEXT NOT NULL DEFAULT 'Prefer not to say',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_patients_phone ON patients(phone);
            CREATE INDEX IF NOT EXISTS idx_patients_email ON patients(email);

            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reference_code TEXT NOT NULL UNIQUE,
                patient_id INTEGER NOT NULL,
                doctor_id INTEGER NOT NULL,
                appointment_date TEXT NOT NULL,
                slot_time TEXT NOT NULL,
                duration_minutes INTEGER NOT NULL DEFAULT 30,
                visit_type TEXT NOT NULL DEFAULT 'New Patient',
                reason TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'confirmed'
                    CHECK (status IN ('confirmed', 'checked_in', 'completed', 'cancelled')),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE RESTRICT,
                FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE RESTRICT
            );

            CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_active_slot
                ON appointments(doctor_id, appointment_date, slot_time)
                WHERE status != 'cancelled';

            CREATE INDEX IF NOT EXISTS idx_appointments_date
                ON appointments(appointment_date);
            CREATE INDEX IF NOT EXISTS idx_appointments_patient
                ON appointments(patient_id);

            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                appointment_id INTEGER NOT NULL,
                channel TEXT NOT NULL CHECK (channel IN ('whatsapp', 'sms')),
                recipient TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('sent', 'simulated', 'failed')),
                provider TEXT NOT NULL DEFAULT 'demo',
                provider_sid TEXT NOT NULL DEFAULT '',
                error TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_notifications_appointment
                ON notifications(appointment_id);
            """
        )

        doctor_count = conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0]
        if doctor_count == 0:
            for doc in SEED_DOCTORS:
                conn.execute(
                    """
                    INSERT INTO doctors (
                        name, specialty, qualification, experience_years,
                        consultation_fee, room, bio, slot_duration, work_days,
                        start_hour, start_minute, end_hour, end_minute,
                        break_start, break_end, avatar_initials, accent_color
                    ) VALUES (
                        :name, :specialty, :qualification, :experience_years,
                        :consultation_fee, :room, :bio, :slot_duration, :work_days,
                        :start_hour, :start_minute, :end_hour, :end_minute,
                        :break_start, :break_end, :avatar_initials, :accent_color
                    )
                    """,
                    doc,
                )

        # Seed a few demo bookings so users immediately see both booked and available slots
        appt_count = conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
        if appt_count == 0:
            _seed_sample_appointments(conn)


def _seed_sample_appointments(conn: sqlite3.Connection) -> None:
    now_str = _now_iso()
    today = date.today()

    def next_workday(doctor_row: sqlite3.Row, start_offset: int = 0) -> str:
        allowed = {int(d) for d in doctor_row["work_days"].split(",") if d.strip()}
        candidate = today + timedelta(days=start_offset)
        for _ in range(14):
            if candidate.weekday() in allowed:
                return candidate.isoformat()
            candidate += timedelta(days=1)
        return today.isoformat()

    doctors = conn.execute("SELECT * FROM doctors ORDER BY id ASC").fetchall()
    if len(doctors) < 2:
        return

    sample_patients = [
        ("Aarav Sharma", "+91 98765 43210", "aarav.sharma@example.com", 34, "Male"),
        ("Meera Iyer", "+91 98111 22334", "meera.iyer@example.com", 29, "Female"),
        ("Kabir Patel", "+91 99000 55667", "kabir.patel@example.com", 41, "Male"),
    ]
    patient_ids: list[int] = []
    for full_name, phone, email, age, gender in sample_patients:
        cur = conn.execute(
            """
            INSERT INTO patients (full_name, phone, email, age, gender, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (full_name, phone, email, age, gender, now_str, now_str),
        )
        patient_ids.append(int(cur.lastrowid))

    doc1_day = next_workday(doctors[0], 0)
    doc2_day = next_workday(doctors[1], 0)
    doc1_tomorrow = next_workday(doctors[0], 1)

    samples = [
        (patient_ids[0], doctors[0]["id"], doc1_day, "10:00", "Follow-up", "Blood pressure review"),
        (patient_ids[1], doctors[0]["id"], doc1_day, "11:30", "Routine Checkup", "Annual wellness check"),
        (patient_ids[2], doctors[0]["id"], doc1_tomorrow, "09:30", "New Patient", "Seasonal flu symptoms"),
        (patient_ids[1], doctors[1]["id"], doc2_day, "11:00", "Routine Checkup", "Dental scaling and check"),
    ]
    for patient_id, doctor_id, appt_date, slot_time, visit_type, reason in samples:
        ref = _generate_reference_code(appt_date)
        conn.execute(
            """
            INSERT OR IGNORE INTO appointments (
                reference_code, patient_id, doctor_id, appointment_date,
                slot_time, duration_minutes, visit_type, reason, notes,
                status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 30, ?, ?, '', 'confirmed', ?, ?)
            """,
            (ref, patient_id, doctor_id, appt_date, slot_time, visit_type, reason, now_str, now_str),
        )


def _row_to_doctor(row: sqlite3.Row) -> dict[str, Any]:
    work_days = [int(d) for d in row["work_days"].split(",") if d.strip()]
    day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    return {
        "id": row["id"],
        "name": row["name"],
        "specialty": row["specialty"],
        "qualification": row["qualification"],
        "experience_years": row["experience_years"],
        "consultation_fee": row["consultation_fee"],
        "room": row["room"],
        "bio": row["bio"],
        "slot_duration": row["slot_duration"],
        "work_days": work_days,
        "work_days_label": ", ".join(day_names[d] for d in work_days),
        "start_time": f"{row['start_hour']:02d}:{row['start_minute']:02d}",
        "end_time": f"{row['end_hour']:02d}:{row['end_minute']:02d}",
        "break_start": row["break_start"],
        "break_end": row["break_end"],
        "avatar_initials": row["avatar_initials"],
        "accent_color": row["accent_color"],
    }


def list_doctors(specialty: str | None = None) -> list[dict[str, Any]]:
    with get_connection() as conn:
        if specialty and specialty != "All":
            rows = conn.execute(
                "SELECT * FROM doctors WHERE is_active = 1 AND specialty = ? ORDER BY id ASC",
                (specialty,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM doctors WHERE is_active = 1 ORDER BY id ASC"
            ).fetchall()
    return [_row_to_doctor(r) for r in rows]


def _generate_candidate_slots(doctor_row: sqlite3.Row) -> list[str]:
    duration = int(doctor_row["slot_duration"])
    start_dt = datetime.combine(
        date.today(), time(doctor_row["start_hour"], doctor_row["start_minute"])
    )
    end_dt = datetime.combine(
        date.today(), time(doctor_row["end_hour"], doctor_row["end_minute"])
    )

    break_start = None
    break_end = None
    if doctor_row["break_start"] and doctor_row["break_end"]:
        bs_h, bs_m = map(int, doctor_row["break_start"].split(":"))
        be_h, be_m = map(int, doctor_row["break_end"].split(":"))
        break_start = datetime.combine(date.today(), time(bs_h, bs_m))
        break_end = datetime.combine(date.today(), time(be_h, be_m))

    slots: list[str] = []
    cursor = start_dt
    while cursor + timedelta(minutes=duration) <= end_dt:
        slot_end = cursor + timedelta(minutes=duration)
        in_break = (
            break_start is not None
            and break_end is not None
            and cursor < break_end
            and slot_end > break_start
        )
        if not in_break:
            slots.append(cursor.strftime("%H:%M"))
        cursor += timedelta(minutes=duration)
    return slots


def get_available_slots(doctor_id: int, appt_date_str: str) -> dict[str, Any]:
    target_date = date.fromisoformat(appt_date_str)
    today = date.today()
    now_dt = datetime.now()

    with get_connection() as conn:
        doc = conn.execute(
            "SELECT * FROM doctors WHERE id = ? AND is_active = 1", (doctor_id,)
        ).fetchone()
        if not doc:
            raise LookupError("Doctor not found.")

        work_days = {int(d) for d in doc["work_days"].split(",") if d.strip()}
        is_working_day = target_date.weekday() in work_days
        is_past_date = target_date < today

        booked_rows = conn.execute(
            """
            SELECT slot_time FROM appointments
            WHERE doctor_id = ? AND appointment_date = ? AND status != 'cancelled'
            """,
            (doctor_id, appt_date_str),
        ).fetchall()
        booked_set = {row["slot_time"] for row in booked_rows}

    raw_slots = _generate_candidate_slots(doc) if (is_working_day and not is_past_date) else []
    slots: list[dict[str, Any]] = []
    available_count = 0

    for hhmm in raw_slots:
        slot_h, slot_m = map(int, hhmm.split(":"))
        slot_dt = datetime.combine(target_date, time(slot_h, slot_m))
        is_past_slot = target_date == today and slot_dt <= now_dt
        is_booked = hhmm in booked_set

        if is_booked:
            state = "booked"
        elif is_past_slot:
            state = "past"
        else:
            state = "available"
            available_count += 1

        slots.append(
            {
                "time": hhmm,
                "label": _format_display_time(hhmm),
                "period": _slot_period(hhmm),
                "status": state,
                "available": state == "available",
            }
        )

    message = ""
    if is_past_date:
        message = "This date has already passed. Please choose today or a future date."
    elif not is_working_day:
        doc_info = _row_to_doctor(doc)
        message = f"{doc['name']} is unavailable on {target_date.strftime('%A')}s. Available: {doc_info['work_days_label']}."

    return {
        "doctor_id": doctor_id,
        "doctor_name": doc["name"],
        "date": appt_date_str,
        "is_working_day": is_working_day,
        "is_past_date": is_past_date,
        "message": message,
        "available_count": available_count,
        "total_count": len(slots),
        "booked_count": len(booked_set),
        "slots": slots,
    }


def _find_or_create_patient(
    conn: sqlite3.Connection,
    full_name: str,
    phone: str,
    email: str,
    age: int | None,
    gender: str,
) -> int:
    normalized_phone = "".join(ch for ch in phone if ch.isdigit())
    now_str = _now_iso()

    existing = None
    if normalized_phone:
        rows = conn.execute(
            "SELECT * FROM patients WHERE LOWER(full_name) = LOWER(?)",
            (full_name,),
        ).fetchall()
        for row in rows:
            row_digits = "".join(ch for ch in row["phone"] if ch.isdigit())
            if row_digits and row_digits == normalized_phone:
                existing = row
                break

    if existing:
        conn.execute(
            """
            UPDATE patients
            SET phone = ?, email = ?, age = ?, gender = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                phone,
                email or existing["email"],
                age if age is not None else existing["age"],
                gender or existing["gender"],
                now_str,
                existing["id"],
            ),
        )
        return int(existing["id"])

    cur = conn.execute(
        """
        INSERT INTO patients (full_name, phone, email, age, gender, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (full_name, phone, email, age, gender, now_str, now_str),
    )
    return int(cur.lastrowid)


def _appointment_select_sql() -> str:
    return """
        SELECT
            a.id,
            a.reference_code,
            a.appointment_date,
            a.slot_time,
            a.duration_minutes,
            a.visit_type,
            a.reason,
            a.notes,
            a.status,
            a.created_at,
            a.updated_at,
            p.id AS patient_id,
            p.full_name AS patient_name,
            p.phone AS patient_phone,
            p.email AS patient_email,
            p.age AS patient_age,
            p.gender AS patient_gender,
            d.id AS doctor_id,
            d.name AS doctor_name,
            d.specialty AS doctor_specialty,
            d.room AS doctor_room,
            d.consultation_fee AS consultation_fee,
            d.avatar_initials AS doctor_initials,
            d.accent_color AS doctor_color
        FROM appointments a
        JOIN patients p ON p.id = a.patient_id
        JOIN doctors d ON d.id = a.doctor_id
    """


def _row_to_appointment(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "reference_code": row["reference_code"],
        "appointment_date": row["appointment_date"],
        "slot_time": row["slot_time"],
        "slot_label": _format_display_time(row["slot_time"]),
        "duration_minutes": row["duration_minutes"],
        "visit_type": row["visit_type"],
        "reason": row["reason"],
        "notes": row["notes"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "patient": {
            "id": row["patient_id"],
            "full_name": row["patient_name"],
            "phone": row["patient_phone"],
            "email": row["patient_email"],
            "age": row["patient_age"],
            "gender": row["patient_gender"],
        },
        "doctor": {
            "id": row["doctor_id"],
            "name": row["doctor_name"],
            "specialty": row["doctor_specialty"],
            "room": row["doctor_room"],
            "consultation_fee": row["consultation_fee"],
            "avatar_initials": row["doctor_initials"],
            "accent_color": row["doctor_color"],
        },
    }


def create_appointment(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and atomically insert patient + appointment into SQLite."""
    full_name = str(payload.get("full_name", "")).strip()
    phone = str(payload.get("phone", "")).strip()
    email = str(payload.get("email", "")).strip()
    gender = str(payload.get("gender", "Prefer not to say")).strip() or "Prefer not to say"
    visit_type = str(payload.get("visit_type", "New Patient")).strip() or "New Patient"
    reason = str(payload.get("reason", "")).strip()
    notes = str(payload.get("notes", "")).strip()
    appt_date_str = str(payload.get("appointment_date", "")).strip()
    slot_time = str(payload.get("slot_time", "")).strip()

    try:
        doctor_id = int(payload.get("doctor_id"))
    except (TypeError, ValueError):
        raise ValueError("Please select a valid doctor.")

    age_raw = payload.get("age")
    age: int | None = None
    if age_raw not in (None, ""):
        try:
            age = int(age_raw)
        except (TypeError, ValueError):
            raise ValueError("Age must be a valid number.")
        if not (0 <= age <= 120):
            raise ValueError("Age must be between 0 and 120.")

    if len(full_name) < 2:
        raise ValueError("Please enter the patient's full name.")
    phone_digits = "".join(ch for ch in phone if ch.isdigit())
    if len(phone_digits) < 7:
        raise ValueError("Please enter a valid phone number.")
    if email and ("@" not in email or "." not in email.split("@")[-1]):
        raise ValueError("Please enter a valid email address.")
    if gender not in ALLOWED_GENDERS:
        gender = "Prefer not to say"
    if visit_type not in ALLOWED_VISIT_TYPES:
        visit_type = "New Patient"
    if len(reason) < 2:
        raise ValueError("Please briefly describe the reason for your visit.")

    try:
        target_date = date.fromisoformat(appt_date_str)
    except ValueError:
        raise ValueError("Please choose a valid appointment date.")

    if target_date < date.today():
        raise ValueError("Appointment date cannot be in the past.")

    # Verify slot belongs to doctor's schedule and is in the future
    slot_info = get_available_slots(doctor_id, appt_date_str)
    if not slot_info["is_working_day"]:
        raise ValueError(slot_info["message"] or "Selected doctor is not available on this date.")

    matched = next((s for s in slot_info["slots"] if s["time"] == slot_time), None)
    if not matched:
        raise ValueError("Selected time slot is outside the doctor's schedule.")
    if matched["status"] == "past":
        raise ValueError("Selected time slot has already passed. Please pick a later slot.")
    if matched["status"] == "booked":
        raise FileExistsError("That time slot was just booked by another patient. Please pick another slot.")

    now_str = _now_iso()
    with get_connection() as conn:
        doc = conn.execute("SELECT slot_duration FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
        if not doc:
            raise LookupError("Doctor not found.")

        patient_id = _find_or_create_patient(conn, full_name, phone, email, age, gender)

        # Retry reference code generation in the rare event of a collision
        appt_id = None
        for _ in range(5):
            reference_code = _generate_reference_code(appt_date_str)
            try:
                cur = conn.execute(
                    """
                    INSERT INTO appointments (
                        reference_code, patient_id, doctor_id, appointment_date,
                        slot_time, duration_minutes, visit_type, reason, notes,
                        status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'confirmed', ?, ?)
                    """,
                    (
                        reference_code,
                        patient_id,
                        doctor_id,
                        appt_date_str,
                        slot_time,
                        int(doc["slot_duration"]),
                        visit_type,
                        reason,
                        notes,
                        now_str,
                        now_str,
                    ),
                )
                appt_id = int(cur.lastrowid)
                break
            except pg_compat.INTEGRITY_ERRORS as exc:
                msg = str(exc).lower()
                if "idx_unique_active_slot" in msg or "appointment_date" in msg or "slot_time" in msg:
                    raise FileExistsError(
                        "That time slot was just booked by another patient. Please select a different slot."
                    ) from exc
                # Likely a reference_code collision; retry
                continue

        if appt_id is None:
            raise RuntimeError("Could not generate a unique booking reference. Please try again.")

        row = conn.execute(
            _appointment_select_sql() + " WHERE a.id = ?", (appt_id,)
        ).fetchone()
    return _row_to_appointment(row)


def lookup_appointment(reference_code: str, contact: str) -> dict[str, Any] | None:
    ref = reference_code.strip().upper()
    contact_clean = contact.strip()
    contact_digits = "".join(ch for ch in contact_clean if ch.isdigit())
    if not ref or not contact_clean:
        return None

    with get_connection() as conn:
        row = conn.execute(
            _appointment_select_sql() + " WHERE UPPER(a.reference_code) = ?",
            (ref,),
        ).fetchone()
    if not row:
        return None

    stored_phone_digits = "".join(ch for ch in row["patient_phone"] if ch.isdigit())
    phone_matches = bool(contact_digits and len(contact_digits) >= 4 and stored_phone_digits.endswith(contact_digits[-7:]))
    email_matches = bool(row["patient_email"] and row["patient_email"].lower() == contact_clean.lower())
    if not (phone_matches or email_matches):
        return None
    return _row_to_appointment(row)


def cancel_appointment_by_reference(reference_code: str, contact: str) -> dict[str, Any]:
    appt = lookup_appointment(reference_code, contact)
    if not appt:
        raise LookupError("No matching appointment found. Check your reference code and phone/email.")
    if appt["status"] == "cancelled":
        return appt
    if appt["status"] == "completed":
        raise ValueError("Completed appointments cannot be cancelled.")

    with get_connection() as conn:
        conn.execute(
            "UPDATE appointments SET status = 'cancelled', updated_at = ? WHERE id = ?",
            (_now_iso(), appt["id"]),
        )
        row = conn.execute(
            _appointment_select_sql() + " WHERE a.id = ?", (appt["id"],)
        ).fetchone()
    return _row_to_appointment(row)


def list_appointments(
    date_filter: str | None = None,
    doctor_id: int | None = None,
    status: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if date_filter:
        clauses.append("a.appointment_date = ?")
        params.append(date_filter)
    if doctor_id:
        clauses.append("a.doctor_id = ?")
        params.append(doctor_id)
    if status and status != "all":
        clauses.append("a.status = ?")
        params.append(status)
    if search:
        like = f"%{search.strip()}%"
        clauses.append(
            "(a.reference_code LIKE ? OR p.full_name LIKE ? OR p.phone LIKE ? OR p.email LIKE ? OR a.reason LIKE ?)"
        )
        params.extend([like, like, like, like, like])

    where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    order_sql = " ORDER BY a.appointment_date ASC, a.slot_time ASC, a.id DESC"

    with get_connection() as conn:
        rows = conn.execute(_appointment_select_sql() + where_sql + order_sql, params).fetchall()
    return [_row_to_appointment(r) for r in rows]


def update_appointment_status(appointment_id: int, new_status: str) -> dict[str, Any]:
    if new_status not in ALLOWED_STATUSES:
        raise ValueError(f"Status must be one of: {', '.join(ALLOWED_STATUSES)}")
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM appointments WHERE id = ?", (appointment_id,)
        ).fetchone()
        if not existing:
            raise LookupError("Appointment not found.")
        conn.execute(
            "UPDATE appointments SET status = ?, updated_at = ? WHERE id = ?",
            (new_status, _now_iso(), appointment_id),
        )
        row = conn.execute(
            _appointment_select_sql() + " WHERE a.id = ?", (appointment_id,)
        ).fetchone()
    return _row_to_appointment(row)


def list_patients(search: str | None = None) -> list[dict[str, Any]]:
    params: list[Any] = []
    where_sql = ""
    if search:
        like = f"%{search.strip()}%"
        where_sql = " WHERE p.full_name LIKE ? OR p.phone LIKE ? OR p.email LIKE ?"
        params = [like, like, like]

    query = f"""
        SELECT
            p.id,
            p.full_name,
            p.phone,
            p.email,
            p.age,
            p.gender,
            p.created_at,
            COUNT(a.id) AS total_appointments,
            SUM(CASE WHEN a.status != 'cancelled' THEN 1 ELSE 0 END) AS active_appointments,
            MAX(a.appointment_date) AS last_appointment_date
        FROM patients p
        LEFT JOIN appointments a ON a.patient_id = p.id
        {where_sql}
        GROUP BY p.id
        ORDER BY p.created_at DESC, p.id DESC
    """
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [
        {
            "id": r["id"],
            "full_name": r["full_name"],
            "phone": r["phone"],
            "email": r["email"],
            "age": r["age"],
            "gender": r["gender"],
            "created_at": r["created_at"],
            "total_appointments": r["total_appointments"],
            "active_appointments": r["active_appointments"] or 0,
            "last_appointment_date": r["last_appointment_date"],
        }
        for r in rows
    ]


def get_dashboard_stats() -> dict[str, Any]:
    today_str = date.today().isoformat()
    with get_connection() as conn:
        total_appointments = conn.execute(
            "SELECT COUNT(*) FROM appointments WHERE status != 'cancelled'"
        ).fetchone()[0]
        today_appointments = conn.execute(
            "SELECT COUNT(*) FROM appointments WHERE appointment_date = ? AND status != 'cancelled'",
            (today_str,),
        ).fetchone()[0]
        upcoming_appointments = conn.execute(
            "SELECT COUNT(*) FROM appointments WHERE appointment_date >= ? AND status IN ('confirmed', 'checked_in')",
            (today_str,),
        ).fetchone()[0]
        total_patients = conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
        cancelled_count = conn.execute(
            "SELECT COUNT(*) FROM appointments WHERE status = 'cancelled'"
        ).fetchone()[0]
        doctors = conn.execute("SELECT id FROM doctors WHERE is_active = 1").fetchall()

    available_today = 0
    for doc in doctors:
        info = get_available_slots(int(doc["id"]), today_str)
        available_today += info["available_count"]

    return {
        "today_date": today_str,
        "today_appointments": today_appointments,
        "upcoming_appointments": upcoming_appointments,
        "available_slots_today": available_today,
        "total_patients": total_patients,
        "total_appointments": total_appointments,
        "cancelled_count": cancelled_count,
    }


def save_notification_log(appointment_id: int, record: dict[str, Any]) -> None:
    """Persist a WhatsApp or SMS confirmation delivery record in SQLite."""
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO notifications (
                appointment_id, channel, recipient, message,
                status, provider, provider_sid, error, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                appointment_id,
                record["channel"],
                record["recipient"],
                record["message"],
                record["status"],
                record["provider"],
                record.get("provider_sid", ""),
                record.get("error", ""),
                record.get("sent_at") or _now_iso(),
            ),
        )


def get_notifications_for_appointment(appointment_id: int) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, channel, recipient, message, status, provider, provider_sid, error, created_at
            FROM notifications
            WHERE appointment_id = ?
            ORDER BY id ASC
            """,
            (appointment_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_public_overview() -> dict[str, Any]:
    """Lightweight live availability summary for the public landing page."""
    today = date.today()
    doctors = list_doctors()
    open_today = 0
    next_available: dict[str, Any] | None = None

    for doc in doctors:
        info = get_available_slots(doc["id"], today.isoformat())
        open_today += info["available_count"]
        if next_available is None and info["available_count"] > 0:
            first_slot = next(s for s in info["slots"] if s["available"])
            next_available = {
                "doctor_id": doc["id"],
                "doctor_name": doc["name"],
                "specialty": doc["specialty"],
                "date": today.isoformat(),
                "slot_time": first_slot["time"],
                "slot_label": first_slot["label"],
            }

    if next_available is None:
        for offset in range(1, 8):
            d_str = (today + timedelta(days=offset)).isoformat()
            for doc in doctors:
                info = get_available_slots(doc["id"], d_str)
                if info["available_count"] > 0:
                    first_slot = next(s for s in info["slots"] if s["available"])
                    next_available = {
                        "doctor_id": doc["id"],
                        "doctor_name": doc["name"],
                        "specialty": doc["specialty"],
                        "date": d_str,
                        "slot_time": first_slot["time"],
                        "slot_label": first_slot["label"],
                    }
                    break
            if next_available:
                break

    return {
        "doctor_count": len(doctors),
        "open_slots_today": open_today,
        "today_date": today.isoformat(),
        "next_available": next_available,
    }


def export_appointments_csv() -> str:
    appointments = list_appointments()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Reference Code",
            "Status",
            "Date",
            "Time",
            "Doctor",
            "Specialty",
            "Room",
            "Consultation Fee",
            "Patient Name",
            "Phone",
            "Email",
            "Age",
            "Gender",
            "Visit Type",
            "Reason",
            "Notes",
            "Booked At",
        ]
    )
    for appt in appointments:
        writer.writerow(
            [
                appt["reference_code"],
                appt["status"],
                appt["appointment_date"],
                appt["slot_label"],
                appt["doctor"]["name"],
                appt["doctor"]["specialty"],
                appt["doctor"]["room"],
                appt["doctor"]["consultation_fee"],
                appt["patient"]["full_name"],
                appt["patient"]["phone"],
                appt["patient"]["email"],
                appt["patient"]["age"] if appt["patient"]["age"] is not None else "",
                appt["patient"]["gender"],
                appt["visit_type"],
                appt["reason"],
                appt["notes"],
                appt["created_at"],
            ]
        )
    return output.getvalue()
