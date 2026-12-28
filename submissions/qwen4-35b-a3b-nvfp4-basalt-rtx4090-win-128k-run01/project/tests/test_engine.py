"""Tests for the validation engine (bim_qc.engine)."""

from __future__ import annotations

from typing import Any

import pytest

from bim_qc.engine import (
    RULE_CATEGORY_REQUIRED,
    RULE_DUPLICATE_ASSET,
    RULE_DUPLICATE_ELEMENT,
    RULE_FIRE_INVALID,
    RULE_INFO,
    RULE_LEVEL_INVALID,
    RULE_MATERIAL_NOT_ALLOWED,
    RULE_REQUIRED_MISSING,
    RULE_TYPE_INVALID,
)
from bim_qc.models import Severity


def _ids(violations: list) -> list[str]:
    return [v.rule_id for v in violations]


class TestHappyPath:
    def test_valid_element_no_violations(self, engine, valid_element) -> None:
        report = engine.validate([valid_element])
        assert report.violations == []
        assert report.compliance_percent == 100.0
        assert report.compliant_elements == 1
        assert report.total_elements == 1

    def test_category_stats_grouping(self, engine, valid_element) -> None:
        door = dict(valid_element, ElementID="D-1", Category="Door", Material="Wood")
        report = engine.validate([valid_element, door])
        assert set(report.category_stats) == {"Wall", "Door"}
        assert report.category_stats["Wall"].total_elements == 1
        assert report.category_stats["Door"].total_elements == 1


class TestMissingValues:
    def test_missing_required_field_detected(self, engine, valid_element) -> None:
        broken = dict(valid_element, Family=None)
        report = engine.validate([broken])
        missing = [v for v in report.violations if v.rule_id == RULE_REQUIRED_MISSING]
        assert len(missing) == 1
        assert "Family" in missing[0].message
        assert missing[0].severity is Severity.CRITICAL

    def test_whitespace_only_value_treated_as_missing(
        self, engine, valid_element
    ) -> None:
        broken = dict(valid_element, Material="   ")
        report = engine.validate([broken])
        assert RULE_REQUIRED_MISSING in _ids(report.violations)

    def test_null_token_values_treated_as_missing(self, engine, valid_element) -> None:
        for token in ("none", "NULL", "N/A"):
            report = engine.validate([dict(valid_element, Level=token)])
            assert RULE_REQUIRED_MISSING in _ids(report.violations), token

    def test_all_required_fields_missing(self, engine) -> None:
        report = engine.validate([{}])
        missing = [v for v in report.violations if v.rule_id == RULE_REQUIRED_MISSING]
        assert len(missing) == 8
        assert report.compliant_elements == 0

    def test_empty_dataset_compliance_is_none(self, engine) -> None:
        report = engine.validate([])
        assert report.total_elements == 0
        assert report.compliance_percent is None


class TestDuplicates:
    def test_duplicate_element_id_is_critical(self, engine, valid_element) -> None:
        second = dict(valid_element, AssetID="AST-9999")
        report = engine.validate([valid_element, second])
        dups = [v for v in report.violations if v.rule_id == RULE_DUPLICATE_ELEMENT]
        assert len(dups) == 1
        assert dups[0].severity is Severity.CRITICAL
        assert "first seen in element 1" in dups[0].message

    def test_duplicate_asset_id_is_warning(self, engine, valid_element) -> None:
        second = dict(valid_element, ElementID="W-002")
        report = engine.validate([valid_element, second])
        dups = [v for v in report.violations if v.rule_id == RULE_DUPLICATE_ASSET]
        assert len(dups) == 1
        assert dups[0].severity is Severity.WARNING

    def test_repeated_duplicates_each_reported(
        self, engine, valid_element
    ) -> None:
        # Three elements share ElementID "W-002" (distinct AssetIDs to
        # isolate the ElementID rule): occurrences 2 and 3 are duplicates.
        trio = [
            dict(valid_element, ElementID="W-002", AssetID=f"A-{i}") for i in (1, 2, 3)
        ]
        report = engine.validate(trio)
        dups = [v for v in report.violations if v.rule_id == RULE_DUPLICATE_ELEMENT]
        assert len(dups) == 2
        # Unique-ID dataset produces no violations.
        unique = [
            dict(valid_element, ElementID=f"W-{i}", AssetID=f"A-{i}") for i in (1, 2, 3)
        ]
        assert engine.validate(unique).violations == []


class TestFireRating:
    @pytest.mark.parametrize("rating", ["1h", "2h", "4h"])
    def test_valid_fire_ratings(self, engine, valid_element, rating) -> None:
        report = engine.validate([dict(valid_element, FireRating=rating)])
        assert RULE_FIRE_INVALID not in _ids(report.violations)

    def test_invalid_fire_rating_is_critical(self, engine, valid_element) -> None:
        report = engine.validate([dict(valid_element, FireRating="10h")])
        fires = [v for v in report.violations if v.rule_id == RULE_FIRE_INVALID]
        assert len(fires) == 1
        assert fires[0].severity is Severity.CRITICAL

    def test_fire_rating_case_sensitive_allowlist(self, engine, valid_element) -> None:
        report = engine.validate([dict(valid_element, FireRating="2H")])
        assert RULE_FIRE_INVALID in _ids(report.violations)


