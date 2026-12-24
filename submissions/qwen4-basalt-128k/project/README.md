# BIM QA/QC Validation Engine

A production-ready, dependency-free validation engine for BIM element data.
It reads element datasets from **CSV** or **JSON**, validates them against
**category-specific rules** defined in an external JSON configuration, and
produces **CSV/JSON compliance reports** with per-category statistics.

Built with Python 3.11, the standard library only, and pytest for testing.

## Features

- Reads BIM element data from CSV and JSON files (BOM-tolerant, whitespace-safe).
- Validates the required parameters: `ElementID`, `Category`, `Family`, `Type`,
  `Level`, `FireRating`, `AssetID`, `Material`.
- External JSON rule configuration with per-category overrides
  (extra required fields, allowed fire ratings, allowed levels, ID patterns).
- Detects missing required values, duplicate ElementIDs, duplicate AssetIDs,
  invalid fire ratings, invalid levels, unknown categories and naming-convention
  violations.
- Robust against malformed files, missing columns, whitespace-only values,
  `null` values and inconsistent data types (numbers are coerced, containers
  are rejected with a clear error).
- Severity levels: **Critical**, **Warning**, **Info**.
- Compliance percentage with category-level statistics; empty datasets report
  `null` (JSON) / empty cell (CSV).
- argparse CLI with documented exit codes and structured logging.

## Project layout

```
bim_qaqc/
  __init__.py      Package metadata and layer overview
  models.py        Dataclasses/enums: BIMElement, Violation, Severity (no I/O)
  config.py        Rule configuration loading + strict schema validation
  parser.py        CSV/JSON file parsing — the ONLY I/O boundary
  validators.py    Pure validation engine (no file access)
  report.py        Compliance statistics + CSV/JSON report writers
  cli.py           argparse command-line interface
  __main__.py      Enables `python -m bim_qaqc`
config/
  default_rules.json   Shipped default rule configuration
data/
  sample_elements.csv  Synthetic sample dataset (16 elements, known defects)
  sample_elements.json Synthetic JSON sample (8 elements, nulls/numbers)
tests/               89 pytest cases (parser, config, validators, report, CLI, e2e)
```

## Installation

No third-party dependencies are required.

```powershell
# Python 3.11+ with an existing virtual environment:
.venv\Scripts\python.exe --version

# Development dependencies (pytest) are already installed in .venv.
# Run tests with:
.venv\Scripts\python.exe -m pytest
```

## Usage

```powershell
# Validate the sample CSV against the shipped rules
.venv\Scripts\python.exe -m bim_qaqc data\sample_elements.csv

# Explicit rules file and report locations
.venv\Scripts\python.exe -m bim_qaqc data\sample_elements.json `
    --rules config\default_rules.json `
    --report-json reports\result.json `
    --report-csv reports\result.csv

