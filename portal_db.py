"""Database layer for Patient Portal (auth, prescriptions, next visit) & Live Queue Announcer."""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Any

import requests

import auth
import database as db

ALLOWED_QUEUE_STATUSES = ("waiting", "called", "in_consultation", "completed", "skipped")
UPLOAD_DIR = db.DB_PATH.parent / "uploads" / "medical_files"
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
SUPABASE_STORAGE_BUCKET = "medical-files"


def _supabase_storage_config() -> tuple[str, str] | None:
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    key = (
        os.environ.get("SUPABASE_SECRET_KEY", "").strip()
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    )
    if url and key:
        return url, key
    return None


def _now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def init_portal_tables() -> None:
    """Create patient auth, prescriptions, and active queue tables safely."""
    with db.get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS patient_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id INTEGER NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS patient_sessions (
                token TEXT PRIMARY KEY,
                patient_id INTEGER NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_sessions_patient
                ON patient_sessions(patient_id);

            CREATE TABLE IF NOT EXISTS prescriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                appointment_id INTEGER,
                patient_id INTEGER NOT NULL,
                doctor_id INTEGER NOT NULL,
                diagnosis TEXT NOT NULL,
                medications_json TEXT NOT NULL DEFAULT '[]',
                instructions TEXT NOT NULL DEFAULT '',
                next_visit_date TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE SET NULL,
                FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE,
                FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE RESTRICT
            );

            CREATE INDEX IF NOT EXISTS idx_prescriptions_patient
                ON prescriptions(patient_id);

            CREATE TABLE IF NOT EXISTS queue_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                appointment_id INTEGER NOT NULL UNIQUE,
                doctor_id INTEGER NOT NULL,
                queue_date TEXT NOT NULL,
                token_number INTEGER NOT NULL,
                token_label TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'waiting'
                    CHECK (status IN ('waiting', 'called', 'in_consultation', 'completed', 'skipped')),
                called_at TEXT,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE CASCADE,
                FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE RESTRICT
            );

            CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_doctor_daily_token
                ON queue_entries(doctor_id, queue_date, token_number);

            CREATE INDEX IF NOT EXISTS idx_queue_date_status
                ON queue_entries(queue_date, status);

            CREATE TABLE IF NOT EXISTS medical_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id INTEGER NOT NULL,
                doctor_id INTEGER NOT NULL,
                appointment_id INTEGER,
                title TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'Clinical Photo',
                notes TEXT NOT NULL DEFAULT '',
                file_name TEXT NOT NULL,
                stored_name TEXT NOT NULL UNIQUE,
                mime_type TEXT NOT NULL DEFAULT 'image/jpeg',
                file_size INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE,
                FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE RESTRICT,
                FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_medical_files_patient
                ON medical_files(patient_id);

            CREATE TABLE IF NOT EXISTS staff_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('staff', 'doctor')),
                doctor_id INTEGER UNIQUE,
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS staff_sessions (
                token TEXT PRIMARY KEY,
                account_id INTEGER NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (account_id) REFERENCES staff_accounts(id) ON DELETE CASCADE
            );
            """
        )
        _seed_staff_and_doctor_accounts(conn)


def _seed_staff_and_doctor_accounts(conn: sqlite3.Connection) -> None:
    """Seed default clinic staff & doctor login accounts if none exist yet."""
    count = conn.execute("SELECT COUNT(*) FROM staff_accounts").fetchone()[0]
    if count > 0:
        return

    now_str = _now_iso()
    staff_email = os.environ.get("CAREWELL_STAFF_EMAIL", "staff@carewell.local").strip().lower()
    staff_password = os.environ.get("CAREWELL_STAFF_PASSWORD", "StaffCare@2026")
    s_salt, s_hash = auth.hash_password(staff_password)
    conn.execute(
        """
        INSERT OR IGNORE INTO staff_accounts (
            email, full_name, role, doctor_id, password_salt, password_hash, created_at
        ) VALUES (?, 'Clinic Reception Staff', 'staff', NULL, ?, ?, ?)
        """,
        (staff_email, s_salt, s_hash, now_str),
    )

    default_doc_password = os.environ.get("CAREWELL_DOCTOR_PASSWORD", "DoctorCare@2026")
    doctor_rows = conn.execute("SELECT id, name FROM doctors WHERE is_active = 1 ORDER BY id ASC").fetchall()
    for doc in doctor_rows:
        # e.g., "Dr. Priya Nair" -> "priya.nair@carewell.local"
        parts = [p.lower().strip(".") for p in doc["name"].split() if p.lower().strip(".") != "dr"]
        doc_email = f"{'.'.join(parts)}@carewell.local"
        d_salt, d_hash = auth.hash_password(default_doc_password)
        conn.execute(
            """
            INSERT OR IGNORE INTO staff_accounts (
                email, full_name, role, doctor_id, password_salt, password_hash, created_at
            ) VALUES (?, ?, 'doctor', ?, ?, ?, ?)
            """,
            (doc_email, doc["name"], int(doc["id"]), d_salt, d_hash, now_str),
        )


# ---------------------------------------------------------------------------
# 1. Patient Account Registration, Login & Sessions
# ---------------------------------------------------------------------------

def register_patient_account(payload: dict[str, Any]) -> dict[str, Any]:
    """Create a login account and link to an existing patient record if one matches."""
    full_name = str(payload.get("full_name", "")).strip()
    phone = str(payload.get("phone", "")).strip()
    email = str(payload.get("email", "")).strip().lower()
    password = str(payload.get("password", ""))
    gender = str(payload.get("gender", "Prefer not to say")).strip() or "Prefer not to say"

    age_raw = payload.get("age")
    age = int(age_raw) if age_raw not in (None, "") else None

    if len(full_name) < 2:
        raise ValueError("Full name is required.")
    if len("".join(ch for ch in phone if ch.isdigit())) < 7:
        raise ValueError("Valid phone number is required.")
    if "@" not in email or "." not in email.split("@")[-1]:
        raise ValueError("Valid email address is required.")
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")

    salt_hex, hash_hex = auth.hash_password(password)
    now_str = _now_iso()

    with db.get_connection() as conn:
        # Check if email already registered
        exists = conn.execute(
            "SELECT id FROM patient_accounts WHERE LOWER(email) = ?", (email,)
        ).fetchone()
        if exists:
            raise FileExistsError("An account with this email already exists.")

        # Reuse existing patient record if phone matches so booking history carries over
        norm_phone = "".join(ch for ch in phone if ch.isdigit())
        patient_id = None
        rows = conn.execute("SELECT id, phone FROM patients").fetchall()
        for r in rows:
            r_digits = "".join(ch for ch in r["phone"] if ch.isdigit())
            if r_digits and r_digits[-7:] == norm_phone[-7:]:
                patient_id = int(r["id"])
                break

        if patient_id is None:
            cur = conn.execute(
                """
                INSERT INTO patients (full_name, phone, email, age, gender, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (full_name, phone, email, age, gender, now_str, now_str),
            )
            patient_id = int(cur.lastrowid)
        else:
            existing_acct = conn.execute(
                "SELECT id FROM patient_accounts WHERE patient_id = ?", (patient_id,)
            ).fetchone()
            if existing_acct:
                raise FileExistsError("An account is already linked to this patient phone number.")
            conn.execute(
                "UPDATE patients SET email = ?, updated_at = ? WHERE id = ?",
                (email, now_str, patient_id),
            )

        conn.execute(
            """
            INSERT INTO patient_accounts (patient_id, email, password_salt, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (patient_id, email, salt_hex, hash_hex, now_str),
        )

        token, expires_at = auth.generate_session_token()
        conn.execute(
            """
            INSERT INTO patient_sessions (token, patient_id, expires_at, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (token, patient_id, expires_at, now_str),
        )

    return {"patient_id": patient_id, "email": email, "token": token, "expires_at": expires_at}


def login_patient(email: str, password: str) -> dict[str, Any]:
    email_clean = email.strip().lower()
    if not email_clean or not password:
        raise ValueError("Email and password are required.")

    with db.get_connection() as conn:
        acct = conn.execute(
            "SELECT * FROM patient_accounts WHERE LOWER(email) = ?", (email_clean,)
        ).fetchone()
        if not acct or not auth.verify_password(
            password, acct["password_salt"], acct["password_hash"]
        ):
            raise PermissionError("Invalid email or password.")

        token, expires_at = auth.generate_session_token()
        conn.execute(
            """
            INSERT INTO patient_sessions (token, patient_id, expires_at, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (token, acct["patient_id"], expires_at, _now_iso()),
        )

    return {
        "patient_id": int(acct["patient_id"]),
        "email": acct["email"],
        "token": token,
        "expires_at": expires_at,
    }


def get_patient_id_by_token(token: str | None) -> int | None:
    if not token:
        return None
    with db.get_connection() as conn:
        row = conn.execute(
            "SELECT patient_id, expires_at FROM patient_sessions WHERE token = ?",
            (token,),
        ).fetchone()
        if not row:
            return None
        if row["expires_at"] < _now_iso():
            conn.execute("DELETE FROM patient_sessions WHERE token = ?", (token,))
            return None
        return int(row["patient_id"])


def logout_token(token: str | None) -> None:
    if not token:
        return
    with db.get_connection() as conn:
        conn.execute("DELETE FROM patient_sessions WHERE token = ?", (token,))


# ---------------------------------------------------------------------------
# 2. Prescriptions & Patient Portal Dashboard Data
# ---------------------------------------------------------------------------

def create_prescription(payload: dict[str, Any]) -> dict[str, Any]:
    """Store a doctor's prescription and optional next visit date."""
    try:
        patient_id = int(payload["patient_id"])
        doctor_id = int(payload["doctor_id"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("Valid 'patient_id' and 'doctor_id' are required.")

    appointment_id = payload.get("appointment_id")
    if appointment_id not in (None, ""):
        appointment_id = int(appointment_id)
    else:
        appointment_id = None

    diagnosis = str(payload.get("diagnosis", "")).strip()
    if len(diagnosis) < 2:
        raise ValueError("Diagnosis is required.")

    medications = payload.get("medications") or []
    if not isinstance(medications, list):
        raise ValueError("'medications' must be a list of objects.")

    instructions = str(payload.get("instructions", "")).strip()
    next_visit_date = str(payload.get("next_visit_date") or "").strip() or None
    if next_visit_date:
        date.fromisoformat(next_visit_date)  # Validate YYYY-MM-DD

    now_str = _now_iso()
    with db.get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO prescriptions (
                appointment_id, patient_id, doctor_id, diagnosis,
                medications_json, instructions, next_visit_date, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                appointment_id,
                patient_id,
                doctor_id,
                diagnosis,
                json.dumps(medications),
                instructions,
                next_visit_date,
                now_str,
            ),
        )
        rx_id = int(cur.lastrowid)

        row = conn.execute(
            """
            SELECT pr.*, d.name AS doctor_name, d.specialty AS doctor_specialty
            FROM prescriptions pr
            JOIN doctors d ON d.id = pr.doctor_id
            WHERE pr.id = ?
            """,
            (rx_id,),
        ).fetchone()

    return _row_to_prescription(row)


def _row_to_prescription(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "appointment_id": row["appointment_id"],
        "patient_id": row["patient_id"],
        "doctor_id": row["doctor_id"],
        "doctor_name": row["doctor_name"],
        "doctor_specialty": row["doctor_specialty"],
        "diagnosis": row["diagnosis"],
        "medications": json.loads(row["medications_json"] or "[]"),
        "instructions": row["instructions"],
        "next_visit_date": row["next_visit_date"],
        "created_at": row["created_at"],
    }


def get_patient_portal_data(patient_id: int) -> dict[str, Any]:
    """Return profile, appointments, prescriptions, and next visit for logged-in patient."""
    today_str = date.today().isoformat()

    with db.get_connection() as conn:
        patient_row = conn.execute(
            "SELECT id, full_name, phone, email, age, gender, created_at FROM patients WHERE id = ?",
            (patient_id,),
        ).fetchone()
        if not patient_row:
            raise LookupError("Patient record not found.")

        appt_rows = conn.execute(
            db._appointment_select_sql()
            + " WHERE a.patient_id = ? ORDER BY a.appointment_date DESC, a.slot_time DESC",
            (patient_id,),
        ).fetchall()
        appointments = [db._row_to_appointment(r) for r in appt_rows]

        rx_rows = conn.execute(
            """
            SELECT pr.*, d.name AS doctor_name, d.specialty AS doctor_specialty
            FROM prescriptions pr
            JOIN doctors d ON d.id = pr.doctor_id
            WHERE pr.patient_id = ?
            ORDER BY pr.created_at DESC, pr.id DESC
            """,
            (patient_id,),
        ).fetchall()
        prescriptions = [_row_to_prescription(r) for r in rx_rows]

    # Compute next visit from earliest upcoming appointment OR latest prescription follow-up
    upcoming = [
        a
        for a in appointments
        if a["appointment_date"] >= today_str and a["status"] in ("confirmed", "checked_in")
    ]
    upcoming.sort(key=lambda a: (a["appointment_date"], a["slot_time"]))

    next_appointment = upcoming[0] if upcoming else None
    next_rx_date = next(
        (rx["next_visit_date"] for rx in prescriptions if rx["next_visit_date"] and rx["next_visit_date"] >= today_str),
        None,
    )

    return {
        "patient": dict(patient_row),
        "next_visit": {
            "upcoming_appointment": next_appointment,
            "recommended_follow_up_date": next_rx_date,
        },
        "appointments": appointments,
        "prescriptions": prescriptions,
    }


# ---------------------------------------------------------------------------
# 3. Live Queue Announcer (Waiting Room Display)
# ---------------------------------------------------------------------------

def _token_prefix(specialty: str) -> str:
    return (specialty[:1] or "Q").upper()


def check_in_to_queue(appointment_id: int) -> dict[str, Any]:
    """Assign the next sequential daily token for that doctor and mark appointment checked_in."""
    now_str = _now_iso()
    with db.get_connection() as conn:
        appt = conn.execute(
            """
            SELECT a.id, a.doctor_id, a.appointment_date, a.status, d.specialty
            FROM appointments a
            JOIN doctors d ON d.id = a.doctor_id
            WHERE a.id = ?
            """,
            (appointment_id,),
        ).fetchone()
        if not appt:
            raise LookupError("Appointment not found.")
        if appt["status"] == "cancelled":
            raise ValueError("Cannot check in a cancelled appointment.")

        existing = conn.execute(
            "SELECT * FROM queue_entries WHERE appointment_id = ?", (appointment_id,)
        ).fetchone()
        if existing:
            return _fetch_queue_entry(conn, int(existing["id"]))

        last_num = conn.execute(
            """
            SELECT COALESCE(MAX(token_number), 0)
            FROM queue_entries
            WHERE doctor_id = ? AND queue_date = ?
            """,
            (appt["doctor_id"], appt["appointment_date"]),
        ).fetchone()[0]

        next_num = int(last_num) + 1
        token_label = f"{_token_prefix(appt['specialty'])}-{next_num:02d}"

        cur = conn.execute(
            """
            INSERT INTO queue_entries (
                appointment_id, doctor_id, queue_date, token_number,
                token_label, status, called_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'waiting', NULL, ?)
            """,
            (appointment_id, appt["doctor_id"], appt["appointment_date"], next_num, token_label, now_str),
        )
        conn.execute(
            "UPDATE appointments SET status = 'checked_in', updated_at = ? WHERE id = ?",
            (now_str, appointment_id),
        )
        return _fetch_queue_entry(conn, int(cur.lastrowid))


def _fetch_queue_entry(conn: sqlite3.Connection, queue_id: int) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT
            q.*,
            a.reference_code, a.slot_time, a.duration_minutes,
            p.full_name AS patient_name,
            d.name AS doctor_name, d.specialty AS doctor_specialty, d.room AS doctor_room
        FROM queue_entries q
        JOIN appointments a ON a.id = q.appointment_id
        JOIN patients p ON p.id = a.patient_id
        JOIN doctors d ON d.id = q.doctor_id
        WHERE q.id = ?
        """,
        (queue_id,),
    ).fetchone()
    return dict(row)


def update_queue_status(queue_id: int, new_status: str) -> dict[str, Any]:
    if new_status not in ALLOWED_QUEUE_STATUSES:
        raise ValueError(f"Status must be one of: {', '.join(ALLOWED_QUEUE_STATUSES)}")
    now_str = _now_iso()

    with db.get_connection() as conn:
        row = conn.execute("SELECT * FROM queue_entries WHERE id = ?", (queue_id,)).fetchone()
        if not row:
            raise LookupError("Queue entry not found.")

        called_at = now_str if new_status == "called" else row["called_at"]
        conn.execute(
            """
            UPDATE queue_entries
            SET status = ?, called_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_status, called_at, now_str, queue_id),
        )

        # Keep appointment status in sync when consultation finishes
        if new_status == "completed":
            conn.execute(
                "UPDATE appointments SET status = 'completed', updated_at = ? WHERE id = ?",
                (now_str, row["appointment_id"]),
            )
        return _fetch_queue_entry(conn, queue_id)


def get_active_queue(
    doctor_id: int | None = None,
    queue_date: str | None = None,
) -> dict[str, Any]:
    """Return live announcer board: now serving, called next, and waiting queue with ETA."""
    target_date = queue_date or date.today().isoformat()
    clauses = ["q.queue_date = ?"]
    params: list[Any] = [target_date]
    if doctor_id:
        clauses.append("q.doctor_id = ?")
        params.append(doctor_id)

    where_sql = " AND ".join(clauses)
    with db.get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT
                q.id, q.token_number, q.token_label, q.status, q.called_at, q.updated_at,
                a.reference_code, a.slot_time, a.duration_minutes,
                p.full_name AS patient_name,
                d.id AS doctor_id, d.name AS doctor_name, d.specialty AS doctor_specialty, d.room AS doctor_room
            FROM queue_entries q
            JOIN appointments a ON a.id = q.appointment_id
            JOIN patients p ON p.id = a.patient_id
            JOIN doctors d ON d.id = q.doctor_id
            WHERE {where_sql}
            ORDER BY q.token_number ASC
            """,
            params,
        ).fetchall()

    now_serving = []
    called_next = []
    waiting = []
    completed_count = 0

    for r in rows:
        item = dict(r)
        # Mask full last name for waiting-room TV privacy (e.g. "Riya D.")
        parts = item["patient_name"].split()
        item["display_name"] = f"{parts[0]} {parts[-1][0]}." if len(parts) > 1 else parts[0]

        if item["status"] == "in_consultation":
            now_serving.append(item)
        elif item["status"] == "called":
            called_next.append(item)
        elif item["status"] == "waiting":
            item["estimated_wait_minutes"] = len(waiting) * int(item["duration_minutes"])
            waiting.append(item)
        elif item["status"] == "completed":
            completed_count += 1

    return {
        "queue_date": target_date,
        "now_serving": now_serving,
        "called_next": called_next,
        "waiting": waiting,
        "counts": {
            "in_consultation": len(now_serving),
            "called": len(called_next),
            "waiting": len(waiting),
            "completed": completed_count,
        },
    }


# ---------------------------------------------------------------------------
# 4. Doctor Portal: Medical Files, Last/Next Visit & Photo Uploads
# ---------------------------------------------------------------------------

def _split_last_and_next_visit(
    appointments: list[dict[str, Any]],
    prescriptions: list[dict[str, Any]],
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    today_str = date.today().isoformat()

    past_visits = [
        a
        for a in appointments
        if a["status"] == "completed"
        or (a["appointment_date"] < today_str and a["status"] != "cancelled")
    ]
    past_visits.sort(key=lambda a: (a["appointment_date"], a["slot_time"]), reverse=True)
    last_visit = past_visits[0] if past_visits else None

    upcoming = [
        a
        for a in appointments
        if a["appointment_date"] >= today_str and a["status"] in ("confirmed", "checked_in")
    ]
    upcoming.sort(key=lambda a: (a["appointment_date"], a["slot_time"]))
    upcoming_appt = upcoming[0] if upcoming else None

    follow_up_date = next(
        (
            rx["next_visit_date"]
            for rx in prescriptions
            if rx["next_visit_date"] and rx["next_visit_date"] >= today_str
        ),
        None,
    )
    return last_visit, {
        "upcoming_appointment": upcoming_appt,
        "recommended_follow_up_date": follow_up_date,
    }


def list_doctor_patients(
    doctor_id: int | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    """List patients with their last visit, next visit, prescription count, and photo count."""
    today_str = date.today().isoformat()
    clauses: list[str] = []
    params: list[Any] = []

    if doctor_id:
        clauses.append(
            """
            (
                EXISTS (SELECT 1 FROM appointments a2 WHERE a2.patient_id = p.id AND a2.doctor_id = ?)
                OR EXISTS (SELECT 1 FROM prescriptions pr2 WHERE pr2.patient_id = p.id AND pr2.doctor_id = ?)
            )
            """
        )
        params.extend([doctor_id, doctor_id])

    if search and search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(p.full_name LIKE ? OR p.phone LIKE ? OR p.email LIKE ?)")
        params.extend([like, like, like])

    where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""

    with db.get_connection() as conn:
        patient_rows = conn.execute(
            f"""
            SELECT p.id, p.full_name, p.phone, p.email, p.age, p.gender, p.created_at
            FROM patients p
            {where_sql}
            ORDER BY p.updated_at DESC, p.id DESC
            """,
            params,
        ).fetchall()

        results: list[dict[str, Any]] = []
        for p in patient_rows:
            pid = int(p["id"])
            last_row = conn.execute(
                """
                SELECT appointment_date, slot_time, reason, status
                FROM appointments
                WHERE patient_id = ?
                  AND status != 'cancelled'
                  AND (status = 'completed' OR appointment_date < ?)
                ORDER BY appointment_date DESC, slot_time DESC
                LIMIT 1
                """,
                (pid, today_str),
            ).fetchone()

            next_row = conn.execute(
                """
                SELECT appointment_date, slot_time, status
                FROM appointments
                WHERE patient_id = ?
                  AND appointment_date >= ?
                  AND status IN ('confirmed', 'checked_in')
                ORDER BY appointment_date ASC, slot_time ASC
                LIMIT 1
                """,
                (pid, today_str),
            ).fetchone()

            next_rx_row = conn.execute(
                """
                SELECT next_visit_date
                FROM prescriptions
                WHERE patient_id = ? AND next_visit_date IS NOT NULL AND next_visit_date >= ?
                ORDER BY created_at DESC, id DESC
                LIMIT 1
                """,
                (pid, today_str),
            ).fetchone()

            rx_count = conn.execute(
                "SELECT COUNT(*) FROM prescriptions WHERE patient_id = ?", (pid,)
            ).fetchone()[0]
            photo_count = conn.execute(
                "SELECT COUNT(*) FROM medical_files WHERE patient_id = ?", (pid,)
            ).fetchone()[0]

            results.append(
                {
                    "id": pid,
                    "full_name": p["full_name"],
                    "phone": p["phone"],
                    "email": p["email"],
                    "age": p["age"],
                    "gender": p["gender"],
                    "last_visit_date": last_row["appointment_date"] if last_row else None,
                    "next_visit_date": (
                        next_row["appointment_date"]
                        if next_row
                        else (next_rx_row["next_visit_date"] if next_rx_row else None)
                    ),
                    "prescription_count": rx_count,
                    "photo_count": photo_count,
                }
            )
    return results


def _row_to_medical_file(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "patient_id": row["patient_id"],
        "doctor_id": row["doctor_id"],
        "doctor_name": row["doctor_name"],
        "appointment_id": row["appointment_id"],
        "title": row["title"],
        "category": row["category"],
        "notes": row["notes"],
        "file_name": row["file_name"],
        "mime_type": row["mime_type"],
        "file_size": row["file_size"],
        "url": f"/api/medical-files/{row['id']}/view",
        "created_at": row["created_at"],
    }


def get_patient_medical_file(patient_id: int) -> dict[str, Any]:
    """Return full medical file for a patient: profile, last/next visit, visits, prescriptions, photos."""
    with db.get_connection() as conn:
        patient_row = conn.execute(
            "SELECT id, full_name, phone, email, age, gender, created_at FROM patients WHERE id = ?",
            (patient_id,),
        ).fetchone()
        if not patient_row:
            raise LookupError("Patient not found.")

        appt_rows = conn.execute(
            db._appointment_select_sql()
            + " WHERE a.patient_id = ? ORDER BY a.appointment_date DESC, a.slot_time DESC",
            (patient_id,),
        ).fetchall()
        appointments = [db._row_to_appointment(r) for r in appt_rows]

        rx_rows = conn.execute(
            """
            SELECT pr.*, d.name AS doctor_name, d.specialty AS doctor_specialty
            FROM prescriptions pr
            JOIN doctors d ON d.id = pr.doctor_id
            WHERE pr.patient_id = ?
            ORDER BY pr.created_at DESC, pr.id DESC
            """,
            (patient_id,),
        ).fetchall()
        prescriptions = [_row_to_prescription(r) for r in rx_rows]

        file_rows = conn.execute(
            """
            SELECT mf.*, d.name AS doctor_name
            FROM medical_files mf
            JOIN doctors d ON d.id = mf.doctor_id
            WHERE mf.patient_id = ?
            ORDER BY mf.created_at DESC, mf.id DESC
            """,
            (patient_id,),
        ).fetchall()
        medical_files = [_row_to_medical_file(r) for r in file_rows]

    last_visit, next_visit = _split_last_and_next_visit(appointments, prescriptions)

    return {
        "patient": dict(patient_row),
        "last_visit": last_visit,
        "next_visit": next_visit,
        "appointments": appointments,
        "prescriptions": prescriptions,
        "medical_files": medical_files,
    }


def save_medical_file(
    patient_id: int,
    doctor_id: int,
    title: str,
    category: str,
    notes: str,
    original_filename: str,
    mime_type: str,
    content_bytes: bytes,
    appointment_id: int | None = None,
) -> dict[str, Any]:
    """Validate and persist an uploaded medical photo to disk and SQLite."""
    ext = Path(original_filename or "").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("Only JPG, PNG, WEBP, or GIF image files are allowed.")
    if not content_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(content_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("Image file must be 10 MB or smaller.")

    clean_title = (title or "").strip() or Path(original_filename).stem or "Medical Photo"
    clean_category = (category or "").strip() or "Clinical Photo"
    stored_name = f"p{patient_id}_{secrets.token_hex(12)}{ext}"

    sb = _supabase_storage_config()
    dest_path: Path | None = None
    if sb:
        sb_url, sb_key = sb
        upload_url = f"{sb_url}/storage/v1/object/{SUPABASE_STORAGE_BUCKET}/{stored_name}"
        resp = requests.post(
            upload_url,
            headers={
                "Authorization": f"Bearer {sb_key}",
                "apikey": sb_key,
                "Content-Type": mime_type or "image/jpeg",
                "x-upsert": "false",
            },
            data=content_bytes,
            timeout=20,
        )
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"Supabase Storage upload failed: {resp.text}")
    else:
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        dest_path = UPLOAD_DIR / stored_name
        dest_path.write_bytes(content_bytes)

    now_str = _now_iso()
    with db.get_connection() as conn:
        patient_exists = conn.execute("SELECT id FROM patients WHERE id = ?", (patient_id,)).fetchone()
        if not patient_exists:
            if dest_path is not None:
                dest_path.unlink(missing_ok=True)
            raise LookupError("Patient not found.")

        cur = conn.execute(
            """
            INSERT INTO medical_files (
                patient_id, doctor_id, appointment_id, title, category,
                notes, file_name, stored_name, mime_type, file_size, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_id,
                doctor_id,
                appointment_id,
                clean_title,
                clean_category,
                (notes or "").strip(),
                Path(original_filename).name,
                stored_name,
                mime_type or "image/jpeg",
                len(content_bytes),
                now_str,
            ),
        )
        file_id = int(cur.lastrowid)
        row = conn.execute(
            """
            SELECT mf.*, d.name AS doctor_name
            FROM medical_files mf
            JOIN doctors d ON d.id = mf.doctor_id
            WHERE mf.id = ?
            """,
            (file_id,),
        ).fetchone()
    return _row_to_medical_file(row)


