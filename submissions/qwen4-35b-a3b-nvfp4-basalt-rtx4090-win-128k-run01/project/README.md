# BIM QA/QC Validation Engine

A production-ready, configuration-driven QA/QC validation engine for BIM
element data. It reads element records from **CSV** or **JSON** files,
applies globally and category-specific validation rules defined in an
external JSON configuration, and generates **JSON** and **CSV** compliance
reports.

Built with **Python 3.11+** and the **standard library only** — no third-party
runtime dependencies (pytest is used for tests only).

## Features

- Validates 8 required parameters: `ElementID`, `Category`, `Family`,
  `Type`, `Level`, `FireRating`, `AssetID`, `Material`.
- Detects:
  - missing required values (including `null`, empty, whitespace-only and
    null-like tokens such as `none` / `N/A` / `nan`),
  - duplicate `ElementID`s (Critical) and duplicate `AssetID`s (Warning),
  - invalid fire ratings (configurable allow-list),
  - invalid levels (configurable allow-list),
  - unsupported value types (objects/arrays in JSON are flagged and treated
    as missing; scalars such as numbers are coerced to strings),
  - category-specific rules (extra required fields, material allow-lists,
    mandatory fire ratings).
- Severity levels: **Critical**, **Warning**, **Info**. Info findings never
  affect compliance.
- Compliance percentage = `compliant elements / total elements * 100`
  (an element is compliant when it has **no** Critical or Warning
  violations). Empty datasets report `null` in JSON and an empty value in
  CSV.
- Malformed files, missing columns and bad configuration fail fast with
  clear error messages and a dedicated exit code.
- Validation logic is fully decoupled from file parsing, so the core can be
  reused by a future FastAPI service, IfcOpenShell importer or Revit add-in.

## Installation

No dependencies to install. With Python 3.11 available:

```powershell
# (optional) create and use the provided virtual environment
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install pytest   # tests only
```

## Usage

```powershell
# Validate one or more files with the shipped default configuration
.\.venv\Scripts\python.exe -m bim_qc data\sample_elements.csv

# Multiple inputs are merged; choose config and output directory
.\.venv\Scripts\python.exe -m bim_qc `
    data\sample_elements.csv data\sample_elements.json `
    --config config\rules.json `
    --output-dir reports `
    --verbose
```

Options:

| Flag | Description | Default |
|---|---|---|
| `INPUT...` | One or more `.csv` / `.json` input files | *(required)* |
| `-c, --config` | Path to the JSON rule configuration | `config/rules.json` |
| `-o, --output-dir` | Directory for generated reports | `reports/` |
| `-v, --verbose` | Debug-level logging | off |
| `--version` | Print version | — |

### Exit codes

| Code | Meaning |
|---|---|
| `0` | Validation completed with no Critical or Warning violations |
| `1` | Fatal error: missing/unreadable input, malformed file, invalid configuration, or report I/O failure |
| `2` | Validation completed but at least one Critical or Warning violation was found |
| `3` | Validation completed; only Info-level findings were reported |

### Outputs (in `--output-dir`)

- `report.json` — full machine-readable report: summary (totals,
  compliance %, violation counts by severity), per-category statistics and
  every violation.
- `violations.csv` — one row per violation
  (`RuleID,Severity,ElementID,Category,Message`).
- `summary.csv` — per-category statistics plus a `TOTAL` row
  (`Category,TotalElements,CompliantElements,NonCompliantElements,CompliancePercent,Critical,Warning,Info`).
  For empty datasets the compliance cell is empty (never `0`).

## Rule configuration (`config/rules.json`)

```jsonc
{
  "required_fields": ["ElementID", "Category", "..."],   // global required parameters
  "duplicate_severities": {"ElementID": "Critical", "AssetID": "Warning"},
  "fire_rating": {
    "allowed_values": ["1h", "2h", "4h"],
    "severity": "Critical"
  },
  "levels": {
    "allowed_values": ["Level 0", "Level 1", "Level 2", "Level 3", "Roof"],
    "severity": "Critical"
  },
  "category_rules": {
    "Wall": {
      "required_fields": ["FireRating"],   // category-specific extras
      "fire_rating_required": true,
      "allowed_materials": ["Concrete", "Brick"]
    }
  },
  "info_rules": {
    "placeholder_asset": {
      "field": "AssetID",
      "values": ["TBD", "NONE", "N/A"],
      "message": "AssetID looks like a placeholder; assign a real asset tag"
    }
  }
}
```

