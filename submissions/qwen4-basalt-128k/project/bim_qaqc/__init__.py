"""BIM QA/QC validation engine.

A modular, dependency-free validation engine for BIM element data.

The package is split into independent layers:

- :mod:`bim_qaqc.models`    -- dataclasses and enums (no I/O)
- :mod:`bim_qaqc.config`    -- external JSON rule configuration loading
- :mod:`bim_qaqc.parser`    -- CSV/JSON file parsing (the only I/O boundary)
- :mod:`bim_qaqc.validators`-- pure validation engine (no file access)
- :mod:`bim_qaqc.report`    -- compliance statistics and report serialisation
- :mod:`bim_qaqc.cli`       -- argparse command-line interface

Because the validation engine only consumes :class:`~bim_qaqc.models.BIMElement`
objects, it can be reused from FastAPI services, IfcOpenShell or Revit
integrations without touching any file-parsing code.
"""

__version__ = "1.0.0"

__all__ = ["__version__"]