def get_medical_file_content(file_id: int) -> tuple[bytes | Path, str, bool]:
    """Return (bytes_or_path, mime_type, is_bytes)."""
    with db.get_connection() as conn:
        row = conn.execute(
            "SELECT stored_name, mime_type FROM medical_files WHERE id = ?", (file_id,)
        ).fetchone()
    if not row:
        raise LookupError("Medical file not found.")

    sb = _supabase_storage_config()
    if sb:
        sb_url, sb_key = sb
        dl_url = f"{sb_url}/storage/v1/object/{SUPABASE_STORAGE_BUCKET}/{row['stored_name']}"
        resp = requests.get(
            dl_url,
            headers={"Authorization": f"Bearer {sb_key}", "apikey": sb_key},
            timeout=20,
        )
        if resp.status_code != 200:
            raise LookupError("Medical file not found in cloud storage.")
        return resp.content, row["mime_type"], True

    path = (UPLOAD_DIR / row["stored_name"]).resolve()
    if not path.is_relative_to(UPLOAD_DIR.resolve()) or not path.exists():
        raise LookupError("Uploaded file is missing on disk.")
    return path, row["mime_type"], False


def delete_medical_file(file_id: int) -> None:
    with db.get_connection() as conn:
        row = conn.execute(
            "SELECT stored_name FROM medical_files WHERE id = ?", (file_id,)
        ).fetchone()
        if not row:
            raise LookupError("Medical file not found.")
        conn.execute("DELETE FROM medical_files WHERE id = ?", (file_id,))

    sb = _supabase_storage_config()
    if sb:
        sb_url, sb_key = sb
        del_url = f"{sb_url}/storage/v1/object/{SUPABASE_STORAGE_BUCKET}/{row['stored_name']}"
        requests.delete(
            del_url,
            headers={"Authorization": f"Bearer {sb_key}", "apikey": sb_key},
            timeout=15,
        )
    else:
        path = UPLOAD_DIR / row["stored_name"]
        if path.exists():
            path.unlink()


