# BIM QA/QC Validation Engine

A production-ready, dependency-free (Python 3.11 standard library only)
validation engine for BIM element data exported as CSV or JSON. It
checks required parameters, duplicates, fire ratings, levels, and
category-specific rules from an external JSON configuration, then
produces CSV and JSON reports with compliance percentages and
category-level statistics.

## Installation

Python 3.11+ is required. No third-party packages are needed.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
# The package is used directly from the project root (no install step).
# Optionally, for a console script and editable install:
pip install -e .
```

Run tests with:

```bash
.venv/bin/python -m pytest
```

## Usage

```bash
# JSON report (default format), built-in rules
.venv/bin/python -m bim_qa data/sample_elements.csv

# JSON report with the bundled rules file
.venv/bin/python -m bim_qa data/sample_elements.csv \
    --config config/rules.json \
    --output report.json

# Both formats (sibling .csv derived from the .json output path)
.venv/bin/python -m bim_qa data/sample_elements.json \
    --config config/rules.json \
    --format both \
    --output report.json

# CSV report only, explicit paths
.venv/bin/python -m bim_qa data/sample_elements.csv \
    --format csv \
    --csv-output report.csv

# Verbose logging
.venv/bin/python -m bim_qa data/sample_elements.csv -v
```

After `pip install -e .`, the same interface is available as `bim-qa ...`.

### Exit codes

| Code | Meaning |
| ---- | ------- |
| 0 | Validation completed; no Critical or Warning violations (Info-only results exit 0). |
| 1 | Validation completed; at least one Critical or Warning violation (reports are still written). |
| 2 | Input or configuration error: unreadable/malformed input, missing required CSV columns, unsupported file type, or invalid/missing rules config. |
| 3 | Output error: a report could not be written. |

## What is validated

Required parameters: `ElementID`, `Category`, `Family`, `Type`,
`Level`, `FireRating`, `AssetID`, `Material` — plus any category-specific
required fields (for example `Hardware` for Doors, `DuctSize` for
Ducts, `Diameter` for Pipes).

| Check | Severity |
| ----- | -------- |
| Missing required value | Critical |
| Duplicate `ElementID` | Critical |
| Duplicate `AssetID` | Warning |
| Invalid fire rating (for the category) | Critical |
| Invalid level (for the category) | Warning |
| Material not allowed for the category | Warning |
| Unknown category (global rules applied) | Info |
| Missing optional value (`Description`, `Manufacturer`, ...) | Info |
| Generic material (`Generic`, `Unknown`, `TBD`, `N/A`, `None`) | Info |

Duplicate violations are reported on the second and later occurrences
only. Level, fire-rating, and material comparisons are
case-insensitive. A category declared with `"fire_rating_required":
false` (for example Windows) does not require `FireRating`.

**Compliance** = compliant elements / total elements × 100. An element
is compliant when it has no Critical or Warning violations; Info
violations do not affect compliance. For empty datasets, JSON reports
use `null` and CSV reports leave the compliance value empty.

## Input handling

* CSV: headers are matched case-insensitively; missing required
  columns are a parse error (exit 2). Blank rows are skipped.
* JSON: accepts a top-level array, or an object with an `"elements"`
  array. Missing keys become missing values (validated, not parse
  errors); non-object entries and malformed JSON are parse errors.
* Values are normalised everywhere: strings are stripped, whitespace-only
  values and JSON `null` become missing, JSON numbers/booleans become
  strings (`2` → `"2"`, `true` → `"true"`), and nested JSON values are
  serialised as sorted JSON strings.

## Configuration

Rules live in an external JSON file (see `config/rules.json`).
Global `required_fields`, `optional_fields`, `valid_levels`, and
`valid_fire_ratings` apply everywhere; `categories.<Name>` entries
override or extend them with `required_fields`, `optional_fields`,
`valid_levels`, `valid_fire_ratings`, `fire_rating_required`, and
`allowed_materials`. Omitting `--config` uses built-in defaults
equivalent to `config/rules.json`.

## Reports

* **JSON** (`write_json_report`): summary counts, `compliance_percentage`,
  `severity_counts`, `category_statistics`, and the full `violations`
  list.
* **CSV** (`write_csv_report`): a sectioned file — `# Summary`
  (Metric, Value), `# CategoryStatistics`, and `# Violations` — so
  compliance percentages and category statistics are present in CSV
  reports as well.

## Architecture

```
bim_qa/
  models.py      Domain dataclasses (Element, Violation, ValidationResult,
                 CategoryStats) and the compliance calculation. No I/O.
  config.py      RuleConfig / CategoryRules, load_config(), default_config().
  parsers.py     CSV/JSON -> Element only. Normalisation lives here.
  validators.py  validate_elements(elements, config) — pure logic, no I/O,
                 so it can later sit behind FastAPI, IfcOpenShell, or a
                 Revit adapter that produces Element objects.
  reports.py     CSV/JSON report writers.
  cli.py         argparse CLI, output resolution, exit codes, logging.
  __main__.py    python -m bim_qa entry point.
config/rules.json          Bundled category rules.
data/sample_elements.*     Synthetic CSV/JSON sample data.
tests/                     pytest suite (73 tests).
```

Design decisions: validation is deliberately independent of parsing;
parsers normalise once so validators only see `str | None` values;
all rule data is externalised; severity/compliance semantics are
centralised in `validators.py` and `models.calculate_compliance`.

## Examples

```bash
$ .venv/bin/python -m bim_qa data/sample_elements.csv --config config/rules.json --format both --output report.json
INFO bim_qa.cli: Validating 14 element(s) from data/sample_elements.csv
INFO bim_qa.cli: Compliance: 57.14% (8/14 compliant; Critical=10 Warning=5 Info=10)
INFO bim_qa.cli: JSON report written to report.json
INFO bim_qa.cli: CSV report written to report.csv
$ echo $?   # 1 — Critical/Warning violations found
```

```json
{
  "total_elements": 14,
  "compliant_elements": 8,
  "non_compliant_elements": 6,
  "compliance_percentage": 57.14,
  "severity_counts": { "Critical": 10, "Warning": 5, "Info": 10 },
  "category_statistics": {
    "Walls": { "total": 5, "compliant": 2, "non_compliant": 3,
               "compliance_percentage": 40.0, "critical_count": 9,
               "warning_count": 3, "info_count": 4 }
  },
  "violations": [
    { "element_id": "DOOR-002", "row_number": 5, "category": "Doors",
      "field": "FireRating", "code": "MISSING_REQUIRED",
      "severity": "Critical",
      "message": "Required field 'FireRating' is missing or empty." }
  ]
}
```

## Limitations

* CSV missing a required column is a hard error (exit 2) rather than a
  per-element violation, by design: the file structure cannot be
  interpreted reliably.
* Only CSV/JSON inputs; IFC/Revit adapters are future work, but the
  `Element` + `validate_elements` boundary is designed for them.
* Duplicate detection is exact-match on the normalised `ElementID` /
  `AssetID` strings (case-sensitive), unlike level/fire-rating checks.
* No schema versioning enforcement beyond the `version` field in the
  rules file.