# Only fail on Critical violations; quiet mode
.venv\Scripts\python.exe -m bim_qaqc dataset.csv --fail-on critical --quiet
```

### Exit codes

| Code | Meaning |
|------|---------|
| `0`  | Validation completed; no violation met the `--fail-on` threshold. |
| `1`  | Non-compliant: at least one violation met the `--fail-on` threshold. |
| `2`  | Data/config error: missing file, malformed input, missing columns, invalid rules, unwritable report. |
| `3`  | Unexpected internal error. |
| `64` | Command-line usage error (unknown option, missing argument). |

### CLI options

| Option | Description |
|--------|-------------|
| `input` (positional) | Dataset path (`.csv` or `.json`). |
| `-r`, `--rules PATH` | Rule configuration file (default: `config/default_rules.json`). |
| `--report-json PATH` | JSON report output (default: `<input stem>_report.json`). |
| `--report-csv PATH` | CSV report output (default: `<input stem>_report.csv`). |
| `--fail-on {critical,warning,any,never}` | Exit-code threshold (default: `warning`). |
| `-v`, `--verbose` | Debug logging. |
| `-q`, `--quiet` | Warnings/errors only. |
| `--version` | Print version. |

## Rule configuration

`config/default_rules.json` drives all validation:

```json
{
  "version": "1.0",
  "required_fields": ["ElementID", "Category", "Family", "Type",
                      "Level", "FireRating", "AssetID", "Material"],
  "valid_levels": ["L00", "L01", "L02", "L03", "RF"],
  "valid_fire_ratings": ["1HR", "2HR", "4HR"],
  "categories": {
    "Door": { "valid_fire_ratings": ["1HR", "2HR", "90MIN"] },
    "Equipment": { "required_fields": ["PowerRating"] },
    "CurtainWall": { "required_fields": ["SystemID"] }
  },
  "id_patterns": {
    "ElementID": "^[A-Z]{2,6}-\\d{5}$",
    "AssetID": "^AST-\\d{6}$"
  },
  "severities": { "duplicate_asset_id": "Warning", "...": "..." }
}
```

Semantics:

- A category's `valid_fire_ratings` / `valid_levels` **replace** the global
  list for that category; `required_fields` **adds** category-mandatory fields.
- `id_patterns` are full-match regular expressions checked only when a value
  is present.
- `severities` optionally overrides the built-in severity of each rule id
  (`required_field_missing`, `category_field_missing`, `duplicate_element_id`,
  `duplicate_asset_id`, `invalid_fire_rating`, `invalid_level`,
  `unknown_category`, `element_id_pattern`, `asset_id_pattern`).
- The configuration is validated strictly at load time; problems raise a
  `ConfigError` (CLI exit code `2`) with an actionable message.

## Reports

**JSON** — full machine-readable report:

```json
{
  "report_version": "1.0",
  "generated_at": "2026-12-23T20:01:53+00:00",
  "input_file": "data/sample_elements.csv",
  "summary": {
    "total_elements": 16,
    "compliant_elements": 8,
    "non_compliant_elements": 8,
    "compliance_percent": 50.0,
    "violations": { "Critical": 7, "Warning": 4, "Info": 2, "Total": 13 }
  },
  "category_statistics": [ { "category": "Door", "...": "..." } ],
  "violations": [ { "rule": "...", "severity": "...", "message": "..." } ]
}
```

**CSV** — three sections (`SUMMARY`, `CATEGORY_STATISTICS`, `VIOLATIONS`)
separated by blank lines, with `#` header comments.

### Compliance rules

```
compliance % = compliant elements / total elements * 100
```

An element is **compliant** when it has no Critical or Warning violations.
Info violations never affect compliance. For empty datasets the compliance
percentage is `null` in JSON and an empty cell in CSV.

## Architecture

```
files ──> parser.py ──> BIMElement ──> validators.py ──> Violation ──> report.py ──> CSV/JSON
                          ▲                ▲
                        config.py ─────────┘ (RuleConfig)
```

- **`parser.py` is the only I/O boundary.** It normalises raw data into
  `BIMElement` objects and raises `BIMDataError` for structural problems.
- **`validators.py` is pure**: it consumes `BIMElement` + `RuleConfig` and
  returns `Violation` objects. It never touches the filesystem.
- **`report.py`** is pure computation plus serialisation.

### Integration examples

Because validation is decoupled from parsing, new front-ends need only build
`BIMElement` lists in memory:

```python
from bim_qaqc.config import load_rule_config
from bim_qaqc.models import BIMElement
from bim_qaqc.validators import ValidationEngine
from bim_qaqc.report import build_report

engine = ValidationEngine(load_rule_config("config/default_rules.json"))

# FastAPI: request body -> elements
elements = [BIMElement(source_index=i, values=row) for i, row in enumerate(rows)]
violations = engine.validate(elements)
summary = build_report(elements, violations)
```

The same pattern applies to IfcOpenShell (map IFC properties to the field
names) and Revit (read parameter values from `Element` objects).

## Testing

```powershell
.venv\Scripts\python.exe -m pytest          # full suite (89 tests)
.venv\Scripts\python.exe -m pytest -v       # verbose
.venv\Scripts\python.exe -m pytest tests\test_validators.py   # one module
```

Coverage spans parsing/normalisation, configuration schema errors, every
validation rule, severity ordering, compliance maths (including empty
datasets and Info-only elements), report serialisation, all CLI exit codes
and end-to-end runs of both sample datasets.

## Limitations

- Duplicate detection is exact-match (case-sensitive) on the normalised value;
  near-duplicates (e.g. `DOOR-1` vs `DOOR-00001`) are not detected.
- Fire-rating/level allow-lists are enumerated strings; numeric rating scales
  (e.g. ">= 60 minutes") would need a custom rule extension.
- Reports are written synchronously; very large datasets (>100k elements) may
  benefit from streaming writers.
- The default rule path assumes the repository layout; production deployments
  should always pass `--rules` explicitly.
