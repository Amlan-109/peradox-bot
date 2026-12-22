"""Bulk list normalisation. Dirty input dies here, before the network."""

from __future__ import annotations

import csv
import io
import re

import phonenumbers

_DIGITS = re.compile(r"[^\d+]")


def normalize(raw: str, default_region: str | None = None) -> str | None:
    """Return E.164 with the leading +, or None when the number cannot work."""
    cleaned = _DIGITS.sub("", (raw or "").strip())
    if not cleaned:
        return None
    try:
        parsed = phonenumbers.parse(cleaned, default_region)
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_valid_number(parsed):
        return None
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def resolve_number(raw: str, region: str | None) -> str | None:
    """One typed number to E.164, using `region` for local input."""
    return normalize(raw, region)


def region_of(e164: str) -> str | None:
    try:
        return phonenumbers.region_code_for_number(phonenumbers.parse(e164, None))
    except phonenumbers.NumberParseException:
        return None


def prepare(
    lines: list[str], default_region: str | None, cap: int
) -> tuple[list[str], list[str], int]:
    """Dedupe, validate, cap. Returns (kept, regions, dropped_count)."""
    seen: set[str] = set()
    kept: list[str] = []
    regions: list[str] = []
    dropped = 0
    for line in lines:
        number = normalize(line, default_region)
        if number is None:
            dropped += 1
            continue
        if number in seen:
            continue
        seen.add(number)
        kept.append(number)
        regions.append(region_of(number) or "")
        if len(kept) >= cap:
            break
    return kept, regions, dropped


def split_rows(text: str) -> list[str]:
    """One column of a CSV, or plain lines. First cell of every row."""
    if "," in text:
        return [row[0] for row in csv.reader(io.StringIO(text)) if row and row[0].strip()]
    return [line for line in text.splitlines() if line.strip()]