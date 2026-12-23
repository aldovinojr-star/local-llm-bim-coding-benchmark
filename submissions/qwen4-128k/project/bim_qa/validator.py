"""Validation engine for BIM elements."""

from typing import Dict, List, Any, Set
from collections import defaultdict
from .config import RuleConfig
from .models import Severity, Violation, ElementValidationResult, CategoryStats, ValidationReport


class BIMValidator:
    """Validation engine for BIM elements."""
    
    def __init__(self, config: RuleConfig):
        """Initialize validator."""
        self.config = config
    
    def validate_elements(self, elements: List[Dict[str, Any]]) -> ValidationReport:
        """Validate a list of elements."""
        if not elements:
            return ValidationReport(
                total_elements=0,
                compliant_elements=0,
                non_compliant_elements=0,
                critical_violations=0,
                warning_violations=0,
                info_violations=0,
                category_stats={},
                element_results=[],
            )
        
        element_results = []
        category_stats = defaultdict(lambda: {"total": 0, "compliant": 0, "critical": 0, "warning": 0, "info": 0})
        
        # Track duplicates
        element_ids: Set[str] = set()
        asset_ids: Set[str] = set()
        
        for element in elements:
            result = self._validate_element(element, element_ids, asset_ids, category_stats)
            element_results.append(result)
        
        # Build category statistics
        category_stats_dict = {}
        for category, stats in category_stats.items():
            category_stats_dict[category] = CategoryStats(
                category=category,
                total_elements=stats["total"],
                compliant_elements=stats["compliant"],
                critical_violations=stats["critical"],
                warning_violations=stats["warning"],
                info_violations=stats["info"],
            )
        
        # Count compliant and non-compliant elements
        compliant_count = sum(1 for r in element_results if r.is_compliant)
        non_compliant_count = len(element_results) - compliant_count
        
        # Count violations by severity
        critical_violations = sum(1 for r in element_results for v in r.violations if v.severity == Severity.CRITICAL)
        warning_violations = sum(1 for r in element_results for v in r.violations if v.severity == Severity.WARNING)
        info_violations = sum(1 for r in element_results for v in r.violations if v.severity == Severity.INFO)
        
        return ValidationReport(
            total_elements=len(elements),
            compliant_elements=compliant_count,
            non_compliant_elements=non_compliant_count,
            critical_violations=critical_violations,
            warning_violations=warning_violations,
            info_violations=info_violations,
            category_stats=category_stats_dict,
            element_results=element_results,
        )
    
    def _validate_element(self, element: Dict[str, Any], element_ids: Set[str], 
                          asset_ids: Set[str], category_stats: Dict[str, Dict[str, int]]) -> ElementValidationResult:
        """Validate an individual element."""
        element_id = element.get("ElementID", "")
        category = element.get("Category", "")
        
        # Track category statistics
        if category not in category_stats:
            category_stats[category] = {"total": 0, "compliant": 0, "critical": 0, "warning": 0, "info": 0}
        
        category_stats[category]["total"] += 1
        
        violations = []
        
        # Check required fields
        self._check_required_fields(element, violations)
        
        # Check for duplicate ElementID
        if element_id in element_ids:
            violations.append(Violation(
                element_id=element_id,
                rule="duplicate_element_id",
                message=f"ElementID '{element_id}' is already used",
                severity=Severity.CRITICAL,
                field="ElementID",
            ))
        else:
            element_ids.add(element_id)
        
        # Check for duplicate AssetID
        asset_id = element.get("AssetID", "")
        if asset_id in asset_ids:
            violations.append(Violation(
                element_id=element_id,
                rule="duplicate_asset_id",
                message=f"AssetID '{asset_id}' is already used",
                severity=Severity.CRITICAL,
                field="AssetID",
            ))
        else:
            asset_ids.add(asset_id)
        
        # Check category-specific rules
        category_rules = self.config.get_category_rules(category)
        if category_rules:
            self._check_category_rules(element, category, category_rules, violations)
        
        # Determine compliance status
        has_critical = any(v.severity == Severity.CRITICAL for v in violations)
        has_warning = any(v.severity == Severity.WARNING for v in violations)
        
        # Element is compliant if no Critical or Warning violations
        is_compliant = not (has_critical or has_warning)
        
        # Update category statistics
        if is_compliant:
            category_stats[category]["compliant"] += 1
        
        # Count violations by severity
        for violation in violations:
            if violation.severity == Severity.CRITICAL:
                category_stats[category]["critical"] += 1
            elif violation.severity == Severity.WARNING:
                category_stats[category]["warning"] += 1
            elif violation.severity == Severity.INFO:
                category_stats[category]["info"] += 1
        
        return ElementValidationResult(
            element_id=element_id,
            is_compliant=is_compliant,
            violations=violations,
        )
    
    def _check_required_fields(self, element: Dict[str, Any], violations: List[Violation]) -> None:
        """Check required fields."""
        required_fields = self.config.get_required_fields()
        
        for field in required_fields:
            value = element.get(field, "")
            # Check if field is missing or empty
            if field not in element or not value or (isinstance(value, str) and not value.strip()):
                violations.append(Violation(
                    element_id=element.get("ElementID", ""),
                    rule="missing_required_field",
                    message=f"Missing required field: {field}",
                    severity=Severity.CRITICAL,
                    field=field,
                ))
    
    def _check_category_rules(self, element: Dict[str, Any], category: str, 
                             category_rules: Dict[str, Any], violations: List[Violation]) -> None:
        """Check category-specific rules."""
        # Check required fields for this category
        required_fields = category_rules.get("required_fields", [])
        for field in required_fields:
            value = element.get(field, "")
            if not value or (isinstance(value, str) and not value.strip()):
                violations.append(Violation(
                    element_id=element.get("ElementID", ""),
                    rule="missing_required_field",
                    message=f"Missing required field: {field}",
                    severity=Severity.CRITICAL,
                    field=field,
                ))
        
        # Check valid fire ratings
        valid_fire_ratings = category_rules.get("valid_fire_ratings", [])
        if valid_fire_ratings:
            fire_rating = element.get("FireRating", "")
            if fire_rating and fire_rating not in valid_fire_ratings:
                violations.append(Violation(
                    element_id=element.get("ElementID", ""),
                    rule="invalid_fire_rating",
                    message=f"Invalid fire rating: '{fire_rating}'",
                    severity=Severity.CRITICAL,
                    field="FireRating",
                ))
        
        # Check valid level (numeric only, 1-998)
        level = element.get("Level", "")
        if level:
            try:
                level_num = int(level)
                if level_num < 1 or level_num > 998:
                    violations.append(Violation(
                        element_id=element.get("ElementID", ""),
                        rule="invalid_level",
                        message=f"Level number '{level}' is outside acceptable range (1-998)",
                        severity=Severity.CRITICAL,
                        field="Level",
                    ))
            except ValueError:
                violations.append(Violation(
                    element_id=element.get("ElementID", ""),
                    rule="invalid_level",
                    message=f"Level number '{level}' is outside acceptable range (1-998)",
                    severity=Severity.CRITICAL,
                    field="Level",
                ))