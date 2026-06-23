"""
reporting.py
============
Converts a ComparisonResult into readable outputs:

  - console (rich): quick summary for the analyst during a run.
  - HTML: shareable/archivable report with discrepancy detail.
  - JSON: structured output for future integration with other systems.

Separating reporting from the engine allows changing the format without
touching the logic.
"""
from __future__ import annotations

import json
from datetime import datetime

from rich.console import Console
from rich.table import Table

from .models import ComparisonResult, Severity

_SEV_COLOR = {Severity.ERROR: "red", Severity.WARNING: "yellow", Severity.INFO: "cyan"}


# --------------------------------------------------------------------------- #
# Console
# --------------------------------------------------------------------------- #
def print_console(result: ComparisonResult) -> None:
    console = Console()
    s = result.summary()
    status_color = "green" if s["status"] == "OK" else "red"

    console.rule(f"[bold]PDF ↔ XML Validation — profile: {result.profile}")
    console.print(
        f"Fields compared: [bold]{s['total_fields']}[/]   "
        f"Matches: [green]{s['matches']}[/]   "
        f"Discrepancies: [red]{s['discrepancies']}[/]   "
        f"(errors: {s['errors']}, warnings: {s['warnings']})"
    )
    console.print(f"Overall status: [bold {status_color}]{s['status']}[/]\n")

    if not result.discrepancies:
        console.print("[green]No discrepancies. ✔[/]")
        return

    table = Table(title="Discrepancies found", show_lines=True)
    table.add_column("Severity", no_wrap=True)
    table.add_column("Type", no_wrap=True)
    table.add_column("Field")
    table.add_column("PDF")
    table.add_column("XML")
    table.add_column("Detail")

    for d in result.discrepancies:
        color = _SEV_COLOR.get(d.severity, "white")
        table.add_row(
            f"[{color}]{d.severity.value}[/]",
            d.dtype.value,
            d.label,
            str(d.pdf_value if d.pdf_value is not None else "—"),
            str(d.xml_value if d.xml_value is not None else "—"),
            d.message,
        )
    console.print(table)


# --------------------------------------------------------------------------- #
# JSON
# --------------------------------------------------------------------------- #
def to_json(result: ComparisonResult, path: str) -> None:
    payload = {
        "summary": result.summary(),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "pdf": result.pdf_path,
        "xml": result.xml_path,
        "matches": [{"key": m.key, "label": m.label, "value": m.value} for m in result.matches],
        "discrepancies": [d.as_dict() for d in result.discrepancies],
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


# --------------------------------------------------------------------------- #
# HTML
# --------------------------------------------------------------------------- #
def to_html(result: ComparisonResult, path: str) -> None:
    s = result.summary()
    status_color = "#1a7f37" if s["status"] == "OK" else "#cf222e"
    sev_bg = {"ERROR": "#ffebe9", "WARNING": "#fff8c5", "INFO": "#ddf4ff"}

    rows = ""
    for d in result.discrepancies:
        bg = sev_bg.get(d.severity.value, "#ffffff")
        rows += f"""
        <tr style="background:{bg}">
          <td><b>{d.severity.value}</b></td>
          <td>{d.dtype.value}</td>
          <td>{d.label}</td>
          <td>{_esc(d.pdf_value)}</td>
          <td>{_esc(d.xml_value)}</td>
          <td>{d.message}</td>
        </tr>"""

    if not result.discrepancies:
        rows = '<tr><td colspan="6" style="text-align:center;color:#1a7f37">No discrepancies ✔</td></tr>'

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>PDF ↔ XML Validation Report</title>
<style>
 body{{font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;margin:2rem;color:#1f2328}}
 h1{{font-size:1.4rem}} .muted{{color:#656d76}}
 .cards{{display:flex;gap:1rem;flex-wrap:wrap;margin:1rem 0}}
 .card{{border:1px solid #d0d7de;border-radius:8px;padding:.8rem 1.1rem;min-width:120px}}
 .card b{{display:block;font-size:1.5rem}}
 table{{border-collapse:collapse;width:100%;font-size:.9rem}}
 th,td{{border:1px solid #d0d7de;padding:.5rem .6rem;text-align:left;vertical-align:top}}
 th{{background:#f6f8fa}}
 .status{{color:{status_color};font-weight:700}}
</style></head><body>
 <h1>PDF ↔ XML Validation Report</h1>
 <p class="muted">Profile: <b>{result.profile}</b> · Generated: {datetime.now():%Y-%m-%d %H:%M}</p>
 <p class="muted">PDF: {result.pdf_path}<br>XML: {result.xml_path}</p>
 <div class="cards">
   <div class="card"><span class="muted">Fields</span><b>{s['total_fields']}</b></div>
   <div class="card"><span class="muted">Matches</span><b style="color:#1a7f37">{s['matches']}</b></div>
   <div class="card"><span class="muted">Errors</span><b style="color:#cf222e">{s['errors']}</b></div>
   <div class="card"><span class="muted">Warnings</span><b style="color:#9a6700">{s['warnings']}</b></div>
   <div class="card"><span class="muted">Status</span><b class="status">{s['status']}</b></div>
 </div>
 <h2>Discrepancy detail</h2>
 <table>
   <thead><tr><th>Severity</th><th>Type</th><th>Field</th><th>PDF</th><th>XML</th><th>Detail</th></tr></thead>
   <tbody>{rows}</tbody>
 </table>
</body></html>"""

    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)


def _esc(value) -> str:
    if value is None:
        return "—"
    return (str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
