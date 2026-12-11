#!/usr/bin/env python3
"""
Fawzy Fayaz Mirai TV — Secure Administrator Account Bootstrap Utility
Usage:
  python3 scripts/create_admin.py --username admin --full-name "أ. فوزي فياز" --role "Super Admin"
Or pass password via environment variable MIRAI_ADMIN_PASSWORD (never hardcoded in frontend).
"""
import argparse
import getpass
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.auth import hash_password
from backend.db import get_conn, init_db


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or update a Mirai TV admin account securely.")
    parser.add_argument("--username", required=True)
    parser.add_argument("--full-name", default="مدير البث")
    parser.add_argument("--email", default=None)
    parser.add_argument("--role", default="Super Admin", choices=["Super Admin", "Content Manager", "Educational Supervisor", "Viewer"])
    args = parser.parse_args()

    password = os.environ.get("MIRAI_ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("Enter secure password (min 8 chars): ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("Error: Passwords do not match.", file=sys.stderr)
            sys.exit(1)

    init_db()
    pw_hash = hash_password(password)
    conn = get_conn()
    try:
        role_row = conn.execute("SELECT id FROM Roles WHERE name = ?", (args.role,)).fetchone()
        existing = conn.execute("SELECT id FROM Users WHERE username = ?", (args.username,)).fetchone()
        if existing:
            conn.execute(
                "UPDATE Users SET full_name=?, email=?, password_hash=?, role_id=?, is_active=1 WHERE id=?",
                (args.full_name, args.email, pw_hash, role_row["id"], existing["id"]),
            )
            print(f"Updated account '{args.username}' with role '{args.role}'.")
        else:
            conn.execute(
                "INSERT INTO Users (username, full_name, email, password_hash, role_id) VALUES (?, ?, ?, ?, ?)",
                (args.username, args.full_name, args.email, pw_hash, role_row["id"]),
            )
            print(f"Created account '{args.username}' with role '{args.role}'.")
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    main()
