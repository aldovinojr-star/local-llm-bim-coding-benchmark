"""Command-line interface for the BIM QA/QC validation engine.

Exit codes
----------
0  Validation completed and every element is compliant.
1  Validation completed, but one or more Critical/Warning violations
   were found (non-compliant dataset).
2  Usage, input, or configuration error (missing/malformed file,
   missing CSV columns, invalid config, bad arguments).
3  Report could not be written.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .config import ConfigError, load_config
from .parsers import ParseError, load_file
from .reports import ReportError, generate_reports
from .validator import validate_elements

logger = logging.getLogger(__name__)

EXIT_OK = 0
EXIT_NON_COMPLIANT = 1
EXIT_INPUT_ERROR = 2
EXIT_OUTPUT_ERROR = 3

_FORMATS = {"csv": ("csv",), "json": ("json",), "both": ("csv", "json")}


def _default_config_path() -> Path | None:
    """Locate the bundled default rules, relative to cwd or the package."""
    candidates = [
        Path.cwd() / "config" / "default_rules.json",
        Path(__file__).resolve().parent.parent / "config" / "default_rules.json",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the CLI."""
    parser = argparse.ArgumentParser(
        prog="bim-qa",
        description="Validate BIM element data (CSV/JSON) against category-specific rules.",
        epilog=(
            "Exit codes: 0 = all elements compliant; 1 = Critical/Warning "
            "violations found; 2 = input/config/usage error; "
            "3 = report could not be written."
        ),
    )
    parser.add_argument("input", help="Input BIM data file (.csv or .json).")
    parser.add_argument(
        "--config",
        metavar="PATH",
        default=None,
        help="JSON validation rules file (default: config/default_rules.json).",
    )
    parser.add_argument(
        "--report-format",
        choices=("csv", "json", "both"),
        default="both",
        help="Report format(s) to generate (default: both).",
    )
    parser.add_argument(
        "--output-dir",
        default="reports",
        help="Directory for generated reports (default: reports).",
    )
    parser.add_argument(
        "--prefix",
        default="validation_report",
        help="Filename prefix for reports (default: validation_report).",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging.")
    parser.add_argument("-q", "--quiet", action="store_true", help="Suppress info logging.")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return a process exit code (see module docstring)."""
    args = build_parser().parse_args(argv)
    if args.quiet:
        level = logging.WARNING
    elif args.verbose:
        level = logging.DEBUG
    else:
        level = logging.INFO
    logging.basicConfig(
        level=level,
        format="%(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
        force=True,
    )

    config_path = Path(args.config) if args.config else _default_config_path()
    if config_path is None:
        logger.error("No configuration file found; pass --config PATH")
        return EXIT_INPUT_ERROR

    try:
        config = load_config(config_path)
        elements = load_file(args.input)
    except (ConfigError, ParseError, FileNotFoundError) as exc:
        logger.error("%s", exc)
        return EXIT_INPUT_ERROR

    result = validate_elements(elements, config)

    try:
        written = generate_reports(
            result,
            output_dir=args.output_dir,
            prefix=args.prefix,
            formats=_FORMATS[args.report_format],
            input_file=args.input,
            config_file=config_path,
        )
    except (ReportError, OSError, ValueError) as exc:
        logger.error("%s", exc)
        return EXIT_OUTPUT_ERROR

    summary = result.summary
    print(f"Total elements: {summary.total_elements}")
    print(f"Compliant: {summary.compliant_elements}")
    print(f"Non-compliant: {summary.non_compliant_elements}")
    print(f"Compliance: {summary.compliance_percentage if summary.compliance_percentage is not None else 'n/a (empty dataset)'}%")
    print(f"Violations: {summary.total_violations} {dict(summary.violations_by_severity)}")
    for fmt, path in sorted(written.items()):
        print(f"Wrote {fmt} report: {path}")
    return EXIT_OK if summary.non_compliant_elements == 0 else EXIT_NON_COMPLIANT


if __name__ == "__main__":  # pragma: no cover - exercised via python -m bim_qa
    raise SystemExit(main())
