"""BIM QA/QC validation engine (Python standard library only)."""

__version__ = "1.0.0"

from .models import Element, Severity, ValidationResult, Violation

__all__ = [
    "__version__",
    "Element",
    "Severity",
    "ValidationResult",
    "Violation",
]
