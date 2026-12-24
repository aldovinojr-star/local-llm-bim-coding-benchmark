"""Command-line interface for the BIM QA/QC validation engine.

Exit codes
----------
0: Validation completed; no Critical violations.
1: Validation completed; Critical violations found
   (or Warning violations when ``--fail-on-warning`` is given).
2: Usage, configuration or input-file error (missing file, bad
   arguments -- argparse also uses 2).
3: Input file is malformed or has an unsupported extension.
4: A report could not be written.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from bim_qa.config import ConfigError, RulesConfig, load_config
from bim_qa.parsers import ParseError, load_input
from bim_qa.reporters import has_critical, has_warning, write_csv_report, write_json_report
from bim_qa.validators import validate_elements

EXIT_OK = 0
EXIT_VIOLATIONS = 1
EXIT_USAGE_OR_CONFIG = 2
EXIT_PARSE_ERROR = 3
EXIT_OUTPUT_ERROR = 4

_DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "default_rules.json"


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser (used by :func:`main` and in help)."""
    parser = argparse.ArgumentParser(
        prog="bim-qa",
        description="Validate BIM element data (CSV or JSON) against category-specific rules.",
        epilog=(
            "Exit codes: 0 = no Critical violations; 1 = Critical violations "
            "(or Warnings with --fail-on-warning); 2 = usage/configuration "
            "or missing-file error; 3 = malformed or unsupported input; "
            "4 = report output error."
        ),
    )
    parser.add_argument("input", help="Input BIM element file (.csv or .json)")
    parser.add_argument("--config", metavar="PATH", default=None,
                        help="Rules configuration JSON (default: bundled config/default_rules.json)")
    parser.add_argument("--json-output", metavar="PATH", default=None,
                        help="Write the JSON validation report to PATH")
    parser.add_argument("--csv-output", metavar="PATH", default=None,
                        help="Write the CSV validation report to PATH")
    parser.add_argument("--fail-on-warning", action="store_true",
                        help="Exit 1 when Warning violations are present")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    return parser


def _load_rules(config_path: str | None) -> RulesConfig:
    """Load rules from ``config_path`` or the bundled default file."""
    return load_config(config_path or _DEFAULT_CONFIG_PATH)


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return a documented exit code."""
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    logger = logging.getLogger(__name__)

    try:
        config = _load_rules(args.config)
    except ConfigError as exc:
        logger.error("Configuration error: %s", exc)
        return EXIT_USAGE_OR_CONFIG

    try:
        records = load_input(args.input)
    except FileNotFoundError as exc:
        logger.error("Input file not found: %s", exc)
        return EXIT_USAGE_OR_CONFIG
    except OSError as exc:
        logger.error("Cannot read input file %s: %s", args.input, exc)
        return EXIT_USAGE_OR_CONFIG
    except ParseError as exc:
        logger.error("Input parse error: %s", exc)
        return EXIT_PARSE_ERROR

    report = validate_elements(records, config)
    logger.info(
        "Validated %d element(s): %d compliant, compliance %s%%, %d violation(s)",
        report.total_elements,
        report.compliant_elements,
        report.compliance_percentage,
        len(report.violations),
    )

    try:
        if args.json_output:
            write_json_report(report, args.json_output)
        if args.csv_output:
            write_csv_report(report, args.csv_output)
    except OSError as exc:
        logger.error("Cannot write report: %s", exc)
        return EXIT_OUTPUT_ERROR

    if not args.json_output and not args.csv_output:
        print(json.dumps(report.to_dict(), indent=2))

    if has_critical(report) or (args.fail_on_warning and has_warning(report)):
        return EXIT_VIOLATIONS
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