# ---------------------------------------------------------------------------
# 5. Staff & Doctor Authentication
# ---------------------------------------------------------------------------

def login_staff_or_doctor(email: str, password: str, required_role: str | None = None) -> dict[str, Any]:
    email_clean = (email or "").strip().lower()
    if not email_clean or not password:
        raise ValueError("Email and password are required.")

    with db.get_connection() as conn:
        acct = conn.execute(
            """
            SELECT sa.*, d.specialty AS doctor_specialty, d.room AS doctor_room
            FROM staff_accounts sa
            LEFT JOIN doctors d ON d.id = sa.doctor_id
            WHERE LOWER(sa.email) = ? AND sa.is_active = 1
            """,
            (email_clean,),
        ).fetchone()

        if not acct or not auth.verify_password(
            password, acct["password_salt"], acct["password_hash"]
        ):
            raise PermissionError("Invalid email or password.")

        if required_role and acct["role"] != required_role:
            raise PermissionError(
                f"This portal requires a {required_role} account."
            )

        token, expires_at = auth.generate_session_token()
        conn.execute(
            """
            INSERT INTO staff_sessions (token, account_id, expires_at, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (token, int(acct["id"]), expires_at, _now_iso()),
        )

    return {
        "account_id": int(acct["id"]),
        "email": acct["email"],
        "full_name": acct["full_name"],
        "role": acct["role"],
        "doctor_id": acct["doctor_id"],
        "doctor_specialty": acct["doctor_specialty"],
        "doctor_room": acct["doctor_room"],
        "token": token,
        "expires_at": expires_at,
    }


def get_staff_session(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    with db.get_connection() as conn:
        row = conn.execute(
            """
            SELECT ss.expires_at, sa.id AS account_id, sa.email, sa.full_name,
                   sa.role, sa.doctor_id, d.specialty AS doctor_specialty, d.room AS doctor_room
            FROM staff_sessions ss
            JOIN staff_accounts sa ON sa.id = ss.account_id
            LEFT JOIN doctors d ON d.id = sa.doctor_id
            WHERE ss.token = ? AND sa.is_active = 1
            """,
            (token,),
        ).fetchone()
        if not row:
            return None
        if row["expires_at"] < _now_iso():
            conn.execute("DELETE FROM staff_sessions WHERE token = ?", (token,))
            return None
    return {
        "account_id": int(row["account_id"]),
        "email": row["email"],
        "full_name": row["full_name"],
        "role": row["role"],
        "doctor_id": row["doctor_id"],
        "doctor_specialty": row["doctor_specialty"],
        "doctor_room": row["doctor_room"],
    }


def logout_staff_token(token: str | None) -> None:
    if not token:
        return
    with db.get_connection() as conn:
        conn.execute("DELETE FROM staff_sessions WHERE token = ?", (token,))