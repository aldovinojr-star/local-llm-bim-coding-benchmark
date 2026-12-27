"""BIM QA/QC validation engine.

Parses BIM element data from CSV/JSON, validates required parameters and
category-specific rules, and emits CSV/JSON compliance reports.
"""

from .cli import main
from .models import (
    BIMElement,
    CategoryStatistics,
    Severity,
    ValidationConfig,
    ValidationResult,
    Violation,
)
from .parsers import ParseError, load_file
from .validator import calculate_compliance, validate_elements

__version__ = "1.0.0"

__all__ = [
    "BIMElement",
    "CategoryStatistics",
    "ParseError",
    "Severity",
    "ValidationConfig",
    "ValidationResult",
    "Violation",
    "__version__",
    "calculate_compliance",
    "load_file",
    "main",
    "validate_elements",
]
