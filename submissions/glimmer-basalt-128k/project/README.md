# BIM QA/QC Validation Engine

A production-ready, standard-library-only Python 3.11 engine that
validates BIM element data from CSV and JSON files against
category-specific rules, and produces CSV/JSON reports with
compliance percentages and category-level statistics.

## Installation

Requires Python 3.11+. No third-party dependencies are needed.

```powershell
# Use the project's virtual environment
.venv\Scripts\python.exe --version

# Install the package (optional; tests run from the project root)
.venv\Scripts\python.exe -m pip install -e .
```

## Usage

```powershell
# Validate the bundled sample data; JSON report printed to stdout
.venv\Scripts\python.exe -m bim_qa data\sample_elements.csv

# Write both reports, using a custom rules file
.venv\Scripts\python.exe -m bim_qa data\sample_elements.json `
    --config config\default_rules.json `
    --json-output reports\validation.json `
    --csv-output reports\validation.csv

# Exit 1 also when Warning-level violations are present
.venv\Scripts\python.exe -m bim_qa data\sample_elements.csv --fail-on-warning
```

With no `--json-output` / `--csv-output`, the JSON report is printed
to stdout. Logs go to stderr.

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Validation completed; no Critical violations (Warnings allowed) |
| `1` | Validation completed; Critical violations found (or Warnings with `--fail-on-warning`) |
| `2` | Usage, configuration, or missing input-file error |
| `3` | Input file is malformed or has an unsupported extension |
| `4` | A report could not be written |

## Rules configuration

Rules live in an external JSON file (`config/default_rules.json`).
Global required fields, global allowed levels / valid fire ratings,
and per-category overrides (`required_fields`, `fire_rating_required`,
`allowed_levels`, `valid_fire_ratings`) are supported. A category
override replaces the global list; an empty override falls back to it.

Validated required parameters: `ElementID`, `Category`, `Family`,
`Type`, `Level`, `FireRating`, `AssetID`, `Material`.

## Validation behaviour

- **Missing values**: empty, whitespace-only, JSON `null`, and the
  sentinels `null`, `none`, `n/a` count as missing.
- **Duplicates**: second and later occurrences of an `ElementID` or
  `AssetID` are Critical; empty IDs are never counted as duplicates.
- **Fire ratings**: checked against the configured list plus patterns
  such as `60 min`, `EI 60`, `R30`, `1 hr`, bare `90`.
- **Levels**: checked against configured allowed levels, or a generic
  pattern (`L01`, `Level 3`, `Ground`, `Roof`) when no list is set.
  A numeric JSON level (`1`) is coerced to `L01`.
- **Inconsistent types**: numbers/booleans are coerced to strings;
  lists/dicts are reported as unusable. Key spellings such as
  `element_id` are canonicalised to `ElementID`.

### Severity

| Severity | Examples | Affects compliance? |
| --- | --- | --- |
| Critical | Missing ElementID/Category/Level; duplicates; invalid fire rating or level; missing fire rating when the category requires it | Yes |
| Warning | Missing other required fields; unknown category | Yes |
| Info | Whitespace trimming, type coercion, extra fields | No |

## Compliance calculation

```
compliance_percentage = compliant_elements / total_elements * 100
```

An element is compliant when it has no Critical or Warning
violations. Info violations do not affect compliance. For empty
datasets the percentage is `null` in JSON and an empty value in CSV.

## Reports

JSON: one document with totals, `compliance_percentage`,
`violation_counts_by_severity`, `category_statistics`, and
`violations`.

CSV: one `record_type` column distinguishes `summary` rows (one),
`category` rows (one per category), and `violation` rows.

## Architecture

Validation is deliberately independent of file parsing, so it can be
reused from FastAPI, IfcOpenShell or Revit:

```
bim_qa/
  models.py      # Severity, Violation, BimElement, CategoryStatistics,
                 # ValidationReport (dataclasses only)
  config.py      # RulesConfig, parse_config(), load_config()
  parsers.py     # load_csv() / load_json() / load_input() -> list[dict]
                 # (raw values preserved; no validation here)
  validators.py  # validate_elements(records, config) -> ValidationReport
                 # (normalisation + all rules; no file I/O)
  reporters.py   # write_json_report() / write_csv_report()
  cli.py         # argparse CLI, documented exit codes
  __main__.py    # python -m bim_qa
```

A future adapter only needs to turn its source (IFC, Revit API, HTTP
payload) into `list[Mapping[str, Any]]` and call
`validate_elements()`.

## Sample data

- `data/sample_elements.csv` — 13 rows mixing valid and defective
  elements (duplicates, invalid fire rating/level, missing fields).
- `data/sample_elements.json` — 6 rows including a numeric level,
  `null` values and whitespace-only fields.

## Testing

```powershell
.venv\Scripts\python.exe -m pytest
```

Covers parsers, configuration, validators (including edge cases),
reporters, the CLI exit codes, and end-to-end runs over the sample
data.