All severities must be `Critical`, `Warning` or `Info`; the configuration is
validated eagerly and errors raise `ConfigError` (exit code `1`).

### Rule identifiers

| RuleID | Severity (default) | Trigger |
|---|---|---|
| `REQ-MISSING` | Critical | Required field missing / null / whitespace-only |
| `TYPE-INVALID` | Warning | Non-scalar value (object/array) — treated as missing |
| `DUP-ELEMENT` | Critical | Duplicate `ElementID` |
| `DUP-ASSET` | Warning | Duplicate `AssetID` |
| `FIRE-INVALID` | Critical | Fire rating not in allow-list |
| `LEVEL-INVALID` | Critical | Level not in allow-list |
| `CAT-REQUIRED` | Critical | Category-specific required field missing |
| `MAT-NOT-ALLOWED` | Warning | Material outside category allow-list |
| `INFO` | Info | Unknown category or configured informational rule |

## Architecture

```
project/
├── bim_qc/
│   ├── models.py     # Dataclasses: Severity, Violation, CategoryStats,
│   │                 #   ValidationReport (pure domain, no I/O)
│   ├── config.py     # RuleConfig / CategoryRule / InfoRule + eager validation
│   ├── parsers.py    # CSV & JSON ingestion → list[dict]  (format layer)
│   ├── engine.py     # ValidationEngine: rules applied to raw dicts (core)
│   ├── report.py     # JSON / CSV report writers (presentation layer)
│   ├── cli.py        # argparse CLI, exit codes
│   └── __main__.py   # `python -m bim_qc`
├── config/rules.json # Default rule configuration
├── data/             # Synthetic sample datasets (CSV, JSON, empty JSON)
├── tests/            # 73 pytest cases
└── README.md
```

Design decisions:

- **Parsing ≠ validation.** `parsers.py` only converts files into plain
  dicts; `engine.py` consumes dicts. A FastAPI endpoint, IfcOpenShell
  exporter or Revit add-in can call `ValidationEngine(config).validate(rows)`
  directly with no file involved.
- **Fail fast on configuration.** `RuleConfig` is validated at load time so
  a typo in severities or shapes is a startup error, not silent misbehavior.
- **Dataclasses + type hints + docstrings** throughout; structured `logging`
  instead of print statements.
- **Compliance semantics are centralized** in `ValidationReport` /
  `CategoryStats` properties so JSON and CSV reports can never disagree.

## Programmatic example

```python
from bim_qc.config import load_config
from bim_qc.engine import ValidationEngine
from bim_qc.models import Severity

config = load_config("config/rules.json")
report = ValidationEngine(config).validate(
    [{"ElementID": "W-1", "Category": "Wall", "Family": "Basic Wall",
      "Type": "Generic 200", "Level": "Level 1", "FireRating": "2h",
      "AssetID": "AST-1", "Material": "Concrete"}]
)
print(report.compliance_percent)          # 100.0
print(report.violations_for(Severity.CRITICAL))  # []
```

## Testing

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The suite (73 tests) covers parsers (malformed CSV/JSON, missing headers,
BOM, short rows), the engine (missing values, duplicates, fire ratings,
levels, category rules, data-type inconsistencies, compliance math),
configuration validation, report generation (including empty-dataset
semantics) and CLI exit codes end-to-end against the shipped samples.

## Limitations

- Fire ratings are validated against an exact allow-list; numeric
  comparisons (e.g. "minimum 1h") would require a rating parser extension.
- Duplicate detection treats IDs as case-sensitive exact matches after
  trimming; locale/case-insensitive matching is not implemented.
- Reports are written per run; incremental/differential validation against a
  previous baseline is out of scope.