class TestLevels:
    def test_invalid_level_detected(self, engine, valid_element) -> None:
        report = engine.validate([dict(valid_element, Level="Level 99")])
        levels = [v for v in report.violations if v.rule_id == RULE_LEVEL_INVALID]
        assert len(levels) == 1
        assert levels[0].severity is Severity.CRITICAL

    def test_valid_levels(self, engine, valid_element) -> None:
        for level in ("Level 0", "Level 3"):
            report = engine.validate([dict(valid_element, Level=level)])
            assert RULE_LEVEL_INVALID not in _ids(report.violations)


class TestCategoryRules:
    def test_category_extra_required_field(self, engine, base_config_dict, valid_element) -> None:
        base_config_dict["category_rules"]["Wall"]["required_fields"] = ["Thickness"]
        from bim_qc.config import parse_config_dict
        from bim_qc.engine import ValidationEngine

        eng = ValidationEngine(parse_config_dict(base_config_dict))
        report = eng.validate([valid_element])
        cat_violations = [v for v in report.violations if v.rule_id == RULE_CATEGORY_REQUIRED]
        assert len(cat_violations) == 1
        assert "Thickness" in cat_violations[0].message

    def test_material_not_allowed_warning(self, engine, valid_element) -> None:
        report = engine.validate([dict(valid_element, Material="Marble")])
        mats = [v for v in report.violations if v.rule_id == RULE_MATERIAL_NOT_ALLOWED]
        assert len(mats) == 1
        assert mats[0].severity is Severity.WARNING

    def test_unknown_category_is_info_only(self, engine, valid_element) -> None:
        report = engine.validate([dict(valid_element, Category="Robot")])
        infos = [v for v in report.violations if v.rule_id == RULE_INFO]
        assert len(infos) == 1
        assert infos[0].severity is Severity.INFO
        assert report.compliance_percent == 100.0  # info does not affect compliance

    def test_placeholder_asset_info_rule(self, engine, base_config_dict, valid_element) -> None:
        base_config_dict["info_rules"] = {
            "placeholder_asset": {
                "field": "AssetID",
                "values": ["TBD", "NONE"],
                "message": "placeholder asset tag",
            }
        }
        from bim_qc.config import parse_config_dict
        from bim_qc.engine import ValidationEngine

        eng = ValidationEngine(parse_config_dict(base_config_dict))
        report = eng.validate([dict(valid_element, AssetID="tbd")])
        infos = [v for v in report.violations if v.rule_id == RULE_INFO]
        assert len(infos) == 1  # case-insensitive match
        assert report.compliant_elements == 1  # Info never blocks compliance


class TestDataTypes:
    def test_numeric_ids_coerced_to_string(self, engine, valid_element) -> None:
        element = dict(valid_element, ElementID=12345, AssetID=678)
        report = engine.validate([element])
        assert report.violations == []

    def test_numeric_element_id_deduplicates_against_string(
        self, engine, valid_element
    ) -> None:
        second = dict(valid_element, ElementID="12345", AssetID="AST-OTHER")
        report = engine.validate([dict(valid_element, ElementID=12345), second])
        assert RULE_DUPLICATE_ELEMENT in _ids(report.violations)

    def test_list_value_is_type_invalid_and_missing(self, engine, valid_element) -> None:
        report = engine.validate([dict(valid_element, Material=["Concrete", "Brick"])])
        ids = _ids(report.violations)
        assert RULE_TYPE_INVALID in ids
        assert RULE_REQUIRED_MISSING in ids  # treated as missing

    def test_boolean_value_normalized(self, engine, valid_element) -> None:
        report = engine.validate([dict(valid_element, Material=True)])
        assert RULE_TYPE_INVALID not in _ids(report.violations)


class TestCompliance:
    def test_info_only_violations_keep_compliance_100(self, engine, valid_element) -> None:
        report = engine.validate([dict(valid_element, Category="Robot")])
        assert report.compliance_percent == 100.0
        assert report.compliant_elements == 1

    def test_warning_makes_element_non_compliant(self, engine, valid_element) -> None:
        report = engine.validate([dict(valid_element, Material="Marble")])
        assert report.compliance_percent == 0.0

    def test_mixed_dataset_compliance_percentage(self, engine, valid_element) -> None:
        elements = [
            valid_element,
            dict(valid_element, ElementID="W-002", AssetID="A-2"),
            dict(valid_element, ElementID="W-003", AssetID="A-3", Level="Level 99"),
            dict(valid_element, ElementID="W-004", AssetID="A-4", Category="Robot"),
        ]
        report = engine.validate(elements)
        # 3 of 4 compliant; the Robot one has only an Info violation.
        assert report.compliance_percent == 75.0
        assert report.compliant_elements == 3

    def test_report_records_input_files(self, engine, valid_element) -> None:
        report = engine.validate([valid_element], input_files=["a.csv"])
        assert report.input_files == ["a.csv"]

    def test_whitespace_keys_normalized(self, engine, valid_element) -> None:
        element = {" ElementID ": valid_element["ElementID"], **{k: v for k, v in valid_element.items() if k != "ElementID"}}
        report = engine.validate([element])
        assert report.violations == []
