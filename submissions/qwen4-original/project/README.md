# BIM QA/QC Validation Engine

A production-ready BIM Quality Assurance/Quality Control validation engine for Python 3.11.

## Overview

This engine provides comprehensive validation of BIM (Building Information Modeling) element data from CSV and JSON files, with configurable rules, severity levels, and compliance reporting.

## Features

- **Multi-format support**: Parse BIM data from CSV and JSON files
- **Configurable validation rules**: External JSON configuration for category-specific rules
- **Severity levels**: Critical, Warning, and Info violations
- **Compliance reporting**: CSV and JSON reports with compliance percentages
- **Command-line interface**: Easy-to-use CLI with meaningful exit codes
- **Modular architecture**: Clean separation of concerns for future integration

## Installation

### Prerequisites

- Python 3.11 or higher
- pytest (for running tests)

### Setup

1. Clone the repository:
```bash
git clone <repository-url>
cd bim_qa
```

2. Create and activate virtual environment:
```bash
python3.11 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies:
```bash
.venv/bin/pip install pytest
```

## Usage

### Command Line Interface

#### Basic validation
```bash
.venv/bin/python -m bim_qa.cli input.csv
```

#### Specify output format
```bash
.venv/bin/python -m bim_qa.cli input.json --format csv
```

#### Use custom configuration
```bash
.venv/bin/python -m bim_qa.cli input.csv --config rules.json --output report.csv
```

#### Verbose output
```bash
.venv/bin/python -m bim_qa.cli input.csv --verbose
```

### Exit Codes

- `0`: Validation successful (no violations)
- `1`: Validation failed (violations detected)
- `2`: File not found or inaccessible
- `3`: Configuration error
- `4`: Parsing error
- `5`: Report generation error

### Python API

```python
from bim_qa.parser import parse_csv
from bim_qa.validator import ValidationEngine
from bim_qa.config import load_config

# Parse BIM data
elements = parse_csv("building_data.csv")

# Load configuration
config = load_config("rules.json")

# Validate
engine = ValidationEngine(config)
results = engine.validate(elements)

# Generate report
from bim_qa.reporter import generate_csv_report
generate_csv_report(results, "validation_report.csv")
```

## Architecture

### Module Structure

```
bim_qa/
├── __init__.py          # Package initialization
├── models.py            # Data models (BimElement, Violation, etc.)
├── config.py            # Configuration loader
├── parser.py            # CSV/JSON file parsing
├── validator.py         # Validation engine
├── reporter.py          # Report generation
├── cli.py              # Command-line interface
├── samples.py           # Synthetic sample data generators
├── rules/
│   └── default_rules.json  # Default validation rules
└── tests/
    └── test_validation.py  # Comprehensive test suite
