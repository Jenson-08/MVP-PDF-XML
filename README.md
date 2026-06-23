# PDF ↔ XML Validator — Functional Prototype (MVP)

Prototype that **reads a related PDF and XML, extracts the relevant information from both, compares it, and generates an inconsistency report**. Its purpose is to **validate the feasibility** of a more robust solution down the line, prioritizing simplicity, maintainability, and development speed.

> Based on the real-world case described in the Knowledge Transfer meeting: comparing the tax return (PDF) against its "batch" (XML) field by field, detecting bidirectional missing fields and value differences, with a design that's **extensible via configuration**.

---

## Quick start

```bash
# 1) Install dependencies
pip install -r requirements.txt

# 2) Generate the sample PDF + XML (with intentional discrepancies)
python samples/make_samples.py
```

**Option A — Web UI:**

```bash
streamlit run app/streamlit_app.py
```

Opens in the browser. Pick the mapping profile, upload a PDF and an XML, and click **Validate** to see the summary and discrepancy table.

**Option B — CLI:**

```bash
python cli.py --pdf samples/return_ca.pdf \
              --xml samples/return_ca.xml \
              --profile config/profiles/ca_form540.yaml \
              --html reports/report.html \
              --json reports/report.json
```

Prints a colored summary table to the console and, if `--html`/`--json` are given, also writes those reports. Exit code is `1` if there are errors (handy for CI).

See [section 9](#9-how-to-run) for more detail and how to run the tests.

---

## 1. What it does (requirement coverage)

| # | Requirement | How it's met |
|---|-----------|----------------|
| 1 | Upload a PDF and an XML | CLI (`cli.py`) and minimal web app (`app/streamlit_app.py`) |
| 2 | Extract and structure the info | `extractors/` → `ExtractedField` model |
| 3 | Identify equivalent fields | YAML profile (`config/profiles/*.yaml`) with PDF↔XML mapping |
| 4 | Compare values | `comparators.py` + `normalizers.py` |
| 5 | Detect differences/missing fields/inconsistencies | `engine.py` → `Discrepancy` (7 types) |
| 6 | Summary of matches and discrepancies | `ComparisonResult.summary()` + console |
| 7 | Readable report | `reporting.py` → console, **HTML**, and **JSON** |
| 8 | Easily extensible | YAML profiles + comparator registry + global rules |

---

## 2. Simplest architecture for an MVP

Single-pass linear pipeline, with no database or external services:

```
  PDF ─┐
       ├─►  Extractors  ─►  Normalization  ─►  Mapping  ─►  Comparison  ─►  Report
  XML ─┘     (text/XPath)    (canonical value)  (profile)   (+ rules)     (console/HTML/JSON)
                                                   ▲
                                          config/profiles/*.yaml
```

Key decision: **business logic lives in configuration (YAML), not in code.** The engine is generic; each State/form is a profile. This gives real extensibility without rewriting anything and keeps the core small and testable.

Layers:
- **Extraction** (`extractors/`): obtains raw values from the PDF (pdfplumber) and the XML (lxml/XPath).
- **Normalization** (`normalizers.py`): converts values to canonical form (SSN without dashes, amounts without separators, ISO dates, "blank↔zero" rule).
- **Comparison** (`comparators.py` + `engine.py`): matches per profile, compares, and classifies findings.
- **Global rules** (`engine.py`): schema version and required fields.
- **Reporting** (`reporting.py`): console, HTML, and JSON.

---

## 3. Recommended technologies

| Need | Choice | Why |
|-----------|----------|---------|
| Language | **Python 3.11+** | Mature PDF/XML ecosystem; fast development |
| PDF reading | **pdfplumber** | Good text and table extraction in text-based PDFs |
| XML processing | **lxml** | Robust XPath; ignores transmission "noise" by design |
| Configuration/mapping | **PyYAML** | Profiles readable and editable by analysts, not just devs |
| Data comparison | **Custom code** (normalizers + comparators) | Tax-specific rules (blank↔zero, tolerances) |
| Console report | **rich** | Tables and color with no effort |
| Shareable report | **HTML/JSON** (stdlib) | HTML for humans, JSON for future integration |
| Minimal UI | **Streamlit** (optional) | Upload screen in minutes, no dedicated frontend |
| Testing | **pytest** | Standard; tests are already included |
| OCR (future) | pytesseract + pdf2image | Only if scanned PDFs show up |

---

## 4. Folder structure

```
pdf_xml_validator/
├── README.md                      # This document (design + usage)
├── requirements.txt
├── cli.py                         # Command-line entry point
├── config/
│   └── profiles/
│       └── ca_form540.yaml        # Mapping profile (1 file per form/State)
├── src/validator/
│   ├── models.py                  # Internal data model (dataclasses)
│   ├── mapping.py                 # YAML profile loading
│   ├── normalizers.py             # Value normalization
│   ├── comparators.py             # Extensible comparator registry
│   ├── engine.py                  # Pipeline orchestration + global rules
│   ├── reporting.py               # Console / HTML / JSON reports
│   └── extractors/
│       ├── pdf_extractor.py       # PDF extraction (regex / anchor)
│       └── xml_extractor.py       # XML extraction (XPath)
├── app/
│   └── streamlit_app.py           # Minimal web UI (optional)
├── samples/
│   ├── make_samples.py            # Generates the test PDF and XML
│   ├── return_ca.pdf              # Sample PDF
│   └── return_ca.xml              # Sample XML (with intentional discrepancies)
├── reports/                       # Generated HTML/JSON outputs
└── tests/
    └── test_engine.py             # Unit and integration tests
```

---

## 5. Internal data model

Four simple structures (in `models.py`) represent the entire flow:

- **`ExtractedField`** — a value extracted from a document: `key`, `source` (PDF/XML), `raw_value`, `norm_value`, `present`, `locator` (xpath or pattern, for traceability).
- **`FieldMapping`** — how to locate and compare a field: PDF strategy/arguments, XML XPath, `comparator`, `required`, `options`. Built from the YAML profile.
- **`Discrepancy`** — a finding: `dtype` (one of 7 types), `severity` (ERROR/WARNING/INFO), `pdf_value`, `xml_value`, `message`.
- **`ComparisonResult`** — the complete result: list of `Match` + list of `Discrepancy` + summary metrics (`n_matches`, `n_errors`, `is_clean`, …).

Discrepancy types (`DiscrepancyType`): `VALUE_MISMATCH`, `MISSING_IN_PDF`, `MISSING_IN_XML`, `MISSING_IN_BOTH`, `REQUIRED_MISSING`, `SCHEMA_VERSION_MISMATCH`, `RULE_VIOLATION`.

---

## 6. Complete processing flow

1. **Load profile** (`load_profile`) → list of `FieldMapping` + global rules.
2. **Extract PDF** (`PdfExtractor`) → full text and lines.
3. **Extract XML** (`XmlExtractor`) → tree queryable via XPath.
4. **Global rule: schema version** → if it doesn't match the expected one, `SCHEMA_VERSION_MISMATCH` (ERROR).
5. **For each field in the profile:**
   a. Locate the value in the PDF (regex/anchor) and in the XML (XPath).
   b. Normalize both sides according to the field's comparator.
   c. **Evaluate presence (bidirectional detection):**
      - in neither + required → `REQUIRED_MISSING`
      - only in PDF → `MISSING_IN_XML` (ERROR if required, otherwise WARNING)
      - only in XML → `MISSING_IN_PDF` (INFO if in `pdf_only_allowed`, otherwise WARNING)
   d. **If both present:** compare; match → `Match`, no match → `VALUE_MISMATCH` (ERROR).
6. **Aggregate results** into `ComparisonResult`.
7. **Report** to console + HTML + JSON. The CLI returns **exit code 1** if there are errors (ready for automation/CI).

---

## 7. Strategy for PDFs with different formats/layouts

The most fragile point of any PDF↔data comparator. Decisions made to make it resilient:

1. **No fixed coordinates.** The full text is extracted and values are located by **pattern** (`regex`) or by **nearby label** (`anchor`). If the form is reorganized, as long as the label/pattern still exists, it keeps working.
2. **One profile per form/State.** Supporting a new State = **create a YAML**, no code changes. This reflects the reality described in the KT: each State has its own layout and rules.
3. **Explicit mapping of different names.** The PDF says "Subtract line 14 from line 13" and the XML says `SubtotalAfterSubtractions`; the profile links them. Field names are never assumed to match.
4. **List of legitimate exceptions** (`pdf_only_allowed`): fields that are in the XML but not printed (date of birth, healthcare) are flagged as INFO, not as an error — avoiding the false positives mentioned in the KT.
5. **Graceful degradation:** if a field can't be located, it's marked `present=False` instead of breaking the run.
6. **Future path for scanned PDFs:** insert an OCR stage (pytesseract) before the extractor, without changing the rest of the pipeline.

---

## 8. Limitations and risks of the initial approach

- **Assumes a text-based PDF.** A scanned PDF requires OCR (not included in the MVP).
- **Regex/anchor extraction requires tuning the profile** per form; this is configuration work, not automatic.
- **The mapping is maintained manually** per State/form (matches the current operational reality).
- **Does not cover 2D barcode or grid placement** — deliberately out of scope for the MVP (low priority per the KT).
- **Does not automatically detect "implicit lines"** in the PDF; handled via the exception list in the profile.
- **Limited normalization** to the covered cases (text, numeric/amount, SSN, date); new formats require adding a normalizer.
- **Risk of false positives/negatives** if the profile's pattern is miscalibrated → mitigated with tests and human review of the report.
- **No persistence or audit trail** yet: the MVP runs and reports, but doesn't keep history (a natural future extension).

---

## 9. How to run

```bash
# 1) Install dependencies
pip install -r requirements.txt

# 2) Generate the samples (PDF + XML with intentional discrepancies)
python samples/make_samples.py

# 3) Run the validator (console + HTML + JSON)
python cli.py --pdf samples/return_ca.pdf \
              --xml samples/return_ca.xml \
              --profile config/profiles/ca_form540.yaml \
              --html reports/report.html \
              --json reports/report.json

# 4) (Optional) Web interface to upload files
streamlit run app/streamlit_app.py

# 5) Tests
python tests/test_engine.py        # or:  python -m pytest -q
```

---

## 10. How to extend (the 3 extension points)

1. **Add a field** → add a block in the profile's YAML (no code).
2. **Add a form/State** → copy a YAML and adjust patterns/XPaths.
3. **Add a comparison method** → register a comparator:

   ```python
   # in comparators.py
   @register("money_tol")
   def _money_tol(a, b, options):
       if a is None or b is None:
           return a == b
       return abs(float(a) - float(b)) <= options.get("tolerance", 0.0)
   ```

   and use it in the profile with `comparator: money_tol`.

In the future, custom business rules (e.g. "if there's no spouse, field 13 must be blank or zero") can be added as rule functions invoked by the engine, following the same registration pattern.
