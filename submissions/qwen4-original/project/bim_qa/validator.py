"""Validation engine for BIM element data.

Implements category-specific validation rules and generates compliance results.
"""

import re
from typing import Any

from .config import ValidationConfig, CategoryRules, ValidationRule
from .models import BimElement, Violation, Severity, ComplianceResult


class ValidationError(Exception):
    """Raised when validation cannot be performed."""

    pass


class ValidationEngine:
    """Main validation engine for BIM data.

    Validates elements against global rules and category-specific rules,
    detecting missing required values, duplicates, invalid fire ratings,
    and invalid levels.
    """

    def __init__(self, config: ValidationConfig):
        """Initialize validation engine with configuration.

        Args:
            config: Validation configuration object.
        """
        self.config = config
        self._valid_levels: set[str] = set()
        self._valid_fire_ratings: set[str] = set()

    def validate_elements(self, elements: list[BimElement]) -> list[ComplianceResult]:
        """Validate a list of BIM elements.

        Args:
            elements: List of BimElement instances.

        Returns:
            List of ComplianceResult instances, one per element.
        """
        results: list[ComplianceResult] = []

        # Build index of element IDs for duplicate detection
        element_id_counts = self._count_field_values(elements, "element_id")
        asset_id_counts = self._count_field_values(elements, "asset_id")

        for element in elements:
            violations = self._validate_element(element, element_id_counts, asset_id_counts)
            is_compliant = len(violations) == 0

            result = ComplianceResult(
                element_id=element.element_id,
                category=element.category,
                family=element.family,
                type_name=element.type_name,
                level=element.level,
                fire_rating=element.fire_rating,
                asset_id=element.asset_id,
                material=element.material,
                is_compliant=is_compliant,
                violations=violations,
            )
            results.append(result)

        return results

    def _validate_element(
        self,
        element: BimElement,
        element_id_counts: dict[str, int],
        asset_id_counts: dict[str, int],
    ) -> list[Violation]:
        """Validate a single element against all applicable rules.

        Args:
            element: BimElement to validate.
            element_id_counts: Count of each ElementID in the dataset.
            asset_id_counts: Count of each AssetID in the dataset.

        Returns:
            List of Violation instances for this element.
        """
        violations: list[Violation] = []

        # Check for whitespace-only values in required fields
        required_fields = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]
        for field in required_fields:
            value = self._get_field_value(element, field)
            if isinstance(value, str) and value != "" and value.strip() == "":
                violations.append(Violation(
                    element_id=element.element_id,
                    rule_id="WHITESPACE-001",
                    severity=Severity.WARNING,
                    message=f"Field '{field}' contains only whitespace characters",
                    field_name=field,
                ))

        # Check for inconsistent types (numeric values in string fields)
        for field in ["level", "fire_rating"]:
            value = getattr(element, field, None)
            if isinstance(value, str):
                # Check if it looks like a number (e.g., "25" instead of "Level 25")
                if value.isdigit():
                    violations.append(Violation(
                        element_id=element.element_id,
                        rule_id="TYPE-001",
                        severity=Severity.WARNING,
                        message=f"Field '{field}' has numeric value '{value}', but expected string type",
                        field_name=field,
                    ))

        # Get rules for this element's category
        category_rules = self._get_category_rules(element.category)
        global_rules = self.config.global_rules

        # Always check global rules (category-specific rules are additive)
        all_rules = global_rules + category_rules

        for rule in all_rules:
            violation = self._check_rule(element, rule, element_id_counts, asset_id_counts)
            if violation is not None:
                violations.append(violation)

        return violations

    def _get_field_value(self, element: BimElement, field_name: str) -> str:
        """Get the value of a field from an element.

        Args:
            element: BimElement.
            field_name: Name of the field (e.g., 'ElementID', 'Category').

        Returns:
            Field value as string, empty string if missing.
        """
        # Handle both naming conventions (underscore and camelCase)
        if field_name in ["ElementID", "element_id"]:
            return element.element_id
        if field_name in ["Category", "category"]:
            return element.category
        if field_name in ["Family", "family"]:
            return element.family
        if field_name in ["Type", "type"]:
            return element.type_name
        if field_name in ["Level", "level"]:
            return element.level
        if field_name in ["FireRating", "fire_rating"]:
            return element.fire_rating
        if field_name in ["AssetID", "asset_id"]:
            return element.asset_id
        if field_name in ["Material", "material"]:
            return element.material
        
        # Fallback to raw_data for unknown fields
        return str(element.raw_data.get(field_name, ""))

    def _get_category_rules(self, category: str) -> list[ValidationRule]:
        """Get rules for a specific category.

        Args:
            category: Category name.

        Returns:
            List of ValidationRule instances.
        """
        if category not in self.config.categories:
            return []  # Use global rules only

        return self.config.categories[category].rules

    def _check_rule(
        self,
        element: BimElement,
        rule: ValidationRule,
        element_id_counts: dict[str, int],
        asset_id_counts: dict[str, int],
    ) -> Violation | None:
        """Check if an element violates a specific rule.

        Args:
            element: BimElement to validate.
            rule: ValidationRule to check.
            element_id_counts: Count of each ElementID.
            asset_id_counts: Count of each AssetID.

        Returns:
            Violation if rule violated, None otherwise.
        """
        field_value = self._get_field_value(element, rule.field_name)

        # Handle different rule types
        if rule.rule_type == "required":
            if not field_value or field_value.strip() == "":
                return Violation(
                    element_id=element.element_id,
                    rule_id=rule.rule_id,
                    severity=Severity[rule.severity.upper()],
                    message=f"Required field '{rule.field_name}' is missing and must be provided",
                    field_name=rule.field_name,
                )

        elif rule.rule_type == "unique":
            if rule.field_name == "ElementID":
                # Check if this ElementID is duplicated
                if element_id_counts.get(field_value, 0) > 1:
                    return Violation(
                        element_id=element.element_id,
                        rule_id=rule.rule_id,
                        severity=Severity[rule.severity.upper()],
                        message=f"'{rule.field_name}' '{field_value}' is duplicated",
                        field_name=rule.field_name,
                    )
            elif rule.field_name == "AssetID":
                # Check if this AssetID is duplicated
                if asset_id_counts.get(field_value, 0) > 1:
                    return Violation(
                        element_id=element.element_id,
                        rule_id=rule.rule_id,
                        severity=Severity[rule.severity.upper()],
                        message=f"'{rule.field_name}' '{field_value}' is duplicated",
                        field_name=rule.field_name,
                    )

        elif rule.rule_type == "valid_values":
            if not field_value or field_value.strip() == "":
                # Skip empty values for valid_values rules
                return None

            if rule.field_name == "Level":
                # Check level against valid levels
                if field_value not in self._get_valid_levels():
                    allowed = ", ".join(sorted(self._get_valid_levels()))
                    return Violation(
                        element_id=element.element_id,
                        rule_id=rule.rule_id,
                        severity=Severity[rule.severity.upper()],
                        message=f"Value '{field_value}' for '{rule.field_name}' is not allowed. "
                        f"Allowed values: {allowed}",
                        field_name=rule.field_name,
                    )

            elif rule.field_name == "FireRating":
                # Check fire rating against allowed values
                if field_value not in self._get_valid_fire_ratings():
                    allowed = ", ".join(sorted(self._get_valid_fire_ratings()))
                    return Violation(
                        element_id=element.element_id,
                        rule_id=rule.rule_id,
                        severity=Severity[rule.severity.upper()],
                        message=f"Value '{field_value}' for '{rule.field_name}' is not allowed. "
                        f"Allowed values: {allowed}",
                        field_name=rule.field_name,
                    )

            elif rule.rule_type == "regex":
                # Check field value against regex pattern
                pattern = rule.parameters.get("pattern", "")
                if pattern and not re.match(pattern, field_value):
                    return Violation(
                        element_id=element.element_id,
                        rule_id=rule.rule_id,
                        severity=Severity[rule.severity.upper()],
                        message=f"Value '{field_value}' for '{rule.field_name}' does not match pattern",
                        field_name=rule.field_name,
                    )

        return None

    def _get_field_value(self, element: BimElement, field_name: str) -> str:
        """Get the value of a field from an element.

        Args:
            element: BimElement.
            field_name: Name of the field (e.g., 'ElementID', 'Category').

        Returns:
            Field value as string, empty string if missing.
        """
        # Handle both naming conventions (underscore and camelCase)
        if field_name in ["ElementID", "element_id"]:
            return element.element_id
        if field_name in ["Category", "category"]:
            return element.category
        if field_name in ["Family", "family"]:
            return element.family
        if field_name in ["Type", "type"]:
            return element.type_name
        if field_name in ["Level", "level"]:
            return element.level
        if field_name in ["FireRating", "fire_rating"]:
            return element.fire_rating
        if field_name in ["AssetID", "asset_id"]:
            return element.asset_id
        if field_name in ["Material", "material"]:
            return element.material
        
        # Fallback to raw_data for unknown fields
        return str(element.raw_data.get(field_name, ""))

    def _count_field_values(self, elements: list[BimElement], field_name: str) -> dict[str, int]:
        """Count occurrences of each value in a field.

        Args:
            elements: List of elements.
            field_name: Name of the field to count.

        Returns:
            Dictionary mapping field values to counts.
        """
        counts: dict[str, int] = {}

        for element in elements:
            value = self._get_field_value(element, field_name)
            if value:
                counts[value] = counts.get(value, 0) + 1

        return counts

    def _get_valid_levels(self) -> set[str]:
        """Get set of valid level values from configuration.

        Returns:
            Set of valid level strings.
        """
        # Default valid levels if not configured
        default_levels = {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10"}

        # Try to get from config
        for category in self.config.categories.values():
            for rule in category.rules:
                if rule.field_name == "Level" and rule.rule_type == "valid_values":
                    if "allowed_values" in rule.parameters:
                        return set(rule.parameters["allowed_values"])

        return default_levels

    def _get_valid_fire_ratings(self) -> set[str]:
        """Get set of valid fire rating values from configuration.

        Returns:
            Set of valid fire rating strings.
        """
        # Default valid fire ratings
        default_ratings = {
            "0", "30", "60", "90", "120", "150", "180", "240", "300",
            "0.5", "1", "1.5", "2", "2.5", "3", "4",
        }

        # Try to get from config
        for category in self.config.categories.values():
            for rule in category.rules:
                if rule.field_name == "FireRating" and rule.rule_type == "valid_values":
                    if "allowed_values" in rule.parameters:
                        return set(rule.parameters["allowed_values"])

        return default_ratings


# Global rules (always applied)
global_rules: list[ValidationRule] = [
    ValidationRule(
        rule_id="RIG-001",
        field_name="ElementID",
        rule_type="required",
        severity="Critical",
    ),
    ValidationRule(
        rule_id="RIG-002",
        field_name="Category",
        rule_type="required",
        severity="Critical",
    ),
    ValidationRule(
        rule_id="RIG-003",
        field_name="Family",
        rule_type="required",
        severity="Warning",
    ),
    ValidationRule(
        rule_id="RIG-004",
        field_name="Type",
        rule_type="required",
        severity="Warning",
    ),
    ValidationRule(
        rule_id="RIG-005",
        field_name="Level",
        rule_type="required",
        severity="Warning",
    ),
    ValidationRule(
        rule_id="RIG-006",
        field_name="FireRating",
        rule_type="required",
        severity="Warning",
    ),
    ValidationRule(
        rule_id="RIG-007",
        field_name="AssetID",
        rule_type="required",
        severity="Warning",
    ),
    ValidationRule(
        rule_id="RIG-008",
        field_name="Material",
        rule_type="required",
        severity="Warning",
    ),
    ValidationRule(
        rule_id="RIG-009",
        field_name="ElementID",
        rule_type="unique",
        severity="Critical",
    ),
    ValidationRule(
        rule_id="RIG-010",
        field_name="AssetID",
        rule_type="unique",
        severity="Warning",
    ),
]