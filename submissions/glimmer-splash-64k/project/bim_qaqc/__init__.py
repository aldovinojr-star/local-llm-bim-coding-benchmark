"""BIM QA/QC validation engine.

Parsers, pure validators, reports and a CLI for checking BIM element
data (CSV/JSON) against category-specific rules.
"""

from .config import ValidationConfig, default_config, load_config
from .models import BIMElement, CategoryStats, Severity, ValidationReport, Violation
from .parsers import load_elements, normalize_value, read_csv_elements, read_json_elements
from .reports import write_csv_report, write_json_report
from .validators import validate_element, validate_elements

__version__ = "1.0.0"

__all__ = [
    "BIMElement",
    "CategoryStats",
    "Severity",
    "ValidationConfig",
    "ValidationReport",
    "Violation",
    "default_config",
    "load_config",
    "load_elements",
    "normalize_value",
    "read_csv_elements",
    "read_json_elements",
    "validate_element",
    "validate_elements",
    "write_csv_report",
    "write_json_report",
    "__version__",
]
