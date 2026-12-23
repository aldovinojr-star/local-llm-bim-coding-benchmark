# BIM QA/QC Validation Engine

A production-ready Building Information Modeling (BIM) quality assurance and quality control validation engine built with Python 3.11.

## Overview

This module provides a comprehensive validation system for BIM data, supporting both CSV and JSON input formats with configurable validation rules and detailed compliance reporting.

## Architecture

The system follows a modular pipeline architecture:

```
Parser → Validator → Reporter
```

### Core Components

- **models.py**: Data models for validation results and statistics
- **config.py**: Configuration loader for validation rules
- **parser.py**: CSV/JSON parsing with error handling
- **validator.py**: Validation engine with category-specific rules
- **reporter.py**: CSV/JSON report generation
- **cli.py**: Command-line interface with argparse

## Installation

```bash
# Create virtual environment
python3.11 -m venv .venv

# Activate virtual environment
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -e .
```

## Usage

### Command Line Interface

```bash
# Validate CSV file
bim-qa validate input.csv --output report.csv

# Validate JSON file
bim-qa validate input.json --format json --output report.json

# Use custom configuration
bim-qa validate input.csv --config rules.json --output report.csv

# Verbose output
bim-qa validate input.csv --verbose --output report.csv
```

### Exit Codes

- `0`: Success - validation completed successfully
- `1`: Validation errors - file was processed but has invalid content
- `2`: File errors - error reading or processing the input file
- `3`: Configuration errors - error in the configuration file
- `4`: Output write errors - error writing the output file

## Configuration

Validation rules are configured through JSON files:

```json
{
  "required_fields": ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"],
  "category_rules": {
    "Wall": {
      "required_fields": ["FireRating", "Material"],
      "valid_fire_ratings": ["1-hour", "2-hour", "4-hour"]
    },
    "Door": {
      "required_fields": ["FireRating"],
      "valid_fire_ratings": ["20-minute", "45-minute", "1-hour"]
    }
  },
  "severity_levels": {
    "missing_required_field": "Critical",
    "invalid_fire_rating": "Critical",
    "invalid_level": "Critical",
    "duplicate_element_id": "Critical",
    "duplicate_asset_id": "Critical"
  }
}
```

## Data Models

### Element Types

- **Wall**: Building wall elements with fire rating and material requirements
- **Door**: Door elements with fire rating and material requirements  
- **Window**: Window elements with material requirements
- **Beam**: Structural beam elements
- **Column**: Structural column elements

### Severity Levels

- **Critical**: Critical validation errors (e.g., missing required fields, invalid ratings)
- **Warning**: Warning-level validation issues
- **Info**: Informational validation messages

## Testing

Run the test suite:

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=bim_qa

# Run specific test file
pytest tests/test_validator.py
```

## Sample Data

The `samples/` directory contains example input data for testing:

- `valid_elements.csv`: Sample valid BIM elements
- `invalid_elements.csv`: Sample invalid BIM elements
- `valid_elements.json`: Sample valid BIM elements (JSON format)
- `invalid_elements.json`: Sample invalid BIM elements (JSON format)
- `rules.json`: Sample configuration file

## Examples

### Basic Validation

```python
from bim_qa.parser import BIMParser
from bim_qa.validator import BIMValidator
from bim_qa.config import RuleConfig

# Parse elements
parser = BIMParser()
elements = parser.parse_csv("elements.csv")

# Load configuration
config = RuleConfig("rules.json")

# Validate elements
validator = BIMValidator(config)
report = validator.validate_elements(elements)

# Generate report
reporter = BIMReporter()
reporter.generate_csv_report(report, Path("report.csv"))
```

### Advanced Configuration

```python
# Custom validation rules
config = {
    "required_fields": ["ElementID", "Category"],
    "category_rules": {
        "Wall": {
            "required_fields": ["FireRating", "Material"],
            "valid_fire_ratings": ["1-hour", "2-hour", "4-hour"]
        }
    }
}
```

## Dependencies

- Python 3.11+
- pytest for testing
- Standard library only (csv, json, pathlib, argparse, logging, dataclasses, enum, pathlib)

## Performance

- Efficient handling of large BIM datasets
- Optimized duplicate detection with hashing algorithms
- Fast CSV/JSON parsing with streaming processing

## Error Handling

Comprehensive error handling for:
- Missing input files
- Invalid configuration files
- Malformed data files
- Write permission errors
- Validation rule conflicts

## Future Integration

The modular architecture supports future integration with:
- FastAPI web services
- IfcOpenShell for IFC file support
- Revit API for direct BIM integration
- Custom validation rule engines
- Machine learning classification

## License

This project is licensed under the MIT License.

## Support

For issues and questions:
1. Check the configuration file syntax
2. Verify input data format
3. Check file permissions
4. Review validation rule definitions