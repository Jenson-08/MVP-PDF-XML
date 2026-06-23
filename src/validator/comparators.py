"""
comparators.py
==============
Registry of comparison strategies. Each comparator decides whether two
already-normalized values are equivalent.

Extensibility point #1 of the MVP:
    to add a new way of comparing, write a function and register it with
    @register("name"). No need to touch the engine.

Example of a future extension (rounding tolerance on amounts):

    @register("money_tol")
    def _money_tol(a, b, options):
        if a is None or b is None:
            return a == b
        return abs(float(a) - float(b)) <= options.get("tolerance", 0.0)
"""
from __future__ import annotations

from typing import Callable, Optional

# Signature of a comparator: (norm_pdf_value, norm_xml_value, options) -> bool
Comparator = Callable[[Optional[str], Optional[str], dict], bool]

_REGISTRY: dict[str, Comparator] = {}


def register(name: str) -> Callable[[Comparator], Comparator]:
    """Decorator to register a comparator under a name."""
    def _decorator(fn: Comparator) -> Comparator:
        _REGISTRY[name] = fn
        return fn
    return _decorator


def get_comparator(name: str) -> Comparator:
    """Returns the registered comparator; falls back to 'text' if it doesn't exist."""
    return _REGISTRY.get(name, _REGISTRY["text"])


# --------------------------------------------------------------------------- #
# Base comparators
# --------------------------------------------------------------------------- #
@register("text")
def _cmp_exact(a: Optional[str], b: Optional[str], options: dict) -> bool:
    """Exact equality over already-normalized values."""
    return a == b


@register("numeric")
@register("money")
def _cmp_numeric(a: Optional[str], b: Optional[str], options: dict) -> bool:
    """
    Numeric equality with optional tolerance (options['tolerance']).
    If either value is not convertible, compares as text.
    """
    if a is None or b is None:
        return a == b
    try:
        tol = float(options.get("tolerance", 0))
        return abs(float(a) - float(b)) <= tol
    except (ValueError, TypeError):
        return a == b


@register("ssn")
def _cmp_ssn(a: Optional[str], b: Optional[str], options: dict) -> bool:
    return a == b


@register("date")
def _cmp_date(a: Optional[str], b: Optional[str], options: dict) -> bool:
    return a == b
