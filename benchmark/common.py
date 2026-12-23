"""Shared fixtures; deliberately independent of both submitted implementations."""
import csv
import json
import subprocess
import sys
from pathlib import Path

FIELDS = ("ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material")

def csv_file(path, rows, fields=FIELDS):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return path

def json_file(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path

def cli_help(project, module):
    return subprocess.run([sys.executable, "-B", "-m", module, "--help"],
                          cwd=project, capture_output=True, timeout=30).returncode

def rejected(parse, path, error_class):
    try:
        parse(path)
    except error_class:
        return True
    return False
