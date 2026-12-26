"""WhatsApp & SMS confirmation notification service for CareWell Clinic.

Supports live delivery via Twilio REST API when environment variables are set:
  - TWILIO_ACCOUNT_SID
  - TWILIO_AUTH_TOKEN
  - TWILIO_SMS_FROM        (e.g. "+15551234567")
  - TWILIO_WHATSAPP_FROM   (e.g. "whatsapp:+14155238886" or "+14155238886")
  - DEFAULT_COUNTRY_CODE   (optional, defaults to "+91")

When credentials are not configured, messages are formatted identically,
saved to the SQLite `notifications` table with status="simulated", and returned
with ready-to-use `wa.me` / `sms:` deep links so the confirmation flow works
end-to-end without blocking bookings.
"""

from __future__ import annotations

import os
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests

ENV_PATH = Path(__file__).resolve().parent / ".env"


def _load_env_file() -> None:
    """Load KEY=VALUE pairs from .env if present (without overriding real env vars)."""
    if not ENV_PATH.exists():
        return
    for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, val)


_load_env_file()

CLINIC_NAME = os.environ.get("CLINIC_NAME", "CareWell Clinic")
CLINIC_ADDRESS = os.environ.get("CLINIC_ADDRESS", "42 Parkview Avenue, Wellness District")
CLINIC_PHONE = os.environ.get("CLINIC_PHONE", "+91 (022) 4800-2210")
DEFAULT_COUNTRY_CODE = os.environ.get("DEFAULT_COUNTRY_CODE", "+91").strip()


def get_notification_config_status() -> dict[str, Any]:
    """Return whether live WhatsApp & SMS delivery is configured (without exposing secrets)."""
    _load_env_file()
    has_sid = bool(os.environ.get("TWILIO_ACCOUNT_SID", "").strip())
    has_token = bool(os.environ.get("TWILIO_AUTH_TOKEN", "").strip())
    has_sms_from = bool(os.environ.get("TWILIO_SMS_FROM", "").strip())
    has_wa_from = bool(os.environ.get("TWILIO_WHATSAPP_FROM", "").strip())
    return {
        "whatsapp_live": has_sid and has_token and has_wa_from,
        "sms_live": has_sid and has_token and has_sms_from,
        "provider": "twilio" if (has_sid and has_token) else "demo",
        "env_file_present": ENV_PATH.exists(),
    }


def normalize_phone_e164(phone: str) -> str:
    """Normalize a patient phone number into best-effort E.164 format."""
    raw = (phone or "").strip()
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return ""
    if raw.startswith("+"):
        return f"+{digits}"
    cc_digits = re.sub(r"\D", "", DEFAULT_COUNTRY_CODE) or "91"
    if len(digits) == 10:
        return f"+{cc_digits}{digits}"
    if digits.startswith("0") and len(digits) == 11:
        return f"+{cc_digits}{digits[1:]}"
    return f"+{digits}"


def _format_pretty_date(iso_date: str) -> str:
    try:
        d = date.fromisoformat(iso_date)
        return d.strftime("%a, %d %b %Y")
    except ValueError:
        return iso_date


def build_whatsapp_message(appointment: dict[str, Any]) -> str:
    patient = appointment["patient"]
    doctor = appointment["doctor"]
    pretty_date = _format_pretty_date(appointment["appointment_date"])
    fee = f"₹{int(doctor['consultation_fee']):,}"

    return (
        f"*{CLINIC_NAME} — Appointment Confirmed* ✅\n\n"
        f"Hi {patient['full_name']},\n"
        f"Your visit has been successfully booked.\n\n"
        f"📋 *Reference:* {appointment['reference_code']}\n"
        f"👨‍⚕️ *Doctor:* {doctor['name']} ({doctor['specialty']})\n"
        f"📅 *Date:* {pretty_date}\n"
        f"⏰ *Time:* {appointment['slot_label']} ({appointment['duration_minutes']} min)\n"
        f"🏥 *Location:* {CLINIC_ADDRESS}, {doctor['room']}\n"
        f"💳 *Consultation Fee:* {fee}\n"
        f"📝 *Visit Type:* {appointment['visit_type']}\n\n"
        f"Please arrive 10 minutes early. Need help or want to cancel? "
        f"Call {CLINIC_PHONE} or use your reference code on our website."
    )


