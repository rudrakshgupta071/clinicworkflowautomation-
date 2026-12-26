"""Database layer for Patient Portal (auth, prescriptions, next visit) & Live Queue Announcer."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime
from typing import Any

import auth
import database as db

ALLOWED_QUEUE_STATUSES = ("waiting", "called", "in_consultation", "completed", "skipped")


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
            """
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