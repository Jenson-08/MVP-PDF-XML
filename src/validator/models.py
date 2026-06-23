"""
models.py
=========
Internal data model of the PDF <-> XML validator.

All information that flows through the system is represented with these
structures. Keeping them simple and explicit makes it easy to extend the
prototype without breaking anything.

Language convention:
- Identifiers in English (industry standard).
- End-user-facing messages and labels in English.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class Source(str, Enum):
    """Origin of an extracted value."""
    PDF = "PDF"
    XML = "XML"


class Severity(str, Enum):
    """Severity of a discrepancy. Allows filtering/prioritizing in the report."""
    ERROR = "ERROR"      # Inconsistency that normally blocks submission to the State.
    WARNING = "WARNING"  # Difference the analyst must review manually.
    INFO = "INFO"        # Observation; not necessarily a problem.


class DiscrepancyType(str, Enum):
    """
    Catalog of finding types. Directly reflects the logic requested in the
    KT meeting: bidirectional detection of missing fields + value differences.
    """
    VALUE_MISMATCH = "VALUE_MISMATCH"              # Present on both sides but values differ.
    MISSING_IN_PDF = "MISSING_IN_PDF"              # Present in the XML but not found in the PDF.
    MISSING_IN_XML = "MISSING_IN_XML"              # Present in the PDF but not found in the XML.
    MISSING_IN_BOTH = "MISSING_IN_BOTH"            # Not found in either document.
    REQUIRED_MISSING = "REQUIRED_MISSING"          # Required field (per schema) absent.
    SCHEMA_VERSION_MISMATCH = "SCHEMA_VERSION_MISMATCH"  # Incorrect schema version.
    RULE_VIOLATION = "RULE_VIOLATION"              # Violation of a custom business rule.


@dataclass
class ExtractedField:
    """
    A concrete value extracted from a document (PDF or XML), already normalized.

    raw_value     -> text exactly as extracted.
    norm_value    -> normalized value for comparison (e.g. SSN without dashes).
    present       -> False if the field could not be located in the document.
    locator       -> hint of where it was found (xpath, regex pattern, etc.).
                     Useful for debugging and traceability.
    """
    key: str
    source: Source
    raw_value: Optional[str] = None
    norm_value: Optional[str] = None
    present: bool = False
    locator: Optional[str] = None

    @classmethod
    def absent(cls, key: str, source: Source, locator: Optional[str] = None) -> "ExtractedField":
        """Factory to represent a field that was not found."""
        return cls(key=key, source=source, present=False, locator=locator)


@dataclass
class FieldMapping:
    """
    Defines how to locate ONE equivalent field in the PDF and in the XML, and
    how to compare it. Loaded from the profile file (YAML), so adding or
    changing fields does NOT require touching code.

    pdf_strategy : "regex" | "anchor"
    pdf_args     : strategy arguments (regex pattern, label, etc.)
    xml_xpath    : XPath to locate the value in the XML.
    comparator   : name of the registered comparator (text, numeric, money, ssn, date...).
    required     : whether the field is required per the schema.
    """
    key: str
    label: str
    pdf_strategy: str
    pdf_args: dict[str, Any]
    xml_xpath: str
    comparator: str = "text"
    required: bool = False
    options: dict[str, Any] = field(default_factory=dict)


@dataclass
class Discrepancy:
    """A single finding from the comparison process."""
    key: str
    label: str
    dtype: DiscrepancyType
    severity: Severity
    message: str
    pdf_value: Optional[str] = None
    xml_value: Optional[str] = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "type": self.dtype.value,
            "severity": self.severity.value,
            "pdf_value": self.pdf_value,
            "xml_value": self.xml_value,
            "message": self.message,
        }


@dataclass
class Match:
    """A field that matches correctly between PDF and XML (for the summary)."""
    key: str
    label: str
    value: Optional[str] = None


@dataclass
class ComparisonResult:
    """
    Complete result of a validation. This is what the reporting layer consumes.
    """
    profile: str
    pdf_path: str
    xml_path: str
    matches: list[Match] = field(default_factory=list)
    discrepancies: list[Discrepancy] = field(default_factory=list)

    # ---- Summary metrics ------------------------------------------------
    @property
    def total_fields(self) -> int:
        return len(self.matches) + len(self.discrepancies)

    @property
    def n_matches(self) -> int:
        return len(self.matches)

    @property
    def n_errors(self) -> int:
        return sum(1 for d in self.discrepancies if d.severity is Severity.ERROR)

    @property
    def n_warnings(self) -> int:
        return sum(1 for d in self.discrepancies if d.severity is Severity.WARNING)

    @property
    def is_clean(self) -> bool:
        """True if there are no errors (there may still be warnings)."""
        return self.n_errors == 0

    def add_match(self, key: str, label: str, value: Optional[str]) -> None:
        self.matches.append(Match(key=key, label=label, value=value))

    def add_discrepancy(self, disc: Discrepancy) -> None:
        self.discrepancies.append(disc)

    def summary(self) -> dict[str, Any]:
        return {
            "profile": self.profile,
            "total_fields": self.total_fields,
            "matches": self.n_matches,
            "discrepancies": len(self.discrepancies),
            "errors": self.n_errors,
            "warnings": self.n_warnings,
            "status": "OK" if self.is_clean else "HAS_ERRORS",
        }
