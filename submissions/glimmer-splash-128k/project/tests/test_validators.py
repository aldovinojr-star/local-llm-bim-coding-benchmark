"""Tests for pure validation logic (no file I/O)."""

from bim_qa.config import RuleConfig, default_config
from bim_qa.models import Element, Severity
from bim_qa.validators import validate_elements

from tests.conftest import make_element


def codes(result):
    return [v.code for v in result.violations]


def test_compliant_element_has_no_violations(config):
    result = validate_elements([make_element()], config)
    assert result.violations == ()
    assert result.total_elements == 1
    assert result.compliant_elements == 1
    assert result.compliance_percentage == 100.0


def test_missing_required_value_is_critical(config):
    result = validate_elements([make_element(Family=None)], config)
    assert result.compliant_elements == 0
    assert result.compliance_percentage == 0.0
    assert codes(result) == ["MISSING_REQUIRED"]
    assert result.violations[0].severity is Severity.CRITICAL
    assert result.violations[0].field == "Family"


def test_whitespace_only_value_is_missing(config):
    result = validate_elements([make_element(Family="   ")], config)
    assert "MISSING_REQUIRED" in codes(result)
    assert result.compliant_elements == 0


def test_absent_key_is_missing(config):
    result = validate_elements([make_element(Family="")], config)
    assert "MISSING_REQUIRED" in codes(result)


def test_duplicate_element_id_flagged_on_second_only(config):
    first = make_element(row_number=1)
    second = make_element(row_number=2)
    result = validate_elements([first, second], config)
    dupes = [v for v in result.violations if v.code == "DUPLICATE_ELEMENT_ID"]
    assert len(dupes) == 1
    assert dupes[0].row_number == 2
    assert dupes[0].severity is Severity.CRITICAL
    assert result.compliant_elements == 1


def test_duplicate_asset_id_is_warning(config):
    first = make_element(row_number=1)
    second = make_element(ElementID="E-002", row_number=2)
    result = validate_elements([first, second], config)
    dupes = [v for v in result.violations if v.code == "DUPLICATE_ASSET_ID"]
    assert len(dupes) == 1
    assert dupes[0].severity is Severity.WARNING
    assert result.compliant_elements == 1


def test_invalid_fire_rating_is_critical(config):
    result = validate_elements([make_element(FireRating="45 min")], config)
    assert codes(result) == ["INVALID_FIRE_RATING"]
    assert result.violations[0].severity is Severity.CRITICAL
    assert result.compliance_percentage == 0.0


def test_invalid_level_is_warning(config):
    result = validate_elements([make_element(Level="L9")], config)
    assert codes(result) == ["INVALID_LEVEL"]
    assert result.violations[0].severity is Severity.WARNING
    assert result.compliant_elements == 0


def test_unknown_category_is_info_and_still_compliant(config):
    result = validate_elements([make_element(Category="Vertical Transport")], config)
    assert codes(result) == ["UNKNOWN_CATEGORY"]
    assert result.violations[0].severity is Severity.INFO
    assert result.compliant_elements == 1
    assert result.compliance_percentage == 100.0


def test_missing_optional_is_info_only(config):
    result = validate_elements(
        [make_element(Description=None, Manufacturer=None)], config
    )
    assert set(codes(result)) == {"MISSING_OPTIONAL"}
    assert result.compliant_elements == 1
    assert result.severity_counts["Info"] == 2


def test_generic_material_is_info_with_unrestricted_config():
    # A Walls rule with no allowed_materials restriction, so only the
    # generic-material Info rule can fire for Material="Generic".
    from bim_qa.config import CategoryRules

    config = RuleConfig(categories={"Walls": CategoryRules()})
    result = validate_elements([make_element(Material="Generic")], config)
    assert codes(result) == ["GENERIC_MATERIAL"]
    assert result.compliant_elements == 1


def test_disallowed_material_is_warning(config):
    result = validate_elements([make_element(Material="Plastic")], config)
    assert "INVALID_MATERIAL" in codes(result)
    assert result.compliant_elements == 0


def test_category_specific_required_field(config):
    door = make_element(
        ElementID="D-1", Category="Doors", FireRating="60 min",
        Material="Steel", Hardware="",
    )
    result = validate_elements([door], config)
    missing = [v for v in result.violations if v.code == "MISSING_REQUIRED"]
    assert [v.field for v in missing] == ["Hardware"]

    door_with_hardware = make_element(
        ElementID="D-2", Category="Doors", FireRating="60 min",
        Material="Steel", Hardware="Lever Handle",
    )
    assert validate_elements([door_with_hardware], config).violations == ()


def test_category_specific_fire_ratings(config):
    window = make_element(
        Category="Windows", FireRating="120 min", Material="Aluminium"
    )
    assert "INVALID_FIRE_RATING" in codes(validate_elements([window], config))
    window_ok = make_element(
        Category="Windows", FireRating="30 min", Material="Aluminium"
    )
    assert validate_elements([window_ok], config).violations == ()


def test_fire_rating_not_required_for_pipes(config):
    pipe = make_element(
        Category="Pipes", FireRating=None, Material="Steel", Diameter="50mm"
    )
    result = validate_elements([pipe], config)
    assert "MISSING_REQUIRED" not in codes(result)


def test_case_insensitive_level_and_fire_rating(config):
    result = validate_elements(
        [make_element(Level="l1", FireRating="120 MIN")], config
    )
    assert result.violations == ()


def test_category_lookup_is_case_insensitive(config):
    # Lower-case "walls" must still use Walls allowed-materials.
    result = validate_elements([make_element(Category="walls", Material="Plastic")], config)
    assert "INVALID_MATERIAL" in codes(result)


def test_compliance_percentage_partial(config):
    good = make_element(row_number=1)
    bad = make_element(ElementID="E-002", AssetID="AST-002", Level="L9", row_number=2)
    result = validate_elements([good, bad], config)
    assert result.compliant_elements == 1
    assert result.non_compliant_elements == 1
    assert result.compliance_percentage == 50.0


def test_empty_dataset_compliance_is_none(config):
    result = validate_elements([], config)
    assert result.total_elements == 0
    assert result.compliance_percentage is None
    assert result.category_statistics == {}
    assert result.severity_counts == {"Critical": 0, "Warning": 0, "Info": 0}


def test_category_statistics(config):
    wall = make_element(row_number=1)
    door_bad = make_element(
        ElementID="D-1", Category="Doors", FireRating="60 min",
        Material="Steel", Hardware=None, AssetID="AST-002", row_number=2,
    )
    result = validate_elements([wall, door_bad], config)
    walls = result.category_statistics["Walls"]
    doors = result.category_statistics["Doors"]
    assert (walls.total, walls.compliant, walls.compliance_percentage) == (1, 1, 100.0)
    assert (doors.total, doors.compliant, doors.compliance_percentage) == (1, 0, 0.0)
    assert doors.critical_count >= 1


def test_missing_category_aggregates_as_unknown(config):
    result = validate_elements([make_element(Category=None)], config)
    assert "Unknown" in result.category_statistics


def test_element_id_duplicate_is_case_sensitive(config):
    first = make_element(row_number=1)
    second = make_element(ElementID="e-001", AssetID="AST-002", row_number=2)
    result = validate_elements([first, second], config)
    assert "DUPLICATE_ELEMENT_ID" not in codes(result)


def test_default_config_used_without_categories_has_no_allowed_materials():
    assert default_config().get_category_rules("Walls") is not None
    assert default_config().get_category_rules("NoSuchCategory") is None
