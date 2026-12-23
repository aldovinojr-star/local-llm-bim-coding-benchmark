# BIM QA/QC Validation Engine

A production-ready, standard-library-only Python 3.11 engine that validates
BIM element data exported as **CSV or JSON** against configurable QA/QC
rules, and emits compliance reports.

## Installation

Requires Python 3.11+. No third-party dependencies for the application;
`pytest` is only needed to run the tests.

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install pytest   # tests only; already present in .venv
```

## Usage

```bash
# Validate the sample data (writes .json, _violations.csv, _summary.csv)
.venv/bin/python -m bim_qa validate \
    --input data/sample_elements.csv \
    --config config/rules.json \
    --output reports/sample_report \
    --format both

# JSON only
.venv/bin/python -m bim_qa validate --input data/sample_elements.json \
    --config config/rules.json --output reports/json_report --format json

# CSV only, failing the build on Warnings as well as Critical findings
.venv/bin/python -m bim_qa validate --input data/sample_elements.csv \
    --config config/rules.json --output reports/csv_report \
    --format csv --fail-on-warning

.venv/bin/python -m pytest          # run the test suite
```

CLI options: `--input` (required, `.csv`/`.json`), `--config` (default
`config/rules.json`), `--output` (report path prefix, default
`validation_report`), `--format {json,csv,both}`, `--fail-on-warning`,
`--verbose`, `--quiet`.

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Validation completed; no Critical violations (Warnings/Info do not change this). |
| `1` | Validation completed but Critical violations were found. Reports are still written. With `--fail-on-warning`, Warnings also cause `1`. |
| `2` | Usage, configuration or input error: missing/unreadable input or config file, malformed JSON, unsupported format, or invalid arguments. |

## What is validated

Required parameters: `ElementID`, `Category`, `Family`, `Type`, `Level`,
`FireRating`, `AssetID`, `Material`.

Detections: missing required values (including null / whitespace-only),
duplicate `ElementID`s, duplicate `AssetID`s, invalid fire ratings
(category-specific allowed lists, with `60 minutes`, `1 hr`, `60` accepted
as aliases), invalid levels, unknown categories, disallowed materials, and
unusable data types (booleans, lists, objects).

### Severity defaults (overridable in the config file)

| Finding | Severity |
| --- | --- |
| Missing `ElementID`, `Category`, `AssetID` | Critical |
| Missing `Family`, `Type`, `Level`, `Material`, `FireRating` (non-fire-rated category) | Warning |
| Missing `FireRating` for a fire-rated category | Critical |
| Duplicate `ElementID` | Critical |
| Duplicate `AssetID` | Warning |
| Invalid fire rating | Critical |
| Invalid level, unknown category, disallowed material, invalid type | Warning |
| Level/fire-rating written in a non-canonical but valid form | Info |

## Compliance

```
compliance_percentage = compliant_elements / total_elements * 100
```

An element is **compliant** when it has no Critical or Warning violations;
Info violations do not affect compliance. For an empty dataset the JSON
report uses `null` and the CSV summary leaves the field empty.

## Configuration

`config/rules.json` defines valid levels, the global fire-rating list,
per-field missing severities, rule severities, and `category_rules`
(required fields, `valid_materials`, `allowed_fire_ratings`,
`fire_rating_required`). Missing keys fall back to built-in defaults;
malformed values raise a clear config error.

## Architecture

```
bim_qa/
  models.py     Dataclasses: BimElement, Violation, ValidationResult, ...
                + normalisation of raw values (null/whitespace/numbers).
  config.py     External JSON rule loading -> ValidationConfig / CategoryRule.
  parsers.py    CSV/JSON -> ParseResult[BimElement]; no validation logic.
  validator.py  Pure validation: Validator(config).validate(elements).
                Fire-rating canonicalisation, duplicates, category rules.
  reports.py    JSON report dict, violations CSV, summary CSV.
  cli.py        argparse CLI, logging, exit codes.
  __main__.py   python -m bim_qa
tests/          pytest suite (models/config, parsers, validator, reports/CLI)
data/           Synthetic sample CSV and JSON
config/         Sample validation rules
```

The validator operates only on `BimElement` objects, so FastAPI, IfcOpenShell
or Revit adapters can feed it natively parsed elements without touching the
file-parsing or reporting layers.

## Examples

Sample CSV summary (overall row + one row per category):

```csv
scope,category,total_elements,compliant_elements,compliance_percentage,critical,warning,info
overall,,15,7,46.67,3,5,2
category,Walls,3,2,66.67,1,0,1
...
```

Sample JSON report excerpt:

```json
{
  "source_file": "data/sample_elements.csv",
  "summary": {
    "total_elements": 15,
    "compliant_elements": 7,
    "compliance_percentage": 46.67,
    "critical": 3,
    "warning": 5,
    "info": 2,
    "total_violations": 10
  }
}
```

## Limitations

- File-based adapters only (CSV/JSON); IFC/Revit/FastAPI integrations are
  intended future layers that reuse `Validator`.
- Fire ratings are matched by canonical minutes; non-numeric ratings such
  as "BS EN 13501-1 A2-s1,d0" are rejected unless added to the config.
- CSV headers are matched case-sensitively after stripping whitespace.
