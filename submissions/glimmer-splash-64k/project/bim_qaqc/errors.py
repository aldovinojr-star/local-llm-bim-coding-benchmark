"""Custom exceptions for the BIM QA/QC validation engine.

All input-related failures derive from :class:`BIMError` so the CLI can
map them to exit code 2 (usage / input error) without catching unrelated
exceptions such as programming errors.
"""

from __future__ import annotations


class BIMError(Exception):
    """Base class for all expected BIM QA/QC failures."""


class BIMParseError(BIMError):
    """Raised when an input file is malformed or lacks required structure."""


class BIMConfigError(BIMError):
    """Raised when a validation-rules configuration file is invalid."""


class BIMInputError(BIMError):
    """Raised when an input file cannot be read (e.g. it does not exist)."""
