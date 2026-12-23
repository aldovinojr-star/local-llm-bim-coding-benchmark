"""Command-line interface for the BIM QA/QC validation engine.

Exit codes:
    0 - Validation completed; no Critical or Warning violations
        (Info-only results also exit 0).
    1 - Validation completed; at least one Critical or Warning
        violation was found (reports are still written).
    2 - Input or configuration error: unreadable/malformed input file,
        missing required CSV columns, unsupported file type, or an
        invalid/missing rules config file.
    3 - Output error: a report could not be written.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from .config import ConfigError, default_config, load_config
from .parsers import ParseError, parse_file
from .reports import ReportError, write_csv_report, write_json_report
from .validators import validate_elements

EXIT_SUCCESS = 0
EXIT_VALIDATION_FAILED = 1
EXIT_INPUT_ERROR = 2
EXIT_OUTPUT_ERROR = 3

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the CLI."""
    parser = argparse.ArgumentParser(
        prog="bim-qa",
        description="Validate BIM element data (CSV/JSON) against "
        "category-specific QA/QC rules.",
    )
    parser.add_argument(
        "input",
        help="Input BIM element file (.csv or .json).",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Path to a JSON rules configuration file. "
        "Defaults to built-in rules equivalent to config/rules.json.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "csv", "both"),
        default="json",
        help="Report format(s) to generate (default: json).",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Primary report path. With --format both and only this "
        "given, the sibling report uses the other extension. "
        "Defaults to validation_report.json / validation_report.csv.",
    )
    parser.add_argument(
        "--json-output",
        default=None,
        help="Explicit JSON report path (overrides --output for JSON).",
    )
    parser.add_argument(
        "--csv-output",
        default=None,
        help="Explicit CSV report path (overrides --output for CSV).",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Enable debug logging."
    )
    parser.add_argument("--version", action="version", version="bim-qa 1.0.0")
    return parser


def _resolve_outputs(args: argparse.Namespace) -> tuple[Path | None, Path | None]:
    """Return ``(json_path, csv_path)`` for the requested format."""
    if args.format == "json":
        return (
            Path(args.json_output or args.output or "validation_report.json"),
            None,
        )
    if args.format == "csv":
        return (
            None,
            Path(args.csv_output or args.output or "validation_report.csv"),
        )
    # both
    if args.json_output and args.csv_output:
        return Path(args.json_output), Path(args.csv_output)
    if args.output:
        base = Path(args.output)
        if base.suffix.lower() == ".json":
            return base, Path(args.csv_output or base.with_suffix(".csv"))
        if base.suffix.lower() == ".csv":
            return Path(args.json_output or base.with_suffix(".json")), base
        return (
            Path(args.json_output or f"{base}.json"),
            Path(args.csv_output or f"{base}.csv"),
        )
    return (
        Path(args.json_output or "validation_report.json"),
        Path(args.csv_output or "validation_report.csv"),
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code (see module docstring)."""
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )

    try:
        elements = parse_file(args.input)
    except ParseError as exc:
        logger.error("%s", exc)
        return EXIT_INPUT_ERROR

    try:
        config = load_config(args.config) if args.config else default_config()
    except ConfigError as exc:
        logger.error("%s", exc)
        return EXIT_INPUT_ERROR

    logger.info(
        "Validating %d element(s) from %s", len(elements), args.input
    )
    result = validate_elements(elements, config)
    logger.info(
        "Compliance: %s%% (%d/%d compliant; Critical=%d Warning=%d Info=%d)",
        result.compliance_percentage,
        result.compliant_elements,
        result.total_elements,
        result.severity_counts.get("Critical", 0),
        result.severity_counts.get("Warning", 0),
        result.severity_counts.get("Info", 0),
    )

    json_path, csv_path = _resolve_outputs(args)
    try:
        if json_path is not None:
            write_json_report(result, json_path)
            logger.info("JSON report written to %s", json_path)
        if csv_path is not None:
            write_csv_report(result, csv_path)
            logger.info("CSV report written to %s", csv_path)
    except ReportError as exc:
        logger.error("%s", exc)
        return EXIT_OUTPUT_ERROR

    if result.has_critical_or_warning:
        return EXIT_VALIDATION_FAILED
    return EXIT_SUCCESS


def cli_entry() -> None:
    """Console-script entry point (``bim-qa``)."""
    raise SystemExit(main())


if __name__ == "__main__":
    cli_entry()
