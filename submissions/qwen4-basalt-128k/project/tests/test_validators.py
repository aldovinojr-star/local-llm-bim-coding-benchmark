"""Tests for the pure validation engine (no file I/O involved)."""

from __future__ import annotations

from bim_qaqc.config import CategoryRules, RuleConfig
from bim_qaqc.models import Severity
from bim_qaqc.validators import ValidationEngine
from conftest import make_element


def _rules_for_element(engine) -> list:
    return engine.validate([make_element()])


class TestHappyPath:
    def test_fully_valid_element_has_no_violations(self, engine):
        assert engine.validate([make_element()]) == []

    def test_empty_dataset_produces_no_violations(self, engine):
        assert engine.validate([]) == []


class TestRequiredFields:
    def test_empty_required_value_is_critical(self, engine):
        violations = engine.validate([make_element(FireRating="")])
        assert len(violations) == 1
        assert violations[0].rule_id == "required_field_missing"
        assert violations[0].severity is Severity.CRITICAL
        assert "FireRating" in violations[0].message

    def test_absent_key_is_treated_as_missing(self, engine):
        violations = engine.validate([make_element(Material=None)])
        assert [v.rule_id for v in violations] == ["required_field_missing"]

    def test_whitespace_only_value_is_missing(self, engine):
        violations = engine.validate([make_element(Family="   ")])
        assert [v.rule_id for v in violations] == ["required_field_missing"]

    def test_null_sentinel_is_missing(self, engine):
        violations = engine.validate([make_element(Material="null")])
        assert [v.rule_id for v in violations] == ["required_field_missing"]

    def test_missing_element_id_uses_row_label(self, engine):
        violations = engine.validate([make_element(index=4, ElementID="")])
        assert violations[0].element_id == "<row 5>"


class TestDuplicates:
    def test_duplicate_element_id_flags_second_occurrence(self, engine):
        elements = [
            make_element(0, AssetID="AST-000001"),
            make_element(1, AssetID="AST-000002"),
        ]  # same ElementID by default
        violations = engine.validate(elements)
        assert len(violations) == 1
        assert violations[0].rule_id == "duplicate_element_id"
        assert violations[0].severity is Severity.CRITICAL
        assert violations[0].source_index == 1

    def test_three_occurrences_yield_two_violations(self, engine):
        elements = [
            make_element(0, AssetID="AST-000001"),
            make_element(1, AssetID="AST-000002"),
            make_element(2, AssetID="AST-000003"),
        ]
        violations = engine.validate(elements)
        duplicates = [
            v for v in violations if v.rule_id == "duplicate_element_id"
        ]
        assert len(duplicates) == 2
        assert {v.source_index for v in duplicates} == {1, 2}

    def test_duplicate_asset_id_is_warning(self, engine):
        elements = [
            make_element(0, ElementID="DOR-00001"),
            make_element(1, ElementID="DOR-00002"),
        ]  # same AssetID by default
        violations = engine.validate(elements)
        assert len(violations) == 1
        assert violations[0].rule_id == "duplicate_asset_id"
        assert violations[0].severity is Severity.WARNING

    def test_unique_ids_produce_no_duplicate_violations(self, engine):
        elements = [
            make_element(0, ElementID="DOR-00001", AssetID="AST-000001"),
            make_element(1, ElementID="DOR-00002", AssetID="AST-000002"),
        ]
        assert engine.validate(elements) == []


class TestFireRatings:
    def test_invalid_global_fire_rating_is_critical(self, engine):
        violations = engine.validate(
            [make_element(Category="Wall", FireRating="6HR")]
        )
        assert [v.rule_id for v in violations] == ["invalid_fire_rating"]
        assert violations[0].severity is Severity.CRITICAL

    def test_category_list_replaces_global_list(self, engine):
        # 4HR is globally valid but NOT valid for Doors.
        violations = engine.validate([make_element(FireRating="4HR")])
        assert [v.rule_id for v in violations] == ["invalid_fire_rating"]

    def test_case_insensitive_rating_match(self, engine):
        assert engine.validate([make_element(FireRating="90min")]) == []

    def test_missing_rating_is_not_double_reported(self, engine):
        violations = engine.validate([make_element(FireRating="")])
        assert [v.rule_id for v in violations] == ["required_field_missing"]


class TestLevels:
    def test_invalid_level_is_warning(self, engine):
        violations = engine.validate([make_element(Level="L99")])
        assert [v.rule_id for v in violations] == ["invalid_level"]
        assert violations[0].severity is Severity.WARNING

    def test_category_level_override(self):
        config = RuleConfig(
            version="test",
            required_fields=("ElementID",),
            valid_fire_ratings=("1HR",),
            valid_levels=("L01",),
            categories={"Door": CategoryRules(name="Door", valid_levels=("L00",))},
            id_patterns={},
            severities={},
        )
        engine = ValidationEngine(config)
        assert engine.validate([make_element(Level="L00", FireRating="1HR")]) == []
        violations = engine.validate([make_element(Level="L01", FireRating="1HR")])
        assert [v.rule_id for v in violations] == ["invalid_level"]


class TestCategories:
    def test_unknown_category_is_info(self, engine):
        violations = engine.validate(
            [make_element(Category="Beagle", FireRating="2HR")]
        )
        assert [v.rule_id for v in violations] == ["unknown_category"]
        assert violations[0].severity is Severity.INFO

    def test_missing_category_is_not_unknown(self, engine):
        violations = engine.validate([make_element(Category="", FireRating="2HR")])
        assert [v.rule_id for v in violations] == ["required_field_missing"]

    def test_category_required_field_missing_is_critical(self, engine):
        violations = engine.validate(
            [make_element(Category="Equipment", FireRating="1HR", PowerRating="")]
        )
        assert [v.rule_id for v in violations] == ["category_field_missing"]
        assert violations[0].severity is Severity.CRITICAL

    def test_category_required_field_present_passes(self, engine):
        violations = engine.validate(
            [
                make_element(
                    Category="Equipment", FireRating="1HR", PowerRating="15kW"
                )
            ]
        )
        assert violations == []


class TestNamingPatterns:
    def test_bad_element_id_pattern_is_warning(self, engine):
        violations = engine.validate([make_element(ElementID="door-1")])
        assert [v.rule_id for v in violations] == ["element_id_pattern"]
        assert violations[0].severity is Severity.WARNING

    def test_bad_asset_id_pattern_is_info(self, engine):
        violations = engine.validate([make_element(AssetID="AST-123")])
        assert [v.rule_id for v in violations] == ["asset_id_pattern"]
        assert violations[0].severity is Severity.INFO

    def test_missing_value_skips_pattern_check(self, engine):
        violations = engine.validate([make_element(AssetID="")])
        # The empty value is reported as missing, but not as a pattern miss.
        assert [v.rule_id for v in violations] == ["required_field_missing"]


class TestOrdering:
    def test_violations_sorted_by_severity_then_rule(self, engine):
        element = make_element(
            ElementID="door-1", Level="L99", Material=""
        )
        violations = engine.validate([element])
        assert violations[0].severity is Severity.CRITICAL
        assert [v.rule_id for v in violations[1:]] == [
            "element_id_pattern",
            "invalid_level",
        ]
