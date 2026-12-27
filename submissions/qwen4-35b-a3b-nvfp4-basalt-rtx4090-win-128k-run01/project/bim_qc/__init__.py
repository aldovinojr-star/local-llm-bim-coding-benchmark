"""BIM QA/QC validation engine.

A modular, configuration-driven validation engine for BIM element data.

Modules
-------
- models:   pure domain dataclasses (no I/O).
- config:   loading and validation of the external rule configuration.
- parsers:  CSV / JSON ingestion (kept separate from validation logic).
- engine:   validation rules applied to normalized element dicts.
- report:   JSON / CSV report generation.
- cli:      argparse-based command line interface.
"""

__version__ = "1.0.0"
