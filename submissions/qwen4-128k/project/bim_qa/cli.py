"""Command-line interface for BIM validation."""

import argparse
import sys
from pathlib import Path
from .parser import BIMParser
from .validator import BIMValidator
from .reporter import BIMReporter
from .config import RuleConfig


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        prog="bim-qa",
        description="BIM Quality Assurance and Quality Control Validation Engine",
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Validate command
    validate_parser = subparsers.add_parser("validate", help="Validate BIM data")
    validate_parser.add_argument("input", help="Input file path")
    validate_parser.add_argument("--format", choices=["csv", "json"], default="csv", help="Input format")
    validate_parser.add_argument("--config", help="Configuration file path")
    validate_parser.add_argument("--output", required=True, help="Output file path")
    validate_parser.add_argument("--verbose", action="store_true", help="Enable verbose output")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 2
    
    if args.command == "validate":
        return _run_validation(args)
    
    return 2


def _run_validation(args: argparse.Namespace) -> int:
    """Run validation workflow."""
    try:
        # Load configuration
        config_path = Path(args.config) if args.config else Path("rules.json")
        config = RuleConfig(config_path)
        
        # Parse input file
        parser = BIMParser()
        input_path = Path(args.input)
        
        if args.format == "csv":
            elements = parser.parse_csv(input_path)
        elif args.format == "json":
            elements = parser.parse_json(input_path)
        else:
            print(f"Unsupported format: {args.format}", file=sys.stderr)
            return 2
        
        # Validate elements
        validator = BIMValidator(config)
        report = validator.validate_elements(elements)
        
        # Generate output
        reporter = BIMReporter()
        output_path = Path(args.output)
        
        if output_path.suffix.lower() == ".csv":
            reporter.generate_csv_report(report, output_path)
        elif output_path.suffix.lower() == ".json":
            reporter.generate_json_report(report, output_path)
        else:
            print(f"Unsupported output format: {output_path.suffix}", file=sys.stderr)
            return 4
        
        # Print summary if requested
        if args.verbose:
            print(f"Validation complete: {report.total_elements} elements", file=sys.stderr)
            print(f"Compliant: {report.compliant_elements}", file=sys.stderr)
            print(f"Non-compliant: {report.non_compliant_elements}", file=sys.stderr)
        
        # Return appropriate exit code
        if report.non_compliant_elements > 0:
            return 1
        
        return 0
        
    except FileNotFoundError as e:
        print(f"File error: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        print(f"Validation error: {e}", file=sys.stderr)
        return 3