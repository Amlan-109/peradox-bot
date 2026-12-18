"""CSV report generator for /files and admin user exports."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any


def write_logs_csv(path: Path, rows: list[dict[str, Any]]) -> Path:
    """Write delivery log rows to a CSV file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "id",
        "recipient",
        "channel",
        "provider",
        "mode",
        "status",
        "provider_message_id",
        "error_message",
        "batch_id",
        "created_at",
    ]
    with path.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})
    return path


def write_contacts_csv(path: Path, rows: list[dict[str, Any]]) -> Path:
    """Write opted-in / opted-out contacts to a CSV file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "phone_e164",
        "label",
        "consent_status",
        "consent_source",
        "consented_at",
        "opted_out_at",
    ]
    with path.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})
    return path


def write_users_csv(path: Path, rows: list[dict[str, Any]]) -> Path:
    """Write user & subscription summary CSV for admin export."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "user_id",
        "username",
        "full_name",
        "language",
        "timezone",
        "preferred_channel",
        "trial_used",
        "bonus_credits",
        "total_sent",
        "total_failed",
        "active_key",
        "proxy_mode",
        "proxy_url",
        "proxy_updated_at",
        "is_banned",
        "created_at",
    ]
    with path.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})
    return path