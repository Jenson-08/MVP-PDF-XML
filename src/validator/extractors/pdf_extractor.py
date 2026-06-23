"""
pdf_extractor.py
================
Extracts values from a text-based PDF using pdfplumber.

Design strategy (key to "handling PDFs with different formats"):
    We do NOT rely on fixed coordinates. We extract all the text and apply
    strategies that tolerate layout changes:

      - "regex" : searches for a pattern in the full text and captures group 1.
                  Ideal when the data has a recognizable shape (SSN, amounts).
      - "anchor": searches for a label and captures the value that appears next
                  to it (same line) or on the following line. Tolerates the
                  form moving around, as long as the label still exists.

    Each State/form uses its own PROFILE (YAML) with the correct
    patterns/anchors. This way, supporting a new State = adding a YAML, not
    changing code.

Conscious MVP limitation: assumes a text-based PDF (not scanned). For
scanned PDFs, an OCR stage (pytesseract) would be added before this class.
"""
from __future__ import annotations

import re
from typing import Optional

import pdfplumber

from ..models import ExtractedField, Source


class PdfExtractor:
    """Reads the PDF once, stores the text, and resolves extraction strategies."""

    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.text = self._load_text(pdf_path)
        self.lines = [ln.strip() for ln in self.text.splitlines() if ln.strip()]

    @staticmethod
    def _load_text(pdf_path: str) -> str:
        chunks = []
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                chunks.append(page.extract_text() or "")
        return "\n".join(chunks)

    # ------------------------------------------------------------------ #
    # Main API
    # ------------------------------------------------------------------ #
    def get(self, key: str, strategy: str, args: dict) -> ExtractedField:
        """Dispatches to the strategy specified in the profile."""
        if strategy == "regex":
            raw = self._by_regex(args.get("pattern", ""))
            locator = f"regex:{args.get('pattern','')}"
        elif strategy == "anchor":
            raw = self._by_anchor(args.get("label", ""), args.get("look", "same_line"))
            locator = f"anchor:{args.get('label','')}"
        else:
            raw = None
            locator = f"unknown_strategy:{strategy}"

        present = raw is not None and raw.strip() != ""
        return ExtractedField(
            key=key,
            source=Source.PDF,
            raw_value=raw.strip() if present else None,
            present=present,
            locator=locator,
        )

    # ------------------------------------------------------------------ #
    # Strategies
    # ------------------------------------------------------------------ #
    def _by_regex(self, pattern: str) -> Optional[str]:
        if not pattern:
            return None
        m = re.search(pattern, self.text, flags=re.IGNORECASE)
        if not m:
            return None
        # group(1) if the pattern has a capture group; otherwise, the full match.
        return m.group(1) if m.groups() else m.group(0)

    def _by_anchor(self, label: str, look: str) -> Optional[str]:
        """
        Searches for 'label' in each line. Depending on 'look':
          - same_line: returns what follows the label on the same line.
          - next_line: returns the entire next line.
        """
        if not label:
            return None
        label_low = label.lower()
        for i, line in enumerate(self.lines):
            if label_low in line.lower():
                if look == "next_line":
                    return self.lines[i + 1] if i + 1 < len(self.lines) else None
                # same_line: strip the label and separators (":", spaces).
                idx = line.lower().index(label_low) + len(label_low)
                rest = line[idx:].lstrip(" :\t")
                return rest or None
        return None
