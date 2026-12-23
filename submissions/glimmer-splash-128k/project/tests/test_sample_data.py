"""Integration tests against the bundled synthetic sample data."""

from bim_qa.config import load_config
from bim_qa.parsers import parse_file
from bim_qa.validators import validate_elements


def _codes(result):
    return [v.code for v in result.violations]


def test_sample_csv_parses_all_rows(root):
    elements = parse_file(root / "data" / "sample_elements.csv")
    assert len(elements) == 14
    assert elements[0].element_id == "WALL-001"
    # Last row is whitespace/empty in most columns.
    assert elements[-1].family is None
    assert elements[-1].level is None


def test_sample_csv_validation_findings(root):
    cfg = load_config(root / "config" / "rules.json")
    result = validate_elements(parse_file(root / "data" / "sample_elements.csv"), cfg)
    codes = _codes(result)
    assert codes.count("DUPLICATE_ELEMENT_ID") == 1
    assert codes.count("DUPLICATE_ASSET_ID") == 1
    assert "INVALID_FIRE_RATING" in codes
    assert "INVALID_LEVEL" in codes
    assert "UNKNOWN_CATEGORY" in codes
    assert "GENERIC_MATERIAL" in codes
    assert 0 < result.compliance_percentage < 100


def test_sample_json_parses_and_normalises(root):
    elements = parse_file(root / "data" / "sample_elements.json")
    assert len(elements) == 6
    # Numeric Level 2 was coerced to "2" (invalid level) and a null
    # Material plus a whitespace Level became None.
    by_id = {e.element_id: e for e in elements}
    assert by_id["WIN-101"].level == "2"
    assert by_id["DUCT-101"].material is None
    assert by_id["FURN-101"].level is None


def test_sample_json_validation_findings(root):
    cfg = load_config(root / "config" / "rules.json")
    result = validate_elements(parse_file(root / "data" / "sample_elements.json"), cfg)
    codes = _codes(result)
    assert "INVALID_LEVEL" in codes  # WIN-101 numeric level
    assert "DUPLICATE_ASSET_ID" in codes  # AST-101 reused
    assert "MISSING_REQUIRED" in codes  # DUCT-101 null Material
    assert result.compliant_elements < result.total_elements
