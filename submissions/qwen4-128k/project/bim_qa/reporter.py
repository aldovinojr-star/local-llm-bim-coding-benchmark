"""Report generator for validation results."""

import csv
import json
from pathlib import Path
from typing import Dict, Any
from .models import ValidationReport


class BIMReporter:
    """Report generator for validation results."""
    
    def __init__(self):
        """Initialize reporter."""
        pass
    
    def generate_csv_report(self, report: ValidationReport, output_path: Path) -> None:
        """Generate CSV report."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with output_path.open("w", newline="") as f:
            writer = csv.writer(f)
            
            # Write header
            writer.writerow(["Category", "Total", "Compliant", "Non-Compliant", "Critical", "Warning", "Info"])
            
            # Write category statistics
            for category in sorted(report.category_stats.keys()):
                stats = report.category_stats[category]
                writer.writerow([
                    stats.category,
                    stats.total_elements,
                    stats.compliant_elements,
                    stats.total_elements - stats.compliant_elements,
                    stats.critical_violations,
                    stats.warning_violations,
                    stats.info_violations,
                ])
            
            # Write element results
            for result in report.element_results:
                writer.writerow([
                    "Unknown",  # Category not available in result
                    result.element_id,
                    "true" if result.is_compliant else "false",
                    ";".join(v.rule for v in result.violations),
                ])
    
    def generate_json_report(self, report: ValidationReport, output_path: Path) -> None:
        """Generate JSON report."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        report_dict = report.to_dict()
        
        with output_path.open("w") as f:
            json.dump(report_dict, f, indent=2)