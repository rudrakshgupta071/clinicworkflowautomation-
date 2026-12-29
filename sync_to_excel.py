"""Auto-sync clinic data (Supabase Postgres or local SQLite) into a local Excel (.xlsx) file.

Usage:
    # Run once (writes CareWell_Clinic_Data.xlsx in this folder):
    python sync_to_excel.py

    # Auto-sync every 30 seconds in the background:
    python sync_to_excel.py --watch 30

    # Save to a custom path (e.g. Desktop):
    python sync_to_excel.py --out "C:\\Users\\rudra\\OneDrive\\Desktop\\CareWell_Clinic_Data.xlsx" --watch 30
"""

from __future__ import annotations

import argparse
import time
from datetime import datetime
from pathlib import Path

import database as db
import excel_export
import notifications  # Loads .env automatically if present
import portal_db

DEFAULT_OUTPUT = Path(__file__).resolve().parent / "CareWell_Clinic_Data.xlsx"


def sync_once(output_path: Path) -> None:
    saved = excel_export.save_workbook_to_path(output_path)
    ts = datetime.now().strftime("%H:%M:%S")
    source = "Supabase Postgres" if (notifications.os.environ.get("DATABASE_URL")) else "Local SQLite"
    print(f"[{ts}] Synced {source} -> {saved}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync CareWell Clinic database to local Excel (.xlsx)")
    parser.add_argument("--out", default=str(DEFAULT_OUTPUT), help="Output .xlsx file path")
    parser.add_argument("--watch", type=int, default=0, help="Seconds between automatic syncs (0 = run once)")
    args = parser.parse_args()

    db.init_db()
    portal_db.init_portal_tables()

    out_path = Path(args.out).expanduser().resolve()
    if args.watch <= 0:
        sync_once(out_path)
        return

    print(f"Auto-sync started (every {args.watch}s) -> {out_path}")
    print("Press CTRL+C to stop.")
    while True:
        try:
            sync_once(out_path)
        except PermissionError:
            print("[Warning] Close the Excel file if it is open so it can be updated.")
        except Exception as exc:
            print(f"[Error] Sync failed: {exc}")
        time.sleep(args.watch)


if __name__ == "__main__":
    main()
