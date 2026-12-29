"""Generate formatted multi-sheet Excel (.xlsx) workbooks from clinic data."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

import database as db


def _style_sheet(ws: Any, headers: list[str], rows: list[list[Any]]) -> None:
    ws.append(headers)
    header_fill = PatternFill(start_color="0F766E", end_color="0F766E", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")

    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for row in rows:
        ws.append(row)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(1, len(rows) + 1)}"

    for col_idx in range(1, len(headers) + 1):
        max_len = len(str(headers[col_idx - 1]))
        for r_idx in range(2, len(rows) + 2):
            val = ws.cell(row=r_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, min(len(str(val)), 48))
        ws.column_dimensions[get_column_letter(col_idx)].width = max_len + 4


def build_clinic_workbook() -> Workbook:
    """Build an Excel workbook with Appointments, Patients, and Prescriptions sheets."""
    wb = Workbook()

    # 1. Appointments sheet
    ws_appts = wb.active
    ws_appts.title = "Appointments"
    appointments = db.list_appointments()
    appt_rows = [
        [
            a["reference_code"],
            a["status"],
            a["appointment_date"],
            a["slot_label"],
            a["doctor"]["name"],
            a["doctor"]["specialty"],
            a["doctor"]["room"],
            a["doctor"]["consultation_fee"],
            a["patient"]["full_name"],
            a["patient"]["phone"],
            a["patient"]["email"],
            a["patient"]["age"] if a["patient"]["age"] is not None else "",
            a["patient"]["gender"],
            a["visit_type"],
            a["reason"],
            a["notes"],
            a["created_at"],
        ]
        for a in appointments
    ]
    _style_sheet(
        ws_appts,
        [
            "Reference Code",
            "Status",
            "Date",
            "Time",
            "Doctor",
            "Specialty",
            "Room",
            "Fee",
            "Patient Name",
            "Phone",
            "Email",
            "Age",
            "Gender",
            "Visit Type",
            "Reason",
            "Notes",
            "Booked At",
        ],
        appt_rows,
    )

    # 2. Patients sheet
    ws_patients = wb.create_sheet("Patients")
    patients = db.list_patients()
    patient_rows = [
        [
            p["id"],
            p["full_name"],
            p["phone"],
            p["email"],
            p["age"] if p["age"] is not None else "",
            p["gender"],
            p["active_appointments"],
            p["total_appointments"],
            p["last_appointment_date"] or "",
            p["created_at"],
        ]
        for p in patients
    ]
    _style_sheet(
        ws_patients,
        [
            "Patient ID",
            "Full Name",
            "Phone",
            "Email",
            "Age",
            "Gender",
            "Active Appointments",
            "Total Appointments",
            "Last Visit Date",
            "Registered At",
        ],
        patient_rows,
    )

    # 3. Prescriptions sheet
    ws_rx = wb.create_sheet("Prescriptions")
    rx_rows: list[list[Any]] = []
    with db.get_connection() as conn:
        rows = conn.execute(
            """
            SELECT pr.id, p.full_name AS patient_name, p.phone AS patient_phone,
                   d.name AS doctor_name, d.specialty AS doctor_specialty,
                   pr.diagnosis, pr.medications_json, pr.instructions,
                   pr.next_visit_date, pr.created_at
            FROM prescriptions pr
            JOIN patients p ON p.id = pr.patient_id
            JOIN doctors d ON d.id = pr.doctor_id
            ORDER BY pr.created_at DESC, pr.id DESC
            """
        ).fetchall()
    for r in rows:
        meds = json.loads(r["medications_json"] or "[]")
        meds_text = "; ".join(
            f"{m.get('name', '')} ({m.get('dosage', '')}, {m.get('frequency', '')}, {m.get('duration', '')})"
            for m in meds
        )
        rx_rows.append(
            [
                r["id"],
                r["patient_name"],
                r["patient_phone"],
                r["doctor_name"],
                r["doctor_specialty"],
                r["diagnosis"],
                meds_text,
                r["instructions"],
                r["next_visit_date"] or "",
                r["created_at"],
            ]
        )
    _style_sheet(
        ws_rx,
        [
            "Rx ID",
            "Patient Name",
            "Phone",
            "Doctor",
            "Specialty",
            "Diagnosis",
            "Medications",
            "Instructions",
            "Next Visit Date",
            "Prescribed At",
        ],
        rx_rows,
    )

    return wb


def workbook_to_bytes() -> bytes:
    wb = build_clinic_workbook()
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def save_workbook_to_path(dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    wb = build_clinic_workbook()
    # Write to a temp file first so Excel doesn't see a half-written file
    tmp_path = dest.with_suffix(".tmp.xlsx")
    wb.save(str(tmp_path))
    tmp_path.replace(dest)
    return dest
