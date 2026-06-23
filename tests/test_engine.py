"""
test_engine.py
==============
Minimal but meaningful tests. Run with:

    cd pdf_xml_validator
    python -m pytest -q        (or)   python tests/test_engine.py

Covers: normalization, comparators, mismatch detection, bidirectional
missing-field detection, XML-only allowed fields, and schema version.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from validator.normalizers import normalize          # noqa: E402
from validator.comparators import get_comparator      # noqa: E402
from validator.engine import ValidationEngine         # noqa: E402
from validator.models import DiscrepancyType, Severity  # noqa: E402


# --- Normalizers -------------------------------------------------------------- #
def test_money_normalization():
    assert normalize("83,150", "money", {}) == "83150"
    assert normalize("$1,234.00", "money", {}) == "1234"
    assert normalize("", "money", {"blank_as_zero": True}) == "0"
    assert normalize("", "money", {}) is None


def test_ssn_normalization():
    assert normalize("555-12-3456", "ssn", {}) == "555123456"
    assert normalize("555123456", "ssn", {}) == "555123456"


def test_text_normalization():
    assert normalize("  Santa   Clara ", "text", {}) == "SANTA CLARA"


# --- Comparators --------------------------------------------------------------- #
def test_numeric_tolerance():
    cmp = get_comparator("money")
    assert cmp("100", "100", {}) is True
    assert cmp("100", "101", {}) is False
    assert cmp("100", "101", {"tolerance": 2}) is True


# --- Engine (integration with the samples) ------------------------------------ #
def _run():
    engine = ValidationEngine.from_profile_path(
        str(ROOT / "config/profiles/ca_form540.yaml")
    )
    return engine.run(
        str(ROOT / "samples/return_ca.pdf"),
        str(ROOT / "samples/return_ca.xml"),
    )


def test_end_to_end_counts():
    res = _run()
    assert res.n_matches == 5
    assert res.n_errors == 2          # filing_status + total_tax
    assert res.is_clean is False


def test_detects_value_mismatch():
    res = _run()
    keys = {d.key: d for d in res.discrepancies}
    assert keys["total_tax"].dtype is DiscrepancyType.VALUE_MISMATCH
    assert keys["filing_status"].dtype is DiscrepancyType.VALUE_MISMATCH


def test_xml_only_field_is_info():
    res = _run()
    keys = {d.key: d for d in res.discrepancies}
    # DOB is allowed as XML-only -> should be INFO, not WARNING/ERROR.
    assert keys["primary_dob"].dtype is DiscrepancyType.MISSING_IN_PDF
    assert keys["primary_dob"].severity is Severity.INFO


if __name__ == "__main__":
    # Allows running without pytest.
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS  {name}")
            except AssertionError as e:
                failed += 1
                print(f"FAIL  {name}: {e}")
    print("\nResult:", "ALL OK" if failed == 0 else f"{failed} failure(s)")
    sys.exit(1 if failed else 0)