def build_sms_message(appointment: dict[str, Any]) -> str:
    doctor = appointment["doctor"]
    pretty_date = _format_pretty_date(appointment["appointment_date"])
    return (
        f"{CLINIC_NAME}: Confirmed! Ref {appointment['reference_code']}. "
        f"{doctor['name']} ({doctor['specialty']}) on {pretty_date} at "
        f"{appointment['slot_label']}, {doctor['room']}. "
        f"Fee Rs.{int(doctor['consultation_fee'])}. "
        f"Arrive 10 min early. Help: {CLINIC_PHONE}"
    )


def _build_whatsapp_link(e164_phone: str, message: str) -> str:
    wa_digits = re.sub(r"\D", "", e164_phone)
    return f"https://wa.me/{wa_digits}?text={quote(message)}" if wa_digits else ""


def _build_sms_link(e164_phone: str, message: str) -> str:
    return f"sms:{e164_phone}?body={quote(message)}" if e164_phone else ""


def _send_via_twilio(
    account_sid: str,
    auth_token: str,
    from_number: str,
    to_number: str,
    body: str,
) -> tuple[bool, str, str]:
    """Send a single SMS or WhatsApp message via Twilio's REST API."""
    url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
    try:
        resp = requests.post(
            url,
            data={"From": from_number, "To": to_number, "Body": body},
            auth=(account_sid, auth_token),
            timeout=10,
        )
        data = resp.json() if resp.content else {}
        if 200 <= resp.status_code < 300:
            return True, str(data.get("sid", "")), ""
        error_msg = data.get("message") or f"HTTP {resp.status_code}"
        return False, "", str(error_msg)
    except Exception as exc:
        return False, "", str(exc)


def send_booking_confirmations(appointment: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Build and dispatch both WhatsApp and SMS booking confirmations."""
    e164_phone = normalize_phone_e164(appointment["patient"]["phone"])
    now_str = datetime.now().replace(microsecond=0).isoformat(sep=" ")

    wa_body = build_whatsapp_message(appointment)
    sms_body = build_sms_message(appointment)

    account_sid = os.environ.get("TWILIO_ACCOUNT_SID", "").strip()
    auth_token = os.environ.get("TWILIO_AUTH_TOKEN", "").strip()
    sms_from = os.environ.get("TWILIO_SMS_FROM", "").strip()
    wa_from_raw = os.environ.get("TWILIO_WHATSAPP_FROM", "").strip()
    wa_from = (
        wa_from_raw
        if not wa_from_raw or wa_from_raw.startswith("whatsapp:")
        else f"whatsapp:{wa_from_raw}"
    )

    results: dict[str, dict[str, Any]] = {}

    # WhatsApp
    if account_sid and auth_token and wa_from and e164_phone:
        ok, sid, err = _send_via_twilio(
            account_sid, auth_token, wa_from, f"whatsapp:{e164_phone}", wa_body
        )
        results["whatsapp"] = {
            "channel": "whatsapp",
            "recipient": e164_phone,
            "message": wa_body,
            "status": "sent" if ok else "failed",
            "provider": "twilio",
            "provider_sid": sid,
            "error": err,
            "deep_link": _build_whatsapp_link(e164_phone, wa_body),
            "sent_at": now_str,
        }
    else:
        results["whatsapp"] = {
            "channel": "whatsapp",
            "recipient": e164_phone or appointment["patient"]["phone"],
            "message": wa_body,
            "status": "simulated",
            "provider": "demo",
            "provider_sid": "",
            "error": "",
            "deep_link": _build_whatsapp_link(e164_phone, wa_body),
            "sent_at": now_str,
        }

    # SMS
    if account_sid and auth_token and sms_from and e164_phone:
        ok, sid, err = _send_via_twilio(
            account_sid, auth_token, sms_from, e164_phone, sms_body
        )
        results["sms"] = {
            "channel": "sms",
            "recipient": e164_phone,
            "message": sms_body,
            "status": "sent" if ok else "failed",
            "provider": "twilio",
            "provider_sid": sid,
            "error": err,
            "deep_link": _build_sms_link(e164_phone, sms_body),
            "sent_at": now_str,
        }
    else:
        results["sms"] = {
            "channel": "sms",
            "recipient": e164_phone or appointment["patient"]["phone"],
            "message": sms_body,
            "status": "simulated",
            "provider": "demo",
            "provider_sid": "",
            "error": "",
            "deep_link": _build_sms_link(e164_phone, sms_body),
            "sent_at": now_str,
        }

    return results
