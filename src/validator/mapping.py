"""
mapping.py
==========
Loads a "profile" from YAML and converts it into internal model objects.

The profile is the heart of the extensibility: per State/form, it defines
WHAT fields to compare, HOW to locate them in each document, and HOW to
compare them. Adding fields or a new State = edit/create a YAML file.
Zero code changes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

import yaml

from .models import FieldMapping


@dataclass
class Profile:
    """Represents a complete validation profile loaded from YAML."""
    name: str
    description: str
    namespaces: dict[str, str]
    fields: list[FieldMapping]
    schema_version_xpath: Optional[str] = None
    schema_version_expected: Optional[str] = None
    # List of 'key' values that may be missing from the XML without being an
    # error (implicit PDF lines mentioned in the KT: "enter amount from
    # another line").
    pdf_only_allowed: list[str] = field(default_factory=list)


def load_profile(path: str) -> Profile:
    with open(path, "r", encoding="utf-8") as fh:
        data: dict[str, Any] = yaml.safe_load(fh)

    fields = []
    for f in data.get("fields", []):
        fields.append(
            FieldMapping(
                key=f["key"],
                label=f.get("label", f["key"]),
                pdf_strategy=f["pdf"]["strategy"],
                pdf_args=f["pdf"],
                xml_xpath=f["xml"]["xpath"],
                comparator=f.get("comparator", "text"),
                required=f.get("required", False),
                options=f.get("options", {}),
            )
        )

    sv = data.get("schema_version", {}) or {}
    return Profile(
        name=data.get("profile", "unnamed"),
        description=data.get("description", ""),
        namespaces=data.get("xml", {}).get("namespaces", {}) or {},
        fields=fields,
        schema_version_xpath=sv.get("xml_xpath"),
        schema_version_expected=sv.get("expected"),
        pdf_only_allowed=data.get("pdf_only_allowed", []) or [],
    )
