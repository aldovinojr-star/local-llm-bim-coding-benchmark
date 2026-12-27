# BIM QA/QC Validation Engine

A production-ready, standard-library-only Python 3.11 engine that validates
BIM element data exported as CSV or JSON against required parameters and
category-specific rules, then reports compliance and category-level
statistics.

## Installation

Requires Python 3.11+ and pytest (dev only). No third-party runtime
dependencies are used.

```powershell
# From the project root, using the provided virtual environment:
.venv\Scripts\python.exe --version
.venv\Scripts\python.exe -m pip install -e .   # optional; only adds the `bim-qa` console script
```

The package also runs directly from the project root without installation:

```powershell
.venv\Scripts\python.exe -m bim_qa data\sample.csv
```

## Usage

```powershell
# Validate the shipped sample (writes reports\validation_report.{csv,json})
.venv\Scripts\python.exe -m bim_qa data\sample.csv

# JSON input, JSON report only, custom location
.venv\Scripts\python.exe -m bim_qa data\sample.json --report-format json --output-dir out --prefix check

# Custom rule set
.venv\Scripts\python.exe -m bim_qa data\sample.csv --config config\default_rules.json --verbose
```

Options: `input` (positional), `--config`, `--report-format {csv,json,both}`
(default `both`), `--output-dir` (default `reports`), `--prefix`
(default `validation_report`), `-v/--verbose`, `-q/--quiet`.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Validation completed; every element is compliant |
| 1 | Validation completed; one or more Critical/Warning violations found |
| 2 | Usage, input, or configuration error (missing/malformed file, missing CSV columns, invalid config) |
| 3 | A report could not be written |

## Validation rules

Required fields for every element: `ElementID`, `Category`, `Family`,
`Type`, `Level`, `FireRating`, `AssetID`, `Material`.

Detected issues, with severities:

| Rule | Severity | Trigger |
| --- | --- | --- |
| `MISSING_REQUIRED_FIELD` | Critical | Required field missing, null, or whitespace-only |
| `DUPLICATE_ELEMENT_ID` | Critical | ElementID seen before (2nd+ occurrence) |
| `DUPLICATE_ASSET_ID` | Critical | AssetID seen before (2nd+ occurrence) |
| `INVALID_FIRE_RATING` | Critical | FireRating outside the category/global allow-list |
| `INVALID_LEVEL` | Warning | Level outside the category/global allow-list |
| `UNKNOWN_CATEGORY` | Warning | Category has no rules in the config |
| `GENERIC_MATERIAL` / `GENERIC_FAMILY` | Info | Placeholder value such as `Generic` / `TBD` |

Category-specific `allowed_fire_ratings`, `allowed_levels`, and extra
`required_fields` are defined in an external JSON config
(`config/default_rules.json`); categories without an entry fall back to the
global `valid_fire_ratings` / `valid_levels` lists.

**Compliance** = `compliant elements / total elements × 100`, where an
element is compliant when it has no Critical or Warning violation. Info
violations do not affect compliance. For an empty dataset, JSON reports
`compliance_percentage: null` and the CSV `TOTAL` row leaves
`compliance_percentage` empty.

Malformed files, missing CSV columns, nulls, whitespace-only values, and
inconsistent data types (e.g. numeric `FireRating` in JSON) are handled
explicitly: parsers normalise values to `str | None` and raise a clear
`ParseError` for structural problems.

## Reports

- **JSON** — `summary` (totals, compliance, violations by severity),
  `category_statistics`, and the full `violations` list.
- **CSV** — two plain-CSV sections separated by a blank line: (1) category
  statistics plus a `TOTAL` row, (2) one row per violation.

## Architecture

```
bim_qa/
  models.py    Dataclasses, Severity enum, REQUIRED_FIELDS (no I/O)
  config.py    Loads/validates the external JSON rule configuration
  parsers.py   CSV/JSON -> BIMElement normalisation; ParseError on bad input
  validator.py Pure validation logic — no file I/O, reusable from FastAPI,
               IfcOpenShell or Revit adapters that build BIMElement objects
  reports.py   JSON/CSV report generation from a ValidationResult
  cli.py       argparse CLI + exit codes
  __main__.py  `python -m bim_qa` entry point
config/default_rules.json   Category-specific rules
data/sample.{csv,json}      Synthetic BIM data (valid + deliberately bad rows)
tests/                      pytest suite (parsers, validator, config, reports, CLI)
```

## Library usage

```python
from bim_qa.config import load_config
from bim_qa.parsers import load_file
from bim_qa.reports import generate_reports
from bim_qa.validator import validate_elements

config = load_config("config/default_rules.json")
result = validate_elements(load_file("data/sample.csv"), config)
print(result.summary.compliance_percentage)
generate_reports(result, output_dir="reports")
```

## Testing

```powershell
.venv\Scripts\python.exe -m pytest -q
```

## Limitations

- Input is tabular CSV/JSON only; native IFC/Revit ingestion is out of
  scope (adapters can feed `BIMElement` objects into `validate_elements`).
- Allow-lists are exact, case-sensitive string matches after stripping.
- No schema versioning/migrations for the rules config yet.
