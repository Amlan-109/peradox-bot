"""Guard: single sends and OTP must resolve the per-user proxy."""

from __future__ import annotations

from pathlib import Path

MESSAGING = Path(__file__).resolve().parents[1] / "peradox" / "handlers" / "messaging.py"


def test_proxy_is_resolved_not_user_data() -> None:
    src = MESSAGING.read_text(encoding="utf-8")
    assert src.count("resolve_proxy(") >= 2
    assert 'user_data.get("custom_proxy")' not in src