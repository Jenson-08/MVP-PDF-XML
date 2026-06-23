#!/usr/bin/env python3
"""
cli.py
======
Command-line entry point for the prototype.

Usage:
    python cli.py --pdf samples/return_ca.pdf \
                  --xml samples/return_ca.xml \
                  --profile config/profiles/ca_form540.yaml \
                  --html reports/report.html \
                  --json reports/report.json
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow running the script directly without installing the package.
sys.path.insert(0, str(Path(__file__).parent / "src"))

from validator.engine import ValidationEngine          # noqa: E402
from validator.reporting import print_console, to_html, to_json  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="PDF ↔ XML Validator (MVP)")
    ap.add_argument("--pdf", required=True, help="Path to the tax return PDF")
    ap.add_argument("--xml", required=True, help="Path to the XML/batch file")
    ap.add_argument("--profile", required=True, help="Mapping profile (YAML)")
    ap.add_argument("--html", help="Output path for the HTML report")
    ap.add_argument("--json", help="Output path for the JSON report")
    args = ap.parse_args()

    engine = ValidationEngine.from_profile_path(args.profile)
    result = engine.run(args.pdf, args.xml)

    print_console(result)
    if args.html:
        to_html(result, args.html)
        print(f"\nHTML report: {args.html}")
    if args.json:
        to_json(result, args.json)
        print(f"JSON report: {args.json}")

    # Exit code != 0 if there are errors -> useful for automation/CI.
    return 0 if result.is_clean else 1


if __name__ == "__main__":
    raise SystemExit(main())
