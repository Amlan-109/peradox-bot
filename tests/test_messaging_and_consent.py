"""Tests for opt-in consent enforcement, E.164 normalization, OTP verification, and CSV export."""

from __future__ import annotations

from pathlib import Path

from peradox.db.database import Database
from peradox.db.repository import PeradoxRepository
from peradox.services.exporter import write_contacts_csv, write_logs_csv
from peradox.services.messaging import MessagingService, OtpService, normalize_e164
from tests.test_database_and_keys import make_settings


def test_normalize_e164() -> None:
    assert normalize_e164("+880 1712-345678") == "+8801712345678"
    assert normalize_e164("15551234567") == "+15551234567"
    assert normalize_e164("abc123") is None
    assert normalize_e164("+01234567") is None


async def test_consent_guard_and_opt_out(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, require_opt_in=True)
    db = Database(settings.database_path)
    conn = await db.connect()
    try:
        repo = PeradoxRepository(conn)
        await repo.upsert_user(10, "sender", "Sender")
        msg_svc = MessagingService(repo, settings)

        # Blocked when not opted in
        res1 = await msg_svc.send_authorized_message(10, "+8801712345678", "Hello")
        assert res1.success is False
        assert res1.error is not None and "opted in" in res1.error.lower()

        # Opt-in allows dispatch
        await repo.upsert_contact(10, "+8801712345678", label="Test User")
        res2 = await msg_svc.send_authorized_message(10, "+8801712345678", "Hello")
        assert res2.success is True
        assert res2.message_id is not None and res2.message_id.startswith("SBX-")

        # Opt-out blocks even if require_opt_in=False
        await repo.opt_out_contact(10, "+8801712345678")
        relaxed_settings = make_settings(tmp_path, require_opt_in=False)
        relaxed_svc = MessagingService(repo, relaxed_settings)
        res3 = await relaxed_svc.send_authorized_message(10, "+8801712345678", "Hello again")
        assert res3.success is False
        assert res3.error is not None and "opted out" in res3.error.lower()

        # Verify CSV exports
        logs = await repo.list_user_logs(10)
        contacts = await repo.list_contacts(10)
        logs_csv = write_logs_csv(tmp_path / "logs.csv", logs)
        contacts_csv = write_contacts_csv(tmp_path / "contacts.csv", contacts)
        assert logs_csv.exists() and "SBX-" in logs_csv.read_text(encoding="utf-8")
        assert contacts_csv.exists() and "+8801712345678" in contacts_csv.read_text(encoding="utf-8")
    finally:
        await db.close()


async def test_otp_issue_and_verify(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    db = Database(settings.database_path)
    conn = await db.connect()
    try:
        repo = PeradoxRepository(conn)
        await repo.upsert_user(20, "otpuser", "OTP User")
        await repo.upsert_contact(20, "+15551234567")

        msg_svc = MessagingService(repo, settings)
        otp_svc = OtpService(repo, msg_svc)

        res, code = await otp_svc.issue_otp(20, "+15551234567")
        assert res.success is True
        assert code is not None and len(code) == 6

        # Wrong code fails
        ok_bad, status_bad = await otp_svc.verify_otp(20, "+15551234567", "000000" if code != "000000" else "111111")
        assert ok_bad is False
        assert status_bad == "mismatch"

        # Correct code succeeds and consumes challenge
        ok_good, status_good = await otp_svc.verify_otp(20, "+15551234567", code)
        assert ok_good is True
        assert status_good == "verified"

        # Replay fails
        ok_replay, status_replay = await otp_svc.verify_otp(20, "+15551234567", code)
        assert ok_replay is False
        assert status_replay == "no_pending_otp"
    finally:
        await db.close()
