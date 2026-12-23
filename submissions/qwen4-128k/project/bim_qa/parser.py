"""Parser for BIM data files."""

import csv
import json
from pathlib import Path
from typing import List, Dict, Any


class ParseError(Exception):
    """Exception raised for parsing errors."""
    pass


class BIMParser:
    """Parser for BIM data files."""
    
    def __init__(self):
        """Initialize parser."""
        pass
    
    def parse_csv(self, file_path: Path) -> List[Dict[str, Any]]:
        """Parse CSV file."""
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        if file_path.suffix.lower() != ".csv":
            raise ParseError(f"Unsupported file type: {file_path.suffix}")
        
        elements = []
        
        try:
            with file_path.open("r", newline="") as f:
                reader = csv.DictReader(f)
                
                # Check for duplicate headers
                if reader.fieldnames and len(reader.fieldnames) != len(set(reader.fieldnames)):
                    raise ParseError("Duplicate column headers found")
                
                for row in reader:
                    # Strip whitespace from keys and values
                    cleaned_row = {k.strip(): v.strip() if isinstance(v, str) else v for k, v in row.items()}
                    elements.append(cleaned_row)
        except Exception as e:
            if isinstance(e, ParseError):
                raise
            raise ParseError(f"Failed to parse CSV: {e}")
        
        return elements
    
    def parse_json(self, file_path: Path) -> List[Dict[str, Any]]:
        """Parse JSON file."""
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        if file_path.suffix.lower() != ".json":
            raise ParseError(f"Unsupported file type: {file_path.suffix}")
        
        try:
            with file_path.open("r") as f:
                data = json.load(f)
            
            if not isinstance(data, list):
                raise ParseError("JSON root must be an array")
            
            elements = []
            for item in data:
                if not isinstance(item, dict):
                    raise ParseError("Each element must be an object")
                elements.append(item)
            
            return elements
        except json.JSONDecodeError as e:
            raise ParseError(f"Invalid JSON: {e}")