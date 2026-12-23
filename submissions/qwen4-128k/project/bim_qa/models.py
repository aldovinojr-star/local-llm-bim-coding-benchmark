"""Data models for BIM validation results."""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional
from enum import Enum


class Severity(Enum):
    """Severity levels for validation violations."""
    
    CRITICAL = "Critical"
    WARNING = "Warning"
    INFO = "Info"
    
    def __str__(self) -> str:
        """Return string representation of severity level."""
        return self.value


@dataclass
class Violation:
    """Represents a single validation violation."""
    
    element_id: str
    rule: str
    message: str
    severity: Severity
    field: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert violation to dictionary."""
        return {
            "element_id": self.element_id,
            "rule": self.rule,
            "message": self.message,
            "severity": self.severity.value,
            "field": self.field,
        }


@dataclass
class ElementValidationResult:
    """Represents validation results for a single element."""
    
    element_id: str
    is_compliant: bool
    violations: List[Violation] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert element result to dictionary."""
        return {
            "element_id": self.element_id,
            "is_compliant": self.is_compliant,
            "violations": [v.to_dict() for v in self.violations],
        }


@dataclass
class CategoryStats:
    """Statistics for a specific category."""
    
    category: str
    total_elements: int
    compliant_elements: int
    critical_violations: int
    warning_violations: int
    info_violations: int
    
    @property
    def compliance_percentage(self) -> Optional[float]:
        """Calculate compliance percentage."""
        if self.total_elements == 0:
            return None
        return (self.compliant_elements / self.total_elements) * 100.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert category stats to dictionary."""
        return {
            "category": self.category,
            "total_elements": self.total_elements,
            "compliant_elements": self.compliant_elements,
            "critical_violations": self.critical_violations,
            "warning_violations": self.warning_violations,
            "info_violations": self.info_violations,
            "compliance_percentage": self.compliance_percentage,
        }


@dataclass
class ValidationReport:
    """Complete validation report for all elements."""
    
    total_elements: int
    compliant_elements: int
    non_compliant_elements: int
    critical_violations: int
    warning_violations: int
    info_violations: int
    category_stats: Dict[str, CategoryStats]
    element_results: List[ElementValidationResult]
    
    @property
    def compliance_percentage(self) -> Optional[float]:
        """Calculate overall compliance percentage."""
        if self.total_elements == 0:
            return None
        return (self.compliant_elements / self.total_elements) * 100.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert report to dictionary."""
        return {
            "total_elements": self.total_elements,
            "compliant_elements": self.compliant_elements,
            "non_compliant_elements": self.non_compliant_elements,
            "critical_violations": self.critical_violations,
            "warning_violations": self.warning_violations,
            "info_violations": self.info_violations,
            "compliance_percentage": self.compliance_percentage,
            "category_stats": {k: v.to_dict() for k, v in self.category_stats.items()},
            "element_results": [r.to_dict() for r in self.element_results],
        }