# CareWell Clinic — Appointment Booking Site

A full-stack clinic appointment scheduling web app powered by **Starlette**, **Uvicorn**, and **SQLite** (zero extra packages needed beyond what is already installed in Python 3.11+).

Patients can browse doctors by specialty, view real-time available time slots, submit their details to book a visit, look up or cancel existing bookings, and download `.ics` calendar invites. Clinic staff have a dedicated dashboard at `/admin` to view all stored appointments and patients, update visit statuses, and export data as CSV.

## Features

- **Real-time Slot Availability**: Automatically generates 30-minute Morning, Afternoon, and Evening slots based on each doctor's working days, hours, and lunch break. Booked and past slots are disabled immediately.
- **Double-Booking Prevention**: Enforced with a SQLite partial unique index (`idx_unique_active_slot`) on `(doctor_id, appointment_date, slot_time) WHERE status != 'cancelled'`.
- **Patient Database Storage**: Patient profiles (`patients`) and bookings (`appointments`) are saved atomically in `clinic.db`. Returning patients with the same name and phone number are linked to their existing record.
- **WhatsApp & SMS Confirmations**: Every new booking generates both a formatted WhatsApp message and an SMS confirmation message, logs them in the `notifications` table, and displays them on the confirmation screen with one-click `wa.me` / `sms:` links. Supports **automatic live delivery via Twilio** when environment variables are configured.
- **Booking Lookup & Cancellation**: Patients can retrieve or cancel bookings using their unique reference code (e.g. `CW-20261224-A1B2`) and phone number or email. Cancelling immediately frees the slot.
- **Calendar Export**: One-click `.ics` download on the confirmation and lookup screens.
- **Staff Portal (`/admin`)**: KPI summary cards, filterable appointments table (search, date, doctor, status), live status updates (`confirmed`, `checked_in`, `completed`, `cancelled`), searchable patient directory, and CSV export.

## Project Structure

```text
├── app.py               # Starlette ASGI server & REST API routes
├── database.py          # SQLite schema, seeding, slot calculation & queries
├── notifications.py     # WhatsApp & SMS confirmation builder + Twilio sender
├── clinic.db            # SQLite database (auto-created on startup)
├── static/
│   ├── index.html       # Clinic landing page + embedded booking & lookup
│   ├── landing.css      # Landing page & notification card styles
│   ├── admin.html       # Clinic staff dashboard (unchanged)
│   ├── styles.css       # Shared responsive styling
│   ├── app.js           # Landing, booking flow, live slots & confirmations
│   └── admin.js         # Admin filters, status updates & patient list
└── README.md
```

## Quick Start

From this folder, start the server with:

```powershell
python -m uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

Then open in your browser:

- **Patient Booking Site**: http://127.0.0.1:8000/
- **Clinic Staff Portal**: http://127.0.0.1:8000/admin

## Enabling Live WhatsApp & SMS Sending (Twilio)

Without credentials, confirmations run in **Demo Mode**: messages are still formatted, saved in the `notifications` table in `clinic.db`, shown on the booking confirmation screen, and provided with one-click **Open in WhatsApp** / **Open SMS App** links.

To send automatic WhatsApp & SMS messages directly via Twilio:

```powershell
$env:TWILIO_ACCOUNT_SID = "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
$env:TWILIO_AUTH_TOKEN = "your_twilio_auth_token"
$env:TWILIO_SMS_FROM = "+15551234567"
$env:TWILIO_WHATSAPP_FROM = "whatsapp:+14155238886"  # Twilio WhatsApp sandbox or approved sender
$env:DEFAULT_COUNTRY_CODE = "+91"

python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

## API Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Health check and active DB file |
| `GET` | `/api/overview` | Live open slots count & next available slot for landing page |
| `GET` | `/api/doctors` | List doctors (optional `?specialty=...`) |
| `GET` | `/api/slots?doctor_id=1&date=YYYY-MM-DD` | Real-time slot availability for a doctor & date |
| `POST` | `/api/appointments` | Save patient & book appointment atomically |
| `GET` | `/api/appointments/lookup?reference=...&contact=...` | Find booking by reference + phone/email |
| `POST` | `/api/appointments/cancel` | Cancel booking by reference + contact (frees slot) |
| `GET` | `/api/appointments/{reference}/ics?contact=...` | Download `.ics` calendar file |
| `GET` | `/api/admin/stats` | Dashboard metrics |
| `GET` | `/api/admin/appointments` | Filtered appointments list |
| `PATCH` | `/api/admin/appointments/{id}/status` | Update appointment status |
| `GET` | `/api/admin/patients` | Searchable patient directory |
| `GET` | `/api/admin/export.csv` | Export all appointments as CSV |

## Database Schema (`clinic.db`)

- **`doctors`**: `id`, `name`, `specialty`, `qualification`, `experience_years`, `consultation_fee`, `room`, `bio`, `slot_duration`, `work_days`, `start_hour`, `start_minute`, `end_hour`, `end_minute`, `break_start`, `break_end`, `avatar_initials`, `accent_color`, `is_active`
- **`patients`**: `id`, `full_name`, `phone`, `email`, `age`, `gender`, `created_at`, `updated_at`
- **`appointments`**: `id`, `reference_code` (unique), `patient_id` (FK), `doctor_id` (FK), `appointment_date`, `slot_time`, `duration_minutes`, `visit_type`, `reason`, `notes`, `status`, `created_at`, `updated_at`

## Before Deploying Publicly

- Add authentication/login protection in front of `/admin` and `/api/admin/*`.
- Run behind HTTPS with a production ASGI setup and schedule backups of `clinic.db`.
- Customize the clinic name, address, phone number, and seeded doctors (`SEED_DOCTORS` in `database.py`).
