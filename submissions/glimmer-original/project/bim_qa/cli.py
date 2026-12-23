"""Command-line interface for the BIM QA/QC validation engine.

Usage:
    python -m bim_qa validate --input data.csv --config config/rules.json \
        --output reports/result --format both

Exit codes (also documented in ``--help``):
    0  Validation completed and no Critical violations were found
       (Warnings and Info findings do not change this).
    1  Validation completed but at least one Critical violation was found.
       Reports are still written.  With ``--fail-on-warning``, any Warning
       also causes exit code 1.
    2  Usage, configuration or input error: missing/unreadable input or
       config file, malformed JSON, unsupported input format, or an
       invalid argument combination.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .config import ConfigError, load_config
from .models import BIMValidationError, ParseError, Severity
from .parsers import parse_file
from .reports import write_json_report, write_summary_csv, write_violations_csv
from .validator import Validator

logger = logging.getLogger(__name__)

EXIT_OK = 0
EXIT_VALIDATION_FAILED = 1
EXIT_ERROR = 2


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the ``validate`` command."""
    parser = argparse.ArgumentParser(
        prog="bim-qa",
        description="Validate BIM element data (CSV or JSON) against configurable QA/QC rules.",
        epilog=(
            "Exit codes: 0 = validation completed, no Critical violations; "
            "1 = validation completed, Critical violations found "
            "(or Warnings when --fail-on-warning is set); "
            "2 = usage, configuration or input error. "
            "Reports are written before exiting with code 1."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    validate = subparsers.add_parser("validate", help="Validate an input file and write reports.")
    validate.add_argument("--input", required=True, help="Input .csv or .json file to validate.")
    validate.add_argument(
        "--config",
        default="config/rules.json",
        help="Path to the JSON validation configuration (default: config/rules.json).",
    )
    validate.add_argument(
        "--output",
        default="validation_report",
        help=(
            "Report path prefix (default: validation_report). "
            "'both' writes <prefix>.json, <prefix>_violations.csv and "
            "<prefix>_summary.csv; 'json' writes only <prefix>.json; "
            "'csv' writes only the two CSV files."
        ),
    )
    validate.add_argument(
        "--format",
        choices=("json", "csv", "both"),
        default="both",
        help="Report format(s) to write (default: both).",
    )
    validate.add_argument(
        "--fail-on-warning",
        action="store_true",
        help="Exit with code 1 when Warning violations are found, not only Critical.",
    )
    validate.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    validate.add_argument("--quiet", action="store_true", help="Suppress informational logging.")
    return parser


def _configure_logging(verbose: bool, quiet: bool) -> None:
    level = logging.DEBUG if verbose else (logging.ERROR if quiet else logging.INFO)
    logging.basicConfig(
        level=level, format="%(levelname)s %(name)s: %(message)s", force=True
    )


def _write_reports(result: object, args: argparse.Namespace) -> list[Path]:
    """Write the requested report files and return their paths."""
    prefix = Path(args.output)
    written: list[Path] = []
    if args.format in ("json", "both"):
        written.append(write_json_report(f"{prefix}.json", result, config_file=args.config))  # type: ignore[arg-type]
    if args.format in ("csv", "both"):
        written.append(write_violations_csv(f"{prefix}_violations.csv", result))  # type: ignore[arg-type]
        written.append(write_summary_csv(f"{prefix}_summary.csv", result))  # type: ignore[arg-type]
    return written


def run_validate(args: argparse.Namespace) -> int:
    """Execute one ``validate`` run and return the process exit code."""
    try:
        config = load_config(args.config)
        parsed = parse_file(args.input)
    except (ConfigError, ParseError) as exc:
        logger.error("%s", exc)
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except FileNotFoundError as exc:  # Defensive; parsers raise ParseError first.
        logger.error("%s", exc)
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    if parsed.missing_columns:
        logger.warning("Missing columns: %s", ", ".join(parsed.missing_columns))
    for malformed in parsed.malformed_rows:
        logger.warning("Malformed row skipped: %s", malformed)

    result = Validator(config).validate(parsed.elements, source_file=str(args.input))
    written = _write_reports(result, args)

    print(
        f"Validated {result.total_elements} element(s): "
        f"{result.compliant_elements} compliant, "
        f"compliance = {result.compliance_percentage}% "
        f"(critical={result.count_by_severity(Severity.CRITICAL)}, "
        f"warning={result.count_by_severity(Severity.WARNING)}, "
        f"info={result.count_by_severity(Severity.INFO)})"
    )
    for path in written:
        print(f"Wrote {path}")

    failed = result.count_by_severity(Severity.CRITICAL) > 0 or (
        args.fail_on_warning and result.count_by_severity(Severity.WARNING) > 0
    )
    return EXIT_VALIDATION_FAILED if failed else EXIT_OK


def main(argv: list[str] | None = None) -> int:
    """CLI entry point.  Returns an exit code instead of raising SystemExit."""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse: help -> 0, bad usage -> 2.
        return int(exc.code or 0)
    _configure_logging(args.verbose, args.quiet)
    try:
        if args.command == "validate":
            return run_validate(args)
    except BIMValidationError as exc:
        logger.error("%s", exc)
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    parser.print_help(sys.stderr)
    return EXIT_ERROR


if __name__ == "__main__":
    raise SystemExit(main())
