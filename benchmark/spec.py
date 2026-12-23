"""Matched independent checks from the original audit (23 total).
Fixtures are adapted to the default rules and interfaces of each submission.
A duplicate ID is expected to flag every occurrence, a strict audit policy.
A wholly unrelated CSV schema or non-object JSON record is expected to be rejected.
"""
CHECKS = [
("cli_help", "CLI help exits successfully", 0),
("csv_valid", "Valid CSV preserves its element", 1),
("json_valid", "Valid JSON preserves its element", 1),
("valid_wall", "Valid wall is compliant", True),
("required_family", "Missing Family detected", True),
("duplicate_element", "Duplicate ElementID detected on both records", 2),
("duplicate_asset", "Duplicate AssetID detected on both records", 2),
("invalid_rating", "Invalid fire rating detected", True),
("category_rating", "Window rating 180 excluded by its own rules", True),
("category_material", "Invalid wall material detected", True),
("whitespace", "Required whitespace-only value detected", True),
("missing_id", "Missing ElementID remains visible for QA", 1),
("missing_category", "Missing Category remains visible for QA", 1),
("null_family", "JSON null Family triggers required rule", True),
("unrelated_csv", "Unrelated CSV schema rejected", True),
("malformed_json", "Malformed JSON rejected", True),
("mixed_json", "Invalid non-object JSON entry rejected", True),
("info_compliance", "Info-only issue remains compliant", True),
("configured_level", "Configured allowed level accepted", True),
("invalid_level", "Invalid level flagged under default configuration", True),
("empty_dataset", "Empty JSON array parses correctly", True),
("empty_report", "Empty report serializes JSON null and CSV blank", (None, "")),
("category_stats", "JSON includes category aggregates", True),
]