```

### Design Principles

1. **Separation of Concerns**: Each module has a single responsibility
2. **Type Safety**: Full type hints throughout the codebase
3. **Modularity**: Validation logic independent of file parsing
4. **Extensibility**: Easy to add new rules and categories
5. **Testability**: Comprehensive test coverage with pytest

### Data Models

#### BimElement
Represents a single BIM element with its attributes:
- `element_id`: Unique identifier
- `category`: BIM category (Wall, Door, Window, etc.)
- `family`: Family type
- `type_name`: Type designation
- `level`: Building level
- `fire_rating`: Fire resistance rating
- `asset_id`: Asset tracking identifier
- `material`: Material specification

#### Violation
Represents a validation violation:
- `element_id`: ID of the element
- `rule_id`: Identifier of the rule
- `message`: Human-readable message
- `severity`: Severity level (Critical, Warning, Info)
- `field_name`: Name of the field

#### ComplianceResult
Results of validation for a single element:
- `element_id`: ID of the element
- `is_compliant`: Whether element has Critical/Warning violations
- `violations`: List of violations

#### ValidationReport
Complete validation report:
- `total_elements`: Total number of elements
- `compliant_elements`: Number of compliant elements
- `total_violations`: Total number of violations
- `violations_by_type`: Count by severity
- `compliance_rate`: Percentage of compliant elements

## Configuration

### Rule Configuration File

Rules are defined in external JSON files:

```json
{
  "global_rules": [
    {
      "id": "RIG-001",
      "field": "ElementID",
      "type": "required",
      "severity": "Critical"
    }
  ],
  "categories": {
    "Wall": {
      "rules": [
        {
          "id": "WAL-001",
          "field": "Material",
          "type": "valid_values",
          "severity": "Warning",
          "parameters": {
            "allowed_values": ["Concrete", "Brick", "Steel"]
          }
        }
      ]
    }
  }
}
```

### Rule Types

- **required**: Field must not be empty
- **unique**: Field value must be unique across all elements
- **valid_values**: Field value must be in allowed values list
- **regex**: Field value must match regex pattern

### Severity Levels

- **Critical**: Missing required fields, duplicate IDs
- **Warning**: Invalid values, duplicate asset IDs
- **Info**: Informational messages

## Compliance Calculation

```
compliance_percentage = (compliant_elements / total_elements) * 100
```

An element is compliant when it has no Critical or Warning violations.

Info violations do not affect compliance.

For empty datasets, compliance is reported as `null` in JSON and an empty value in CSV.

## Testing

### Running Tests

Run all tests:
```bash
.venv/bin/python -m pytest bim_qa/tests/
```

Run with verbose output:
```bash
.venv/bin/python -m pytest bim_qa/tests/ -v
```

Run specific test class:
```bash
.venv/bin/python -m pytest bim_qa/tests/test_validation.py::TestValidator -v
```

### Test Coverage

The test suite covers:

- **Models**: Data model instantiation and properties
- **Config**: Configuration loading and error handling
- **Parser**: CSV/JSON parsing and error handling
- **Validator**: Validation rules and severity levels
- **Reporter**: Report generation in multiple formats
- **Compliance**: Compliance rate calculation
- **Integration**: End-to-end validation pipeline

## Examples

### Example 1: Basic Validation

```python
from bim_qa.parser import parse_csv
from bim_qa.validator import ValidationEngine
from bim_qa.config import load_config

# Parse data
elements = parse_csv("building.walls.csv")

# Load rules
config = load_config("rules/wall_rules.json")

# Validate
engine = ValidationEngine(config)
results = engine.validate(elements)

# Check results
compliant = sum(1 for r in results if r.is_compliant)
total = len(results)
print(f"Compliance: {compliant}/{total}")
```

### Example 2: Custom Validation Rules

```python
from bim_qa.models import BimElement, Violation, Severity

# Create custom validation
config = ValidationConfig()
config.global_rules = [
    ValidationRule(
        rule_id="RIG-001",
        field_name="ElementID",
        rule_type="required",
        severity="Critical"
    )
]

engine = ValidationEngine(config)
elements = parse_csv("input.csv")
results = engine.validate(elements)
```

### Example 3: Generate Reports

```python
from bim_qa.reporter import generate_csv_report, generate_json_report

# Generate CSV report
generate_csv_report(results, "validation_report.csv")

# Generate JSON report
generate_json_report(results, "validation_report.json")
```

## Integration

### Future Integration Points

The modular architecture supports future integration with:

- **FastAPI**: REST API for validation services
- **IfcOpenShell**: IFC file parsing and validation
- **Revit**: Direct Revit API integration
- **Dynamo**: Visual scripting for BIM workflows

### API Design Principles

1. **Separation of Concerns**: Validation logic independent of parsing
2. **Type Safety**: Full type hints for IDE support
3. **Extensibility**: Easy to add new parsers and validators
4. **Testability**: Comprehensive test coverage

## Performance

### Optimization Tips

1. **Large Files**: Use streaming parsers for files > 100MB
2. **Batch Processing**: Process elements in chunks for memory efficiency
3. **Caching**: Cache parsed configurations for repeated use
4. **Parallel Processing**: Use multiprocessing for large datasets

## Troubleshooting

### Common Issues

#### Issue: "Configuration file not found"
**Solution**: Ensure the configuration file path is correct

#### Issue: "Parsing failed"
**Solution**: Check that the input file is valid CSV or JSON

#### Issue: "Report generation failed"
**Solution**: Ensure the output directory exists and is writable

### Getting Help

For issues and questions:
1. Check the test suite for usage examples
2. Review the API documentation
3. Examine the sample data generators

## Contributing

When contributing:

1. Maintain type hints throughout
2. Add tests for new functionality
3. Update README with new features
4. Follow existing code style
5. Ensure all tests pass

## License

This project is licensed under the MIT License.

## Support

For support and questions, please contact the development team.

---

**Version**: 1.0.0  
**Python**: 3.11+  
**Dependencies**: pytest (for testing)