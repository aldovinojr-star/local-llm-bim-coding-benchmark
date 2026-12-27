"""Command-line interface for the BIM QA/QC validation engine.

Exit codes:
    0 – Validation completed with no Critical or Warning violations.
    1 – Fatal error: missing/unreadable input, invalid configuration,
        malformed file, or I/O failure while writing reports.
    2 – Validation completed but at least one Critical or Warning
        violation was found.
    3 – Validation completed; only Info-level findings were reported.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional, Sequence

from bim_qc import __version__
from bim_qc.config import ConfigError, load_config
from bim_qc.engine import ValidationEngine
from bim_qc.models import Severity
from bim_qc.parsers import ParseError, parse_file
from bim_qc.report import generate_reports

logger = logging.getLogger("bim_qc")

EXIT_OK = 0
EXIT_FATAL = 1
EXIT_VIOLATIONS = 2
EXIT_INFO_ONLY = 3

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "rules.json"


def build_arg_parser() -> argparse.ArgumentParser:
    """Create the argparse parser for the CLI."""
    parser = argparse.ArgumentParser(
        prog="bim_qc",
        description="BIM QA/QC validation engine: validate BIM element "
        "data (CSV/JSON) against a rule configuration and generate "
        "compliance reports.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "inputs",
        nargs="+",
        metavar="INPUT",
        help="Input data file(s): .csv or .json. Multiple files are merged.",
    )
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="Path to the JSON rule configuration file.",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=Path("reports"),
        help="Directory for generated reports (report.json, violations.csv, "
        "summary.csv).",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug-level logging.",
    )
    parser.add_argument(
        "--version", action="version", version=f"bim_qc {__version__}"
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point.

    Args:
        argv: Command-line arguments (defaults to ``sys.argv[1:]``).

    Returns:
        An exit code (see module docstring).
    """
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )

    try:
        config = load_config(args.config)
    except ConfigError as exc:
        logger.error("Configuration error: %s", exc)
        return EXIT_FATAL

    elements: list[dict] = []
    input_files: list[str] = []
    for input_path in args.inputs:
        try:
            parsed = parse_file(input_path)
        except ParseError as exc:
            logger.error("Parse error: %s", exc)
            return EXIT_FATAL
        elements.extend(parsed)
        input_files.append(str(input_path))
        logger.info("Parsed %d elements from %s", len(parsed), input_path)

    report = ValidationEngine(config).validate(elements, input_files=input_files)

    try:
        outputs = generate_reports(report, args.output_dir)
    except OSError as exc:
        logger.error("Failed to write reports: %s", exc)
        return EXIT_FATAL
    for name, path in outputs.items():
        logger.info("Report (%s): %s", name, path)

    critical = len(report.violations_for(Severity.CRITICAL))
    warning = len(report.violations_for(Severity.WARNING))
    info = len(report.violations_for(Severity.INFO))
    compliance = report.compliance_percent
    compliance_text = f"{compliance:.2f}%" if compliance is not None else "n/a"
    logger.info(
        "Elements: %d | Compliance: %s | Critical: %d | Warning: %d | Info: %d",
        report.total_elements,
        compliance_text,
        critical,
        warning,
        info,
    )

    if critical or warning:
        return EXIT_VIOLATIONS
    if info:
        return EXIT_INFO_ONLY
    return EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
