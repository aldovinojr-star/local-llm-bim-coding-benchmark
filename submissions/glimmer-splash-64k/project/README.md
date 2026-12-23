# BIM QA/QC Validation Engine

A production-ready, standard-library-only Python 3.11 engine that validates
BIM element data exported as CSV or JSON against category-specific
QA/QC rules and produces CSV/JSON compliance reports.

## Features

- Reads CSV and JSON element files (JSON as a top-level list or an
  object with an `"elements"` list).
- Validates the required parameters: `ElementID`, `Category`, `Family`,
  `Type`, `Level`, `FireRating`, `AssetID`, `Material`.
- Applies category-specific rules from an external JSON configuration
  (`config/rules.json`): per-category required fields, valid levels,
  valid fire ratings, and fire-rating requirement.
- Detects missing required values, duplicate `ElementID`s and
  `AssetID`s, invalid fire ratings, invalid levels, unknown categories,
  and placeholder materials.
- Handles malformed files, missing columns, whitespace-only values,
  JSON `null`s, and inconsistent data types (numbers/booleans are
  normalized to strings; headers/keys match case-insensitively).
- Severity levels: **Critical**, **Warning**, **Info**.
- Compliance = compliant elements / total elements × 100. An element is
  compliant when it has no Critical or Warning violation; Info
  violations do not affect compliance. Empty datasets report compliance
  as `null` in JSON and an empty value in CSV.

## Installation

Requires Python 3.11. No third-party dependencies are used by the
application code.

```sh
python3.11 -m venv .venv
.venv/bin/pip install pytest   # test dependency only
```

Optionally install the package and console script:

```sh
.venv/bin/pip install .
bim-qa-qc --help
```

## Usage

```sh
# Built-in rules, JSON report printed to stdout
.venv/bin/python -m bim_qaqc data/sample_elements.csv

# External rules + both report formats
.venv/bin/python -m bim_qaqc data/sample_elements.csv \
  --config config/rules.json \
  --json-report reports/validation.json \
  --csv-report reports/validation.csv

# Fail (exit 1) when compliance is below 90% or any Critical exists
.venv/bin/python -m bim_qaqc data/sample_elements.json \
  --config config/rules.json --fail-under 90 --fail-on-critical
```

### Exit codes

| Code | Meaning |
|------|---------|
| `0` | Reports generated; compliance ≥ `--fail-under` (default 0) and no Critical violation when `--fail-on-critical` is set. |
| `1` | Reports generated, but compliance is below `--fail-under` or `--fail-on-critical` was set and a Critical violation exists. |
| `2` | Usage or input error: bad arguments, missing/malformed input, or invalid configuration. |

### Sample data

`data/sample_elements.csv` and `data/sample_elements.json` contain the
same 12 synthetic elements, exercising every violation type. Expected
result: **7/12 compliant (58.33%)** — 3 Critical, 2 Warning, 1 Info.

## Reports

**JSON** (`--json-report`): one object with `total_elements`,
`compliant_elements`, `non_compliant_elements`, `compliance_percentage`,
`severity_counts`, `category_stats`, and `violations`.

**CSV** (`--csv-report`): three sections separated by blank lines:
(1) `metric,value` summary (empty compliance value for an empty
dataset), (2) per-category statistics, (3) one row per violation.

## Architecture

Validation logic is independent of file parsing, so it can later be
driven by FastAPI, IfcOpenShell, or Revit adapters that build
`BIMElement` instances in memory.

```
bim_qaqc/
  errors.py     BIMError / BIMParseError / BIMConfigError / BIMInputError
  models.py     Dataclasses: BIMElement, Violation, CategoryStats,
                ValidationReport; Severity enum
  config.py     Load/validate external JSON rules; built-in defaults
  parsers.py    CSV/JSON -> BIMElement normalization (no rule logic)
  validators.py Pure validate_elements()/validate_element() functions
  reports.py    CSV/JSON report writers + compliance/category stats
  cli.py        argparse CLI, logging, exit codes
  __main__.py   python -m bim_qaqc entry point
tests/          pytest suite (parsers, config, validators, reports,
                CLI, sample-data integration)
config/rules.json   Category-specific validation rules
data/               Synthetic CSV + JSON sample elements
```

### Severity policy

| Code | Severity | Rule |
|------|----------|------|
| `MISSING_REQUIRED` | Critical | Required (global or category) field empty |
| `DUPLICATE_ELEMENT_ID` | Critical | Second and later occurrences |
| `DUPLICATE_ASSET_ID` | Warning | Second and later occurrences |
| `INVALID_FIRE_RATING` | Critical / Warning | Critical for fire-rating-required categories (Walls, Doors), else Warning |
| `INVALID_LEVEL` | Warning | Level not in the allowed list |
| `UNKNOWN_CATEGORY` | Warning | Category has no configured rules |
| `GENERIC_MATERIAL` | Info | Material is a placeholder (`TBD`, `Generic`, …) |

Duplicate detection ignores empty IDs; the first occurrence is clean.
Level and fire-rating checks are case-insensitive and skip empty values
(those are reported as missing instead of double-reported).

### Extending rules

Edit `config/rules.json` (or supply `--config`). A category rule may
override `required_fields`, `valid_levels`, `valid_fire_ratings`, and
`fire_rating_required`. Categories without a rule fall back to the
global lists and produce an `UNKNOWN_CATEGORY` warning.

## Testing

```sh
.venv/bin/python -m pytest -q
```

## Limitations

- Input is flat CSV/JSON only; native IFC/Revit reading is out of scope
  (the pure validator is designed for those adapters).
- Rules cover presence, duplicates, and allowed-value lists; there are
  no geometric, spatial, or clash checks.
- A missing CSV column is treated as empty values (flagged by the
  validator) rather than a fatal parse error.
