"""
xml_extractor.py
================
Extracts values from the XML/"batch" using XPath (lxml).

Why XPath: the batch XML carries a lot of technical/transmission information
that is NOT validated (as stated in the KT). With XPath we point exactly at
the tax-return-section nodes, ignoring the noise by construction.
"""
from __future__ import annotations

from typing import Optional

from lxml import etree

from ..models import ExtractedField, Source


class XmlExtractor:
    """Loads the XML once and resolves XPaths against it."""

    def __init__(self, xml_path: str, namespaces: Optional[dict[str, str]] = None):
        # recover=True tolerates imperfect XML without aborting (MVP robustness).
        parser = etree.XMLParser(recover=True)
        self.tree = etree.parse(xml_path, parser)
        self.root = self.tree.getroot()
        # If the XML uses a default namespace, we expose it as 'ns'.
        self.namespaces = namespaces or {}

    def _xpath(self, expr: str) -> list:
        try:
            return self.root.xpath(expr, namespaces=self.namespaces)
        except etree.XPathEvalError:
            return []

    def get(self, key: str, xpath: str) -> ExtractedField:
        """
        Resolves an XPath and returns the first text value found.
        Accepts both element nodes and attributes (@attr).
        """
        nodes = self._xpath(xpath)
        if not nodes:
            return ExtractedField.absent(key, Source.XML, locator=xpath)

        node = nodes[0]
        # lxml returns str for attributes/text(), and _Element for nodes.
        if isinstance(node, str):
            raw = node
        else:
            raw = node.text if node.text is not None else ""

        raw = (raw or "").strip()
        present = raw != ""
        return ExtractedField(
            key=key,
            source=Source.XML,
            raw_value=raw if present else None,
            present=present,
            locator=xpath,
        )

    def get_attribute(self, xpath: str) -> Optional[str]:
        """Shortcut to read a simple attribute (e.g. the schema version)."""
        nodes = self._xpath(xpath)
        if not nodes:
            return None
        return str(nodes[0]).strip()
