"""
make_samples.py
===============
Generates test data to demonstrate the prototype:
  - return_ca.pdf : a tax return (text-based PDF)
  - return_ca.xml : the corresponding batch, with INTENTIONAL DISCREPANCIES.

Discrepancies seeded on purpose (to see the validator in action):
  * filing_status : PDF "Married/RDP"  vs  XML "Single"   -> VALUE_MISMATCH (ERROR)
  * total_tax     : PDF 2,870          vs  XML 2,970       -> VALUE_MISMATCH (ERROR)
  * primary_dob   : XML only (not printed in the PDF)      -> MISSING_IN_PDF (INFO, allowed)
  * healthcare    : XML only                               -> MISSING_IN_PDF (INFO, allowed)

Expected matches: SSN (with/without dashes), name, county, AGI, subtotal.
"""
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

HERE = Path(__file__).parent


def make_pdf(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=letter)
    _, height = letter
    y = height - 72
    lines = [
        "California Resident Income Tax Return - Form 540 (2025)",
        "",
        "Taxpayer Name: Samuel Smith Jr.",
        "SSN: 555-12-3456",
        "Principal Residence: Santa Clara",
        "Filing Status: Married/RDP",
        "",
        "Federal AGI 83,150",
        "Subtract line 14 from line 13 86,020",
        "Total Tax 2,870",
    ]
    c.setFont("Helvetica", 12)
    for line in lines:
        c.drawString(72, y, line)
        y -= 20
    c.save()


def make_xml(path: Path) -> None:
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<Return schemaVersion="2025v1.0">
  <!-- Technical/transmission section: the validator IGNORES it by design -->
  <TransmissionHeader>
    <Timestamp>2025-02-10T09:30:00</Timestamp>
    <TransmitterId>TX-000999</TransmitterId>
  </TransmissionHeader>

  <Filer>
    <Primary>
      <SSN>555123456</SSN>
      <Name>Samuel Smith Jr.</Name>
      <DateOfBirth>1985-06-15</DateOfBirth>
    </Primary>
  </Filer>

  <StateReturn>
    <PrincipalResidenceCounty>Santa Clara</PrincipalResidenceCounty>
    <FilingStatus>Single</FilingStatus>            <!-- DISCREPANCY: PDF says Married/RDP -->
    <FederalAGI>83150</FederalAGI>
    <SubtotalAfterSubtractions>86020</SubtotalAfterSubtractions>
    <TotalTax>2970</TotalTax>                      <!-- DISCREPANCY: PDF says 2,870 -->
    <HealthcareCoverage>true</HealthcareCoverage>  <!-- XML only, allowed -->
  </StateReturn>
</Return>
"""
    path.write_text(xml, encoding="utf-8")


if __name__ == "__main__":
    make_pdf(HERE / "return_ca.pdf")
    make_xml(HERE / "return_ca.xml")
    print("Samples generated in", HERE)
