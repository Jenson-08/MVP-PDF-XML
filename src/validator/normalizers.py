"""
normalizers.py
==============
Converts raw values (PDF text / XML text) into a canonical, comparable
form. This addresses several concrete points from the KT meeting:

- "sometimes they want zero, sometimes blank"  -> configurable blank<->zero rule.
- amounts formatted differently ($1,234.00 vs 1234) -> numeric normalization.
- SSN with or without dashes -> separators stripped.
- dates in different formats -> converted to ISO (YYYY-MM-DD) when possible.

Each normalizer is a pure function: it receives text and returns canonical
text (or None if empty). Easy to test and to extend.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

_EMPTY_TOKENS = {"", "none", "null", "n/a", "na", "-"}


def _is_empty(value: Optional[str]) -> bool:
    return value is None or value.strip().lower() in _EMPTY_TOKENS


def norm_text(value: Optional[str]) -> Optional[str]:
    """Text: collapses whitespace, trims, and uppercases for comparison."""
    if _is_empty(value):
        return None
    return re.sub(r"\s+", " ", value).strip().upper()


def norm_numeric(value: Optional[str], *, blank_as_zero: bool = False) -> Optional[str]:
    """
    Numeric/amount: strips currency symbols, thousands separators, and spaces.
    Returns the number as a canonical string without redundant decimal zeros.
    blank_as_zero=True treats blank as '0' (typical rule in some specs).
    """
    if _is_empty(value):
        return "0" if blank_as_zero else None
    cleaned = re.sub(r"[^\d.\-]", "", value)
    if cleaned in {"", "-", "."}:
        return "0" if blank_as_zero else None
    try:
        num = float(cleaned)
    except ValueError:
        return cleaned  # Not numeric: compared as raw text.
    # Canonical representation: integer if there is no decimal part.
    return str(int(num)) if num.is_integer() else f"{num:.2f}".rstrip("0").rstrip(".")


def norm_ssn(value: Optional[str]) -> Optional[str]:
    """SSN: keeps only the 9 digits."""
    if _is_empty(value):
        return None
    digits = re.sub(r"\D", "", value)
    return digits or None


def norm_date(value: Optional[str]) -> Optional[str]:
    """Date: tries several common formats and returns ISO (YYYY-MM-DD)."""
    if _is_empty(value):
        return None
    text = value.strip()
    formats = ("%m/%d/%Y", "%m-%d-%Y", "%Y-%m-%d", "%m/%d/%y", "%d/%m/%Y")
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return norm_text(text)  # Fallback: compare as text.


# Registry of normalizers by comparator name.
# Lets the YAML profile choose the right normalizer per field.
NORMALIZERS = {
    "text": norm_text,
    "numeric": norm_numeric,
    "money": norm_numeric,
    "ssn": norm_ssn,
    "date": norm_date,
}


def normalize(value: Optional[str], comparator: str, options: dict | None = None) -> Optional[str]:
    """Applies the normalizer matching the given comparator."""
    options = options or {}
    fn = NORMALIZERS.get(comparator, norm_text)
    if comparator in ("numeric", "money"):
        return fn(value, blank_as_zero=options.get("blank_as_zero", False))
    return fn(value)
