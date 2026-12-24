"""BIM QA/QC validation engine.

The public API is intentionally split so validation can be reused
without file parsing (for example, from FastAPI, IfcOpenShell or Revit):

- :mod:`bim_qa.models` -- dataclasses and severity levels.
- :mod:`bim_qa.config` -- external JSON rule configuration.
- :mod:`bim_qa.parsers` -- CSV/JSON file reading only.
- :mod:`bim_qa.validators` -- pure validation over record mappings.
- :mod:`bim_qa.reporters` -- CSV/JSON report writing.
- :mod:`bim_qa.cli` -- command-line entry point.
"""

from bim_qa.models import Severity, ValidationReport, Violation

__version__ = "1.0.0"

__all__ = ["Severity", "ValidationReport", "Violation", "__version__"]
