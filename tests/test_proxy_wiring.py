"""Guard: dispatch resolves proxy, locale mode, and transport from settings."""

from __future__ import annotations

from pathlib import Path

MESSAGING = Path(__file__).resolve().parents[1] / "peradox" / "handlers" / "messaging.py"


def test_delivery_context_resolves_all_three() -> None:
    src = MESSAGING.read_text(encoding="utf-8")
    assert "resolve_proxy(" in src
    assert 'stored.get("recovery_mode"' in src
    assert "resolve_transport(" in src
    assert 'user_data.get("custom_proxy")' not in src


def test_both_dispatch_sites_use_delivery_context() -> None:
    src = MESSAGING.read_text(encoding="utf-8")
    assert src.count('_delivery_context(svc, user["user_id"])') == 2
    assert src.count("**route,") == 2