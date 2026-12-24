"""Read-only interface adapter for glimmer-basalt-128k (bim_qa package).

Translates the 23 spec checks to this submission's actual interfaces and
shipped default rules (config/default_rules.json), under the strict audit
policy from RUBRIC.md:

- a duplicate ID must flag BOTH records sharing it (strict);
- a wholly unrelated CSV schema / non-object JSON entry must be REJECTED
  by the parser (recording-and-excluding does not pass);
- missing ElementID/Category must remain visible (parsed, not dropped);
- an Info-only issue must leave the element compliant.

The adapter supplies no business logic and redefines no pass conditions;
cases use the submission's own rule configuration and interfaces.
"""
import csv
import json

from common import cli_help, csv_file, json_file, rejected


def build_cases(project, tmp):
    from bim_qa.config import load_config
    from bim_qa.models import Severity
    from bim_qa.parsers import load_csv, load_json, ParseError
    from bim_qa.reporters import write_json_report, write_csv_report
    from bim_qa.validators import validate_elements

    cfg = load_config(project / "config" / "default_rules.json")

    # A valid Walls record under the shipped defaults: levels
    # Ground/L01-L05/Roof, ratings 30-120 min/hr plus EI/R notations.
    row = dict(ElementID="E1", Category="Walls", Family="Basic Wall",
               Type="Exterior", Level="L01", FireRating="60 min",
               AssetID="A1", Material="Concrete")

    def val(*items, config=cfg):
        return validate_elements(list(items), config)

    def codes(rr):
        return [v.code for v in rr.violations]

    def family_missing(rr):
        return any(v.field == "Family" and v.code == "missing_family"
                   for v in rr.violations)

    def jf(name, data):
        return json_file(tmp / name, data)

    def cf(name, data, fields=None):
        return csv_file(tmp / name, data, fields) if fields else csv_file(tmp / name, data)

    def duplicate(code, other):
        # Strict policy: a duplicate ID must flag BOTH records; each record
        # yields at most one violation of `code`, so the count of violations
        # with that code is the number of records flagged.
        return len([v for v in val(row, dict(row, **other)).violations
                    if v.code == code])

    def bad_json():
        p = tmp / "bad.json"
        p.write_text("[{", encoding="utf-8")
        return rejected(load_json, p, ParseError)

    def info():
        rr = val(dict(row, Family=" Basic Wall "))  # whitespace_trimmed -> Info only
        return (rr.compliant_elements == 1 and bool(rr.violations)
                and all(v.severity == Severity.INFO for v in rr.violations))

    def configured_level():
        custom = load_config(jf("custom-levels.json", {
            "required_fields": list(row),
            "global": {"allowed_levels": ["Level 1"],
                       "valid_fire_ratings": ["60 min"]},
        }))
        return "invalid_level" not in codes(
            val(dict(row, Level="Level 1"), config=custom))

    def empty_report():
        rr = val()
        j = tmp / "empty-report.json"
        c = tmp / "empty-report.csv"
        write_json_report(rr, j)
        write_csv_report(rr, c)
        with c.open() as f:
            cell = next(r["compliance_percentage"] for r in csv.DictReader(f)
                        if r["record_type"] == "summary")
        return json.loads(j.read_text())["compliance_percentage"], cell

    def category_stats():
        rr = val(row, dict(row, ElementID="E2", AssetID="A2", Category="Doors"))
        p = tmp / "stats.json"
        write_json_report(rr, p)
        return len(json.loads(p.read_text())["category_statistics"]) == 2

    return {
        "cli_help": lambda: cli_help(project, "bim_qa"),
        "csv_valid": lambda: len(load_csv(cf("valid.csv", [row]))),
        "json_valid": lambda: len(load_json(jf("valid.json", [row]))),
        "valid_wall": lambda: val(row).compliant_elements == 1,
        "required_family": lambda: family_missing(val(dict(row, Family=""))),
        "duplicate_element": lambda: duplicate(
            "duplicate_element_id", {"AssetID": "A2"}),
        "duplicate_asset": lambda: duplicate(
            "duplicate_asset_id", {"ElementID": "E2"}),
        "invalid_rating": lambda: "invalid_fire_rating" in codes(
            val(dict(row, FireRating="999"))),
        # Windows carries no rating override; 180 min falls outside the
        # configured 30-120 range -> excluded by its own rules.
        "category_rating": lambda: "invalid_fire_rating" in codes(
            val(dict(row, Category="Windows", FireRating="180 min"))),
        "category_material": lambda: any(
            v.field == "Material"
            for v in val(dict(row, Material="Banana")).violations),
        "whitespace": lambda: family_missing(val(dict(row, Family="   "))),
        "missing_id": lambda: len(load_csv(
            cf("missing_id.csv", [dict(row, ElementID="")]))),
        "missing_category": lambda: len(load_json(
            jf("missing_category.json", [dict(row, Category="")]))),
        "null_family": lambda: family_missing(val(
            *load_json(jf("null.json", [dict(row, Family=None)])))),
        "unrelated_csv": lambda: rejected(
            load_csv, cf("headers.csv", [{"wrong": "x"}], ["wrong"]),
            ParseError),
        "malformed_json": bad_json,
        "mixed_json": lambda: rejected(
            load_json, jf("mixed.json", [row, 123]), ParseError),
        "info_compliance": info,
        "configured_level": configured_level,
        "invalid_level": lambda: "invalid_level" in codes(
            val(dict(row, Level="UNKNOWN LEVEL"))),
        "empty_dataset": lambda: load_json(jf("empty.json", [])) == [],
        "empty_report": empty_report,
        "category_stats": category_stats,
    }
