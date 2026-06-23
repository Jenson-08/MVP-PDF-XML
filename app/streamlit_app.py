"""
streamlit_app.py
================
Minimal (optional) web interface for the MVP. Fulfills the "upload a
PDF and an XML" requirement with a simple screen, without investing in
advanced UI.

Run:
    cd pdf_xml_validator
    streamlit run app/streamlit_app.py

Deliberately lightweight: uploads the files, picks the profile, runs the
engine, and shows the summary + discrepancy table. Reuses the exact same
logic as the CLI (no duplicated rules).
"""
import sys
import tempfile
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from validator.engine import ValidationEngine          # noqa: E402
from validator.models import Severity                  # noqa: E402

st.set_page_config(page_title="PDF ↔ XML Validator (MVP)", layout="wide")
st.title("PDF ↔ XML Validator — MVP")
st.caption("Compares a tax return (PDF) against its batch (XML) and reports inconsistencies.")

profiles = sorted((ROOT / "config/profiles").glob("*.yaml"))
profile_path = st.selectbox("Mapping profile", profiles, format_func=lambda p: p.stem)

col1, col2 = st.columns(2)
pdf_file = col1.file_uploader("PDF file", type=["pdf"])
xml_file = col2.file_uploader("XML file", type=["xml"])

if st.button("Validate", type="primary", disabled=not (pdf_file and xml_file)):
    with tempfile.TemporaryDirectory() as tmp:
        pdf_path = Path(tmp) / "input.pdf"
        xml_path = Path(tmp) / "input.xml"
        pdf_path.write_bytes(pdf_file.getvalue())
        xml_path.write_bytes(xml_file.getvalue())

        engine = ValidationEngine.from_profile_path(str(profile_path))
        result = engine.run(str(pdf_path), str(xml_path))
        s = result.summary()

        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Fields", s["total_fields"])
        c2.metric("Matches", s["matches"])
        c3.metric("Errors", s["errors"])
        c4.metric("Warnings", s["warnings"])
        c5.metric("Status", s["status"])

        if result.discrepancies:
            st.subheader("Discrepancies")
            st.dataframe(
                [
                    {
                        "Severity": d.severity.value,
                        "Type": d.dtype.value,
                        "Field": d.label,
                        "PDF": d.pdf_value,
                        "XML": d.xml_value,
                        "Detail": d.message,
                    }
                    for d in result.discrepancies
                ],
                use_container_width=True,
            )
        else:
            st.success("No discrepancies ✔")
