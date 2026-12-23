"""Command-line interface for the BIM QA/QC validation engine.

Exit codes
----------
``0``
    Reports were generated and compliance is at or above ``--fail-under``
    (and no Critical violation exists when ``--fail-on-critical`` is set).
``1``
    Reports were generated, but compliance is below ``--fail-under`` or
    ``--fail-on-critical`` was set and a Critical violation exists.
``2``
    Usage or input error: bad arguments, unreadable/malformed input file,
    or an invalid configuration file (argparse also exits with 2).
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .config import ValidationConfig, default_config, load_config
from .errors import BIMError
from .models import Severity
from .parsers import load_elements
from .reports import write_csv_report, write_json_report
from .validators import validate_elements

logger = logging.getLogger(__name__)

EXIT_OK = 0
EXIT_VALIDATION_FAILED = 1
EXIT_INPUT_ERROR = 2


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the CLI."""
    parser = argparse.ArgumentParser(
        prog="bim-qa-qc",
        description="Validate BIM element data (CSV or JSON) against "
        "category-specific QA/QC rules.",
    )
    parser.add_argument("input", help="Input BIM element file (.csv or .json).")
    parser.add_argument(
        "--config", metavar="PATH", default=None,
        help="JSON validation-rules file. Defaults to the built-in rules.",
    )
    parser.add_argument(
        "--csv-report", metavar="PATH", default=None,
        help="Write the validation report in CSV format to PATH.",
    )
    parser.add_argument(
        "--json-report", metavar="PATH", default=None,
        help="Write the validation report in JSON format to PATH.",
    )
    parser.add_argument(
        "--fail-under", type=float, default=0.0, metavar="PERCENT",
        help="Exit 1 when compliance is below this percentage (default: 0).",
    )
    parser.add_argument(
        "--fail-on-critical", action="store_true",
        help="Exit 1 when any Critical violation exists.",
    )
    parser.add_argument(
        "--verbose", action="store_true", help="Enable debug logging.",
    )
    return parser


def _ensure_parent(path: str) -> None:
    parent = Path(path).parent
    if str(parent):
        parent.mkdir(parents=True, exist_ok=True)


def run(argv: list[str] | None = None) -> int:
    """Execute the CLI and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    if not 0.0 <= args.fail_under <= 100.0:
        parser.error("--fail-under must be between 0 and 100.")

    try:
        config: ValidationConfig = (
            load_config(args.config) if args.config else default_config()
        )
        elements = load_elements(args.input)
        report = validate_elements(elements, config, source_file=args.input)

        if args.csv_report:
            _ensure_parent(args.csv_report)
            write_csv_report(report, args.csv_report)
        if args.json_report:
            _ensure_parent(args.json_report)
            write_json_report(report, args.json_report)
        if not args.csv_report and not args.json_report:
            print(json.dumps(report.to_dict(), indent=2))
    except BIMError as exc:
        logger.error("%s", exc)
        return EXIT_INPUT_ERROR

    has_critical = any(
        v.severity is Severity.CRITICAL for v in report.violations
    )
    below_threshold = (
        report.compliance_percentage is not None
        and report.compliance_percentage < args.fail_under
    )
    if (args.fail_on_critical and has_critical) or below_threshold:
        return EXIT_VALIDATION_FAILED
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    """Console-script entry point; returns the process exit code."""
    return run(argv)


if __name__ == "__main__":
    sys.exit(main())
