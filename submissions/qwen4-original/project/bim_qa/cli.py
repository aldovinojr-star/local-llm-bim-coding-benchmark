"""Command-line interface for BIM QA/QC validation engine.

Provides argparse-based CLI with meaningful exit codes.
"""

import argparse
import sys
from pathlib import Path

from .config import load_config, ConfigurationError
from .parser import parse_file, ParseError
from .validator import ValidationEngine, ValidationError
from .reporter import generate_csv_report, generate_json_report, generate_summary_report, ReportError


def main() -> int:
    """Main entry point for CLI.

    Returns:
        Exit code (0 = success, 1 = validation errors, 2 = file errors, etc.).
    """
    parser = _create_argument_parser()
    args = parser.parse_args()

    # Validate input files
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: Input file does not exist: {args.input}", file=sys.stderr)
        sys.exit(2)

    config_path = Path(args.config) if args.config else None
    if config_path and not config_path.exists():
        print(f"Error: Config file does not exist: {args.config}", file=sys.stderr)
        sys.exit(2)

    # Load configuration
    let config = ValidationConfig()
    if config_path:
        try:
            config = load_config(config_path)
        except ConfigurationError as e:
            print(f"Error: Configuration error: {e}", file=sys.stderr)
            sys.exit(3)

    # Load rules
    try:
        rules = load_rules(config_path)
    except ConfigurationError as e:
        print(f"Error: Configuration error: {e}", file=sys.stderr)
        sys.exit(3)

    # Add global rules
    rules.extend(global_rules)

    # Parse input file
    try:
        elements = parse_file(args.input)
    except ParseError as e:
        print(f"Error: Parsing failed: {e}", file=sys.stderr)
        sys.exit(4)

    # Validate elements
    engine = ValidationEngine(rules)
    report = engine.validate(elements)

    # Output results
    output_path = Path(args.output) if args.output else Path("validation_report.json")

    try:
        if args.format == "csv":
            generate_csv_report(report, output_path.with_suffix(".csv"))
        else:
            generate_json_report(report, output_path)
    except ReportError as e:
        print(f"Error: Report generation failed: {e}", file=sys.stderr)
        sys.exit(5)

    # Print summary if requested
    if args.verbose:
        print(generate_summary_report(report))

    # Print summary if requested
    if args.verbose:
        print(generate_summary_report(report))

    # Return error code if violations found
    if report.total_violations > 0:
        return 1

    return 0


def _create_argument_parser() -> argparse.ArgumentParser:
    """Create and configure the argument parser.

    Returns:
        Configured ArgumentParser.
    """
    parser = argparse.ArgumentParser(
        prog="bimqa",
        description="BIM Quality Assurance validation engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
EXIT CODES:
  0  Validation successful (no violations)
  1  Validation failed (violations detected)
  2  File not found or inaccessible
  3  Configuration error
  4  Parsing error
  5  Report generation error

EXAMPLES:
  bimqa input.csv
  bimqa input.json --format csv
  bimqa input.csv --config rules.json --output report.csv --verbose
        """,
    )

    parser.add_argument("input", help="Path to input file (CSV or JSON)")
    parser.add_argument(
        "-o",
        "--output",
        metavar="PATH",
        help="Path of output report (default: validation_report.json)",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=["csv", "json"],
        default="json",
        help="Output report format (default: json)",
    )
    parser.add_argument(
        "-c",
        "--config",
        metavar="PATH",
        help="Path to rules configuration file",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Display validation summary in output",
    )

    return parser


if __name__ == "__main__":
    sys.exit(main())