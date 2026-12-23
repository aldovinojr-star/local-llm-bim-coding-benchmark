"""BIM QA/QC validation engine.

Public API::

    from bim_qa import BimElement, Validator, load_config, parse_file

Validation logic (:mod:`bim_qa.validator`) is independent of file parsing
(:mod:`bim_qa.parsers`) so it can be reused from web or CAD adapters.
"""

from .config import CategoryRule, ValidationConfig, config_from_dict, load_config
from .models import (
    BIMValidationError,
    BimElement,
    ConfigError,
    CategoryStatistics,
    ElementResult,
    ParseError,
    REQUIRED_FIELDS,
    Severity,
    ValidationResult,
    Violation,
)
from .parsers import ParseResult, parse_csv, parse_file, parse_json
from .reports import build_json_report, write_json_report, write_summary_csv, write_violations_csv
from .validator import Validator, canonical_fire_rating

__version__ = "1.0.0"

__all__ = [
    "BIMValidationError",
    "BimElement",
    "ConfigError",
    "CategoryRule",
    "CategoryStatistics",
    "ElementResult",
    "ParseError",
    "ParseResult",
    "REQUIRED_FIELDS",
    "Severity",
    "ValidationConfig",
    "ValidationResult",
    "Validator",
    "Violation",
    "build_json_report",
    "canonical_fire_rating",
    "config_from_dict",
    "load_config",
    "parse_csv",
    "parse_file",
    "parse_json",
    "write_json_report",
    "write_summary_csv",
    "write_violations_csv",
    "__version__",
]
