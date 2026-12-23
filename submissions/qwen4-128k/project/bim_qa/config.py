"""Configuration loader for validation rules."""

import json
from pathlib import Path
from typing import Dict, List, Any, Optional


class RuleConfig:
    """Configuration loader for validation rules."""
    
    def __init__(self, config_path: Path):
        """Initialize configuration loader."""
        self.config_path = config_path
        self._config: Dict[str, Any] = {}
        self._load_config()
    
    def _load_config(self) -> None:
        """Load configuration from file."""
        try:
            if self.config_path.exists():
                with self.config_path.open("r") as f:
                    self._config = json.load(f)
            else:
                self._use_defaults()
        except (json.JSONDecodeError, IOError) as e:
            raise ValueError(f"Invalid configuration file: {e}")
    
    def _use_defaults(self) -> None:
        """Use default configuration."""
        self._config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {},
            "severity_levels": {},
        }
    
    def get_required_fields(self) -> List[str]:
        """Get list of required fields."""
        return self._config.get("required_fields", [])
    
    def get_category_rules(self, category: str) -> Dict[str, Any]:
        """Get rules for a specific category."""
        category_rules = self._config.get("category_rules", {})
        return category_rules.get(category, {})
    
    def get_severity(self, rule: str) -> str:
        """Get severity level for a rule."""
        severity_levels = self._config.get("severity_levels", {})
        return severity_levels.get(rule, "Warning")
    
    def get_valid_fire_ratings(self, category: str) -> List[str]:
        """Get valid fire ratings for a category."""
        category_rules = self.get_category_rules(category)
        return category_rules.get("valid_fire_ratings", [])
    
    def get_required_category_fields(self, category: str) -> List[str]:
        """Get required fields for a category."""
        category_rules = self.get_category_rules(category)
        return category_rules.get("required_fields", [])