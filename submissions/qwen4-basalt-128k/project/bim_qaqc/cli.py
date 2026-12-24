"""Command-line interface for the BIM QA/QC validation engine.

Exit codes (documented in ``--help`` and the README):

===== =====================================================================
  0   Validation completed and no violation met the ``--fail-on`` threshold.
  1   Validation completed; at least one violation met the threshold
      (dataset is non-compliant).
  2   Data or configuration error (missing file, malformed input, missing
      columns, invalid rule configuration, unwritable report).
  3   Unexpected internal error.
 64   Command-line usage error (e.g. unknown option).
===== =====================================================================
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from . import __version__
from .config import ConfigError, load_rule_config
from .models import Severity
from .parser import BIMDataError, load_elements
from .report import ReportError, build_report, write_csv_report, write_json_report
from .validators import ValidationEngine

logger = logging.getLogger(__name__)

EXIT_OK = 0
EXIT_NON_COMPLIANT = 1
EXIT_DATA_ERROR = 2
EXIT_INTERNAL_ERROR = 3
EXIT_USAGE_ERROR = 64

#: Bundled default rule configuration (relative to the repository root).
DEFAULT_RULES_PATH = Path(__file__).resolve().parent.parent / "config" / "default_rules.json"

#: Violation severities that trigger a non-zero exit per ``--fail-on`` mode.
_BLOCKING_SEVERITIES: dict[str, frozenset[Severity]] = {
    "critical": frozenset({Severity.CRITICAL}),
    "warning": frozenset({Severity.CRITICAL, Severity.WARNING}),
    "any": frozenset({Severity.CRITICAL, Severity.WARNING, Severity.INFO}),
    "never": frozenset(),
}

_EXIT_CODE_HELP = """\
exit codes:
  0   success: no violation met the --fail-on threshold
  1   non-compliant: at least one violation met the --fail-on threshold
  2   data/config error: bad input file, missing columns, invalid rules
  3   unexpected internal error
 64   command-line usage error
"""


class _ArgumentParser(argparse.ArgumentParser):
    """Argument parser that exits with the documented usage code (64)."""

    def error(self, message: str) -> None:  # type: ignore[override]
        """Print usage plus the error and exit with :data:`EXIT_USAGE_ERROR`."""
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: {message}", file=sys.stderr)
        raise SystemExit(EXIT_USAGE_ERROR)


def build_parser() -> argparse.ArgumentParser:
    """Construct the fully documented CLI argument parser."""
    parser = _ArgumentParser(
        prog="bim-qaqc",
        description=(
            "Validate BIM element data (CSV or JSON) against category-specific "
            "rules and generate CSV/JSON compliance reports."
        ),
        epilog=_EXIT_CODE_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "input",
        help="Path to the BIM element dataset (.csv or .json).",
    )
    parser.add_argument(
        "-r",
        "--rules",
        default=str(DEFAULT_RULES_PATH),
        help=(
            "Path to the JSON rule configuration file "
            f"(default: {DEFAULT_RULES_PATH})."
        ),
    )
    parser.add_argument(
        "--report-json",
        default=None,
        help="Output path for the JSON report (default: <input stem>_report.json).",
    )
    parser.add_argument(
        "--report-csv",
        default=None,
        help="Output path for the CSV report (default: <input stem>_report.csv).",
    )
    parser.add_argument(
        "--fail-on",
        choices=sorted(_BLOCKING_SEVERITIES),
        default="warning",
        help=(
            "Exit non-zero when violations of these severities are found. "
            "'critical' = Critical only; 'warning' = Critical or Warning "
            "(default); 'any' = any violation including Info; 'never' = always "
            "exit 0 on successful validation."
        ),
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="Enable debug logging (repeatable).",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Only log warnings and errors.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _setup_logging(args: argparse.Namespace) -> None:
    """Configure stderr logging from the parsed CLI flags."""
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
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point.

    Args:
        argv: Argument list (defaults to ``sys.argv[1:]``).

    Returns:
        One of the documented exit codes (see module docstring).
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    _setup_logging(args)

    try:
        config = load_rule_config(Path(args.rules))
        elements = load_elements(args.input)
        logger.info(
            "Loaded %d element(s) from '%s'; validating against rules '%s'.",
            len(elements),
            args.input,
            args.rules,
        )

        engine = ValidationEngine(config)
        violations = engine.validate(elements)
        summary = build_report(elements, violations, input_file=str(args.input))

        input_stem = Path(args.input).stem
        json_path = Path(args.report_json) if args.report_json else Path(
            f"{input_stem}_report.json"
        )
        csv_path = Path(args.report_csv) if args.report_csv else Path(
            f"{input_stem}_report.csv"
        )
        write_json_report(summary, json_path)
        write_csv_report(summary, csv_path)
    except (BIMDataError, ConfigError, ReportError) as exc:
        logger.error("%s", exc)
        return EXIT_DATA_ERROR
    except KeyboardInterrupt:
        logger.error("Interrupted.")
        return 130
    except Exception:  # pragma: no cover - safety net
        logger.exception("Unexpected internal error.")
        return EXIT_INTERNAL_ERROR

    blocking = _BLOCKING_SEVERITIES[args.fail_on]
    blocking_violations = [v for v in violations if v.severity in blocking]
    if blocking_violations:
        logger.error(
            "Validation failed: %d violation(s) at or above '%s' severity. "
            "See reports '%s' and '%s'.",
            len(blocking_violations),
            args.fail_on,
            json_path,
            csv_path,
        )
        return EXIT_NON_COMPLIANT

    logger.info(
        "Validation passed: %d/%d element(s) compliant (compliance %s%%). "
        "Reports: '%s', '%s'.",
        summary.compliant_elements,
        summary.total_elements,
        summary.compliance_percent,
        json_path,
        csv_path,
    )
    return EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
