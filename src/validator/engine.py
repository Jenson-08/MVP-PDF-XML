"""
engine.py
=========
Orchestrates the full validation flow:

    load profile
        -> extract PDF (text)  + extract XML (XPath)
        -> for each field in the profile: locate in both, normalize, compare
        -> apply global rules (schema version, required fields)
        -> return ComparisonResult

Keeps a single responsibility: coordinate. The fine-grained logic lives in
the specialized modules (extractors, normalizers, comparators).
"""
from __future__ import annotations

from .comparators import get_comparator
from .extractors.pdf_extractor import PdfExtractor
from .extractors.xml_extractor import XmlExtractor
from .mapping import Profile, load_profile
from .models import (
    ComparisonResult,
    Discrepancy,
    DiscrepancyType,
    ExtractedField,
    Severity,
)
from .normalizers import normalize


class ValidationEngine:
    def __init__(self, profile: Profile):
        self.profile = profile

    @classmethod
    def from_profile_path(cls, profile_path: str) -> "ValidationEngine":
        return cls(load_profile(profile_path))

    # ------------------------------------------------------------------ #
    def run(self, pdf_path: str, xml_path: str) -> ComparisonResult:
        pdf = PdfExtractor(pdf_path)
        xml = XmlExtractor(xml_path, namespaces=self.profile.namespaces)

        result = ComparisonResult(
            profile=self.profile.name,
            pdf_path=pdf_path,
            xml_path=xml_path,
        )

        # 1) Global rule: schema version (if the profile defines it).
        self._check_schema_version(xml, result)

        # 2) Field-by-field comparison.
        for fm in self.profile.fields:
            pdf_field = pdf.get(fm.key, fm.pdf_strategy, fm.pdf_args)
            xml_field = xml.get(fm.key, fm.xml_xpath)
            self._compare_field(fm, pdf_field, xml_field, result)

        return result

    # ------------------------------------------------------------------ #
    def _check_schema_version(self, xml: XmlExtractor, result: ComparisonResult) -> None:
        if not self.profile.schema_version_xpath:
            return
        found = xml.get_attribute(self.profile.schema_version_xpath)
        expected = self.profile.schema_version_expected
        if expected and found != expected:
            result.add_discrepancy(
                Discrepancy(
                    key="__schema_version__",
                    label="Schema version",
                    dtype=DiscrepancyType.SCHEMA_VERSION_MISMATCH,
                    severity=Severity.ERROR,
                    message=f"Incorrect schema version. Expected '{expected}', found '{found}'.",
                    xml_value=found,
                )
            )

    def _compare_field(self, fm, pdf_field: ExtractedField, xml_field: ExtractedField,
                       result: ComparisonResult) -> None:
        # Normalize both sides according to the field's comparator.
        pdf_norm = normalize(pdf_field.raw_value, fm.comparator, fm.options)
        xml_norm = normalize(xml_field.raw_value, fm.comparator, fm.options)
        pdf_field.norm_value, xml_field.norm_value = pdf_norm, xml_norm

        in_pdf = pdf_field.present
        in_xml = xml_field.present

        # --- Presence cases (bidirectional detection, per the KT logic) ---
        if not in_pdf and not in_xml:
            if fm.required:
                self._missing(result, fm, DiscrepancyType.REQUIRED_MISSING, Severity.ERROR,
                              "Required field absent from both PDF and XML.", pdf_field, xml_field)
            # If not required and absent from both: not reported (not applicable).
            return

        if in_pdf and not in_xml:
            sev = Severity.ERROR if fm.required else Severity.WARNING
            self._missing(result, fm, DiscrepancyType.MISSING_IN_XML, sev,
                          "Present in the PDF but absent from the XML (batch).",
                          pdf_field, xml_field)
            return

        if in_xml and not in_pdf:
            # Some fields are legitimately not printed in the PDF (DOB, etc.).
            allowed = fm.key in self.profile.pdf_only_allowed
            sev = Severity.INFO if allowed else Severity.WARNING
            self._missing(result, fm, DiscrepancyType.MISSING_IN_PDF, sev,
                          "Present in the XML but not found in the PDF "
                          "(verify manually).", pdf_field, xml_field)
            return

        # --- Both present: compare values -------------------------------
        comparator = get_comparator(fm.comparator)
        if comparator(pdf_norm, xml_norm, fm.options):
            result.add_match(fm.key, fm.label, pdf_field.raw_value)
        else:
            result.add_discrepancy(
                Discrepancy(
                    key=fm.key,
                    label=fm.label,
                    dtype=DiscrepancyType.VALUE_MISMATCH,
                    severity=Severity.ERROR,
                    message="Values do not match between PDF and XML.",
                    pdf_value=pdf_field.raw_value,
                    xml_value=xml_field.raw_value,
                )
            )

    @staticmethod
    def _missing(result, fm, dtype, severity, msg, pdf_field, xml_field) -> None:
        result.add_discrepancy(
            Discrepancy(
                key=fm.key,
                label=fm.label,
                dtype=dtype,
                severity=severity,
                message=msg,
                pdf_value=pdf_field.raw_value,
                xml_value=xml_field.raw_value,
            )
        )
