"""Starlette web server for CareWell Clinic Appointment Booking."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, AsyncIterator

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

import auth
import database as db
import excel_export
import notifications as notifier
import portal_db
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


async def home_page(_request: Request) -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


async def admin_page(_request: Request) -> FileResponse:
    return FileResponse(STATIC_DIR / "admin.html")


async def patient_page(_request: Request) -> FileResponse:
    return FileResponse(STATIC_DIR / "patient.html")


async def queue_page(_request: Request) -> FileResponse:
    return FileResponse(STATIC_DIR / "queue.html")


async def doctor_page(_request: Request) -> FileResponse:
    return FileResponse(STATIC_DIR / "doctor.html")


async def api_health(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "database": str(db.DB_PATH.name)})


async def api_notifications_status(_request: Request) -> JSONResponse:
    return JSONResponse(notifier.get_notification_config_status())


async def api_notifications_test(request: Request) -> JSONResponse:
    payload = await request.json()
    phone = str(payload.get("phone", "")).strip()
    if len("".join(ch for ch in phone if ch.isdigit())) < 7:
        return JSONResponse({"error": "Provide a valid 'phone' number."}, status_code=400)
    sample_appt = {
        "reference_code": "CW-TEST-0001",
        "appointment_date": date.today().isoformat(),
        "slot_label": "10:30 AM",
        "duration_minutes": 30,
        "visit_type": "Test Message",
        "patient": {"full_name": "Test Patient", "phone": phone},
        "doctor": {
            "name": "Dr. Priya Nair",
            "specialty": "General Medicine",
            "room": "Room 101",
            "consultation_fee": 600,
        },
    }
    results = notifier.send_booking_confirmations(sample_appt)
    return JSONResponse({"results": results})


async def api_overview(_request: Request) -> JSONResponse:
    return JSONResponse(db.get_public_overview())


async def api_doctors(request: Request) -> JSONResponse:
    specialty = request.query_params.get("specialty")
    doctors = db.list_doctors(specialty=specialty)
    specialties = sorted({d["specialty"] for d in db.list_doctors()})
    return JSONResponse({"doctors": doctors, "specialties": specialties})


async def api_slots(request: Request) -> JSONResponse:
    doctor_id_raw = request.query_params.get("doctor_id")
    appt_date = request.query_params.get("date")
    if not doctor_id_raw or not appt_date:
        return JSONResponse(
            {"error": "Both 'doctor_id' and 'date' query parameters are required."},
            status_code=400,
        )
    try:
        doctor_id = int(doctor_id_raw)
        date.fromisoformat(appt_date)
    except ValueError:
        return JSONResponse(
            {"error": "Invalid 'doctor_id' or 'date' format (expected YYYY-MM-DD)."},
            status_code=400,
        )
    try:
        data = db.get_available_slots(doctor_id, appt_date)
    except LookupError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    return JSONResponse(data)


async def api_create_appointment(request: Request) -> JSONResponse:
    try:
        payload: dict[str, Any] = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON request body."}, status_code=400)

    try:
        appointment = db.create_appointment(payload)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except LookupError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    except FileExistsError as exc:
        return JSONResponse({"error": str(exc)}, status_code=409)
    except Exception as exc:
        return JSONResponse({"error": f"Could not save appointment: {exc}"}, status_code=500)

    # Dispatch WhatsApp and SMS confirmation messages and log them in SQLite
    confirmations = notifier.send_booking_confirmations(appointment)
    for record in confirmations.values():
        try:
            db.save_notification_log(appointment["id"], record)
        except Exception:
            pass

    return JSONResponse(
        {"appointment": appointment, "notifications": confirmations},
        status_code=201,
    )


async def api_lookup_appointment(request: Request) -> JSONResponse:
    ref = request.query_params.get("reference", "")
    contact = request.query_params.get("contact", "")
    if not ref or not contact:
        return JSONResponse(
            {"error": "Please provide both your booking reference code and phone number or email."},
            status_code=400,
        )
    appointment = db.lookup_appointment(ref, contact)
    if not appointment:
        return JSONResponse(
            {"error": "No matching appointment found. Please verify your reference code and contact details."},
            status_code=404,
        )
    logs = db.get_notifications_for_appointment(appointment["id"])
    return JSONResponse({"appointment": appointment, "notifications": logs})


async def api_cancel_by_reference(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON request body."}, status_code=400)

    ref = str(payload.get("reference_code", ""))
    contact = str(payload.get("contact", ""))
    try:
        appointment = db.cancel_appointment_by_reference(ref, contact)
    except LookupError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse({"appointment": appointment})


async def api_appointment_ics(request: Request) -> Response:
    ref = request.path_params["reference"]
    contact = request.query_params.get("contact", "")
    appt = db.lookup_appointment(ref, contact)
    if not appt:
        return JSONResponse({"error": "Appointment not found."}, status_code=404)

    start_dt = datetime.strptime(
        f"{appt['appointment_date']} {appt['slot_time']}", "%Y-%m-%d %H:%M"
    )
    end_dt = start_dt + timedelta(minutes=int(appt["duration_minutes"]))
    fmt = "%Y%m%dT%H%M%S"
    uid = f"{appt['reference_code']}@carewellclinic.local"
    summary = f"Clinic Appointment — {appt['doctor']['name']} ({appt['doctor']['specialty']})"
    description = (
        f"Reference: {appt['reference_code']}\\n"
        f"Patient: {appt['patient']['full_name']}\\n"
        f"Visit Type: {appt['visit_type']}\\n"
        f"Reason: {appt['reason']}"
    )
    location = f"CareWell Clinic, {appt['doctor']['room']}"

    ics_body = "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//CareWell Clinic//Appointment Booking//EN",
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime(fmt)}Z",
            f"DTSTART:{start_dt.strftime(fmt)}",
            f"DTEND:{end_dt.strftime(fmt)}",
            f"SUMMARY:{summary}",
            f"DESCRIPTION:{description}",
            f"LOCATION:{location}",
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    )
    return Response(
        content=ics_body,
        media_type="text/calendar",
        headers={
            "Content-Disposition": f'attachment; filename="{appt["reference_code"]}.ics"'
        },
    )


def _require_staff_or_doctor(
    request: Request,
    allowed_roles: tuple[str, ...],
) -> tuple[dict[str, Any] | None, JSONResponse | None]:
    token = auth.extract_session_token(request, cookie_name=auth.STAFF_SESSION_COOKIE_NAME)
    session = portal_db.get_staff_session(token)
    if not session:
        return None, JSONResponse({"error": "Authentication required."}, status_code=401)
    if session["role"] not in allowed_roles:
        return None, JSONResponse(
            {"error": f"Access restricted to: {', '.join(allowed_roles)}."},
            status_code=403,
        )
    return session, None


async def api_admin_stats(request: Request) -> JSONResponse:
    _, err = _require_staff_or_doctor(request, ("staff",))
    if err:
        return err
    return JSONResponse(db.get_dashboard_stats())


async def api_admin_appointments(request: Request) -> JSONResponse:
    _, err = _require_staff_or_doctor(request, ("staff",))
    if err:
        return err
    date_filter = request.query_params.get("date") or None
    doctor_id_raw = request.query_params.get("doctor_id")
    doctor_id = int(doctor_id_raw) if doctor_id_raw and doctor_id_raw.isdigit() else None
    status = request.query_params.get("status") or None
    search = request.query_params.get("search") or None

    appointments = db.list_appointments(
        date_filter=date_filter,
        doctor_id=doctor_id,
        status=status,
        search=search,
    )
    return JSONResponse({"appointments": appointments})


async def api_admin_update_status(request: Request) -> JSONResponse:
    _, err = _require_staff_or_doctor(request, ("staff",))
    if err:
        return err
    appt_id = int(request.path_params["appointment_id"])
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON request body."}, status_code=400)

    new_status = str(payload.get("status", "")).strip()
    try:
        appointment = db.update_appointment_status(appt_id, new_status)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except LookupError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    return JSONResponse({"appointment": appointment})


async def api_admin_patients(request: Request) -> JSONResponse:
    _, err = _require_staff_or_doctor(request, ("staff",))
    if err:
        return err
    search = request.query_params.get("search") or None
    patients = db.list_patients(search=search)
    return JSONResponse({"patients": patients})


async def api_admin_export_csv(request: Request) -> Response:
    _, err = _require_staff_or_doctor(request, ("staff",))
    if err:
        return err
    csv_text = db.export_appointments_csv()
    filename = f"carewell_appointments_{date.today().isoformat()}.csv"
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


async def api_admin_export_xlsx(request: Request) -> Response:
    _, err = _require_staff_or_doctor(request, ("staff",))
    if err:
        return err
    xlsx_bytes = excel_export.workbook_to_bytes()
    filename = f"carewell_clinic_{date.today().isoformat()}.xlsx"
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

def _set_session_cookie(response: JSONResponse, token: str) -> JSONResponse:
    response.set_cookie(
        key=auth.SESSION_COOKIE_NAME,
        value=token,
        max_age=auth.SESSION_TTL_DAYS * 86400,
        httponly=True,
        samesite="lax",
        secure=False,
    )
    return response


async def api_patient_register(request: Request) -> JSONResponse:
    payload = await request.json()
    try:
        result = portal_db.register_patient_account(payload)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except FileExistsError as exc:
        return JSONResponse({"error": str(exc)}, status_code=409)
    resp = JSONResponse(result, status_code=201)
    return _set_session_cookie(resp, result["token"])


async def api_patient_login(request: Request) -> JSONResponse:
    payload = await request.json()
    try:
        result = portal_db.login_patient(
            str(payload.get("email", "")),
            str(payload.get("password", "")),
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except PermissionError as exc:
        return JSONResponse({"error": str(exc)}, status_code=401)
    resp = JSONResponse(result)
    return _set_session_cookie(resp, result["token"])


async def api_patient_logout(request: Request) -> JSONResponse:
    token = auth.extract_session_token(request)
    portal_db.logout_token(token)
    resp = JSONResponse({"status": "logged_out"})
    resp.delete_cookie(auth.SESSION_COOKIE_NAME)
    return resp


async def api_patient_me(request: Request) -> JSONResponse:
    token = auth.extract_session_token(request)
    patient_id = portal_db.get_patient_id_by_token(token)
    if not patient_id:
        return JSONResponse({"error": "Authentication required."}, status_code=401)
    try:
        data = portal_db.get_patient_portal_data(patient_id)
    except LookupError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    return JSONResponse(data)


async def api_create_prescription(request: Request) -> JSONResponse:
    session, err = _require_staff_or_doctor(request, ("doctor", "staff"))
    if err:
        return err
    payload = await request.json()
    if session["role"] == "doctor" and session.get("doctor_id"):
        payload["doctor_id"] = session["doctor_id"]
    try:
        rx = portal_db.create_prescription(payload)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse({"prescription": rx}, status_code=201)


async def api_queue_active(request: Request) -> JSONResponse:
    doc_raw = request.query_params.get("doctor_id")
    doctor_id = int(doc_raw) if doc_raw and doc_raw.isdigit() else None
    queue_date = request.query_params.get("date") or None
    return JSONResponse(portal_db.get_active_queue(doctor_id=doctor_id, queue_date=queue_date))


async def api_queue_checkin(request: Request) -> JSONResponse:
    _, err = _require_staff_or_doctor(request, ("staff", "doctor"))
    if err:
        return err
    payload = await request.json()
    try:
        entry = portal_db.check_in_to_queue(int(payload["appointment_id"]))
    except (KeyError, TypeError, ValueError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except LookupError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    return JSONResponse({"queue_entry": entry}, status_code=201)


async def api_queue_update_status(request: Request) -> JSONResponse:
    _, err = _require_staff_or_doctor(request, ("staff", "doctor"))
    if err:
        return err
    queue_id = int(request.path_params["queue_id"])
    payload = await request.json()
    try:
        entry = portal_db.update_queue_status(queue_id, str(payload.get("status", "")).strip())
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except LookupError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    return JSONResponse({"queue_entry": entry})


async def api_doctor_patients(request: Request) -> JSONResponse:
    _, err = _require_staff_or_doctor(request, ("doctor", "staff"))
    if err:
        return err
    doc_raw = request.query_params.get("doctor_id")
    doctor_id = int(doc_raw) if doc_raw and doc_raw.isdigit() else None
    search = request.query_params.get("search") or None
    patients = portal_db.list_doctor_patients(doctor_id=doctor_id, search=search)
    return JSONResponse({"patients": patients})


async def api_doctor_patient_file(request: Request) -> JSONResponse:
    _, err = _require_staff_or_doctor(request, ("doctor", "staff"))
    if err:
        return err
    patient_id = int(request.path_params["patient_id"])
    try:
        medical_file = portal_db.get_patient_medical_file(patient_id)
    except LookupError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    return JSONResponse(medical_file)


async def api_doctor_upload_photo(request: Request) -> JSONResponse:
    session, err = _require_staff_or_doctor(request, ("doctor", "staff"))
    if err:
        return err
    patient_id = int(request.path_params["patient_id"])
    form = await request.form()
    upload = form.get("file")
    if upload is None or not hasattr(upload, "read"):
        return JSONResponse({"error": "Please choose an image file to upload."}, status_code=400)

    if session["role"] == "doctor" and session.get("doctor_id"):
        doctor_id = int(session["doctor_id"])
    else:
        try:
            doctor_id = int(form.get("doctor_id") or 0)
        except ValueError:
            return JSONResponse({"error": "Valid doctor_id is required."}, status_code=400)
    if doctor_id <= 0:
        return JSONResponse({"error": "Please select the prescribing/attending doctor."}, status_code=400)

    appt_raw = form.get("appointment_id")
    appointment_id = int(appt_raw) if appt_raw and str(appt_raw).isdigit() else None

    content = await upload.read()
    try:
        record = portal_db.save_medical_file(
            patient_id=patient_id,
            doctor_id=doctor_id,
            title=str(form.get("title", "")),
            category=str(form.get("category", "Clinical Photo")),
            notes=str(form.get("notes", "")),
            original_filename=str(getattr(upload, "filename", "photo.jpg") or "photo.jpg"),
            mime_type=str(getattr(upload, "content_type", "image/jpeg") or "image/jpeg"),
            content_bytes=content,
            appointment_id=appointment_id,
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except LookupError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    return JSONResponse({"medical_file": record}, status_code=201)


async def api_view_medical_file(request: Request) -> Response:
    _, err = _require_staff_or_doctor(request, ("doctor", "staff"))
    if err:
        return err
    file_id = int(request.path_params["file_id"])
    try:
        payload, mime_type, is_bytes = portal_db.get_medical_file_content(file_id)
    except LookupError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    if is_bytes:
        return Response(content=payload, media_type=mime_type)
    return FileResponse(payload, media_type=mime_type)


async def api_delete_medical_file(request: Request) -> JSONResponse:
    _, err = _require_staff_or_doctor(request, ("doctor", "staff"))
    if err:
        return err
    file_id = int(request.path_params["file_id"])
    try:
        portal_db.delete_medical_file(file_id)
    except LookupError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    return JSONResponse({"status": "deleted"})


async def api_staff_login(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON body."}, status_code=400)
    required_role = payload.get("role")
    if required_role not in ("staff", "doctor", None):
        required_role = None
    try:
        result = portal_db.login_staff_or_doctor(
            str(payload.get("email", "")),
            str(payload.get("password", "")),
            required_role=required_role,
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except PermissionError as exc:
        return JSONResponse({"error": str(exc)}, status_code=401)

    resp = JSONResponse(result)
    resp.set_cookie(
        key=auth.STAFF_SESSION_COOKIE_NAME,
        value=result["token"],
        max_age=auth.SESSION_TTL_DAYS * 86400,
        httponly=True,
        samesite="lax",
        secure=False,
    )
    return resp


async def api_staff_logout(request: Request) -> JSONResponse:
    token = auth.extract_session_token(request, cookie_name=auth.STAFF_SESSION_COOKIE_NAME)
    portal_db.logout_staff_token(token)
    resp = JSONResponse({"status": "logged_out"})
    resp.delete_cookie(auth.STAFF_SESSION_COOKIE_NAME)
    return resp


async def api_staff_me(request: Request) -> JSONResponse:
    token = auth.extract_session_token(request, cookie_name=auth.STAFF_SESSION_COOKIE_NAME)
    session = portal_db.get_staff_session(token)
    if not session:
        return JSONResponse({"error": "Authentication required."}, status_code=401)
    return JSONResponse({"user": session})


@asynccontextmanager
async def lifespan(_app: Starlette) -> AsyncIterator[None]:
    db.init_db()
    portal_db.init_portal_tables()
    yield


routes = [
    Route("/", home_page, methods=["GET"]),
    Route("/admin", admin_page, methods=["GET"]),
    Route("/patient", patient_page, methods=["GET"]),
    Route("/queue", queue_page, methods=["GET"]),
    Route("/doctor", doctor_page, methods=["GET"]),
    Route("/api/health", api_health, methods=["GET"]),
    Route("/api/notifications/status", api_notifications_status, methods=["GET"]),
    Route("/api/notifications/test", api_notifications_test, methods=["POST"]),
    Route("/api/overview", api_overview, methods=["GET"]),
    Route("/api/doctors", api_doctors, methods=["GET"]),
    Route("/api/slots", api_slots, methods=["GET"]),
    Route("/api/appointments", api_create_appointment, methods=["POST"]),
    Route("/api/appointments/lookup", api_lookup_appointment, methods=["GET"]),
    Route("/api/appointments/cancel", api_cancel_by_reference, methods=["POST"]),
    Route("/api/appointments/{reference}/ics", api_appointment_ics, methods=["GET"]),
    Route("/api/staff/login", api_staff_login, methods=["POST"]),
    Route("/api/staff/logout", api_staff_logout, methods=["POST"]),
    Route("/api/staff/me", api_staff_me, methods=["GET"]),
    Route("/api/admin/stats", api_admin_stats, methods=["GET"]),
    Route("/api/admin/appointments", api_admin_appointments, methods=["GET"]),
    Route("/api/admin/appointments/{appointment_id:int}/status", api_admin_update_status, methods=["PATCH"]),
    Route("/api/admin/patients", api_admin_patients, methods=["GET"]),
     Route("/api/patient/register", api_patient_register, methods=["POST"]),
    Route("/api/patient/login", api_patient_login, methods=["POST"]),
    Route("/api/patient/logout", api_patient_logout, methods=["POST"]),
    Route("/api/patient/me", api_patient_me, methods=["GET"]),
    Route("/api/prescriptions", api_create_prescription, methods=["POST"]),
    Route("/api/queue/active", api_queue_active, methods=["GET"]),
    Route("/api/queue/check-in", api_queue_checkin, methods=["POST"]),
    Route("/api/queue/{queue_id:int}/status", api_queue_update_status, methods=["PATCH"]),
    Route("/api/doctor/patients", api_doctor_patients, methods=["GET"]),
    Route("/api/doctor/patients/{patient_id:int}/file", api_doctor_patient_file, methods=["GET"]),
    Route("/api/doctor/patients/{patient_id:int}/photos", api_doctor_upload_photo, methods=["POST"]),
    Route("/api/medical-files/{file_id:int}/view", api_view_medical_file, methods=["GET"]),
    Route("/api/medical-files/{file_id:int}", api_delete_medical_file, methods=["DELETE"]),
    Route("/api/admin/export.csv", api_admin_export_csv, methods=["GET"]),
    Route("/api/admin/export.xlsx", api_admin_export_xlsx, methods=["GET"]),
    Mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static"),
]

app = Starlette(debug=False, routes=routes, lifespan=lifespan)
