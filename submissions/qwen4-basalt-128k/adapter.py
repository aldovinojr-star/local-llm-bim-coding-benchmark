"""Read-only interface adapter for qwen4-basalt-128k (bim_qaqc package).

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
    from bim_qaqc.config import load_rule_config
    from bim_qaqc.models import BIMElement, Severity
    from bim_qaqc.parser import load_elements, BIMDataError
    from bim_qaqc.report import build_report, write_json_report, write_csv_report
    from bim_qaqc.validators import ValidationEngine

    cfg = load_rule_config(project / "config" / "default_rules.json")

    # A valid Wall under the shipped defaults: levels L00-L03/RF, ratings
    # 1HR/2HR/4HR, ID patterns ^[A-Z]{2,6}-\d{5}$ and ^AST-\d{6}$.
    row = dict(ElementID="ELE-00001", Category="Wall", Family="Basic Wall",
               Type="Exterior", Level="L01", FireRating="1HR",
               AssetID="AST-000001", Material="Concrete")

    def e(idx=0, **kw):
        return BIMElement(source_index=idx, values=dict(row, **kw))

    def val(*items, config=cfg):
        return ValidationEngine(config).validate(list(items))

    def codes(violations):
        return [v.rule_id for v in violations]

    def family_missing(violations):
        return any(v.rule_id == "required_field_missing" and "'Family'" in v.message
                   for v in violations)

    def jf(name, data):
        return json_file(tmp / name, data)

    def cf(name, data, fields=None):
        return csv_file(tmp / name, data, fields) if fields else csv_file(tmp / name, data)

    def duplicate(code, other):
        # Strict policy: count DISTINCT records flagged; both records expected.
        return len({v.source_index
                    for v in val(e(0), e(1, **other))
                    if v.rule_id == code})

    def bad_json():
        p = tmp / "bad.json"
        p.write_text("[{", encoding="utf-8")
        return rejected(load_elements, p, BIMDataError)

    def info():
        els = [e(0, AssetID="BAD-ASSET")]  # pattern breach -> Info only
        viols = val(*els)
        summary = build_report(els, viols)
        return (summary.compliant_elements == 1 and bool(viols)
                and all(v.severity == Severity.INFO for v in viols))

    def configured_level():
        custom = load_rule_config(jf("custom-levels.json", {
            "required_fields": list(row),
            "valid_fire_ratings": ["1HR", "2HR", "4HR"],
            "valid_levels": ["Level 1"],
            "categories": {"Wall": {}},
        }))
        return "invalid_level" not in codes(val(e(0, Level="Level 1"), config=custom))

    def empty_report():
        summary = build_report([], [])
        j = write_json_report(summary, tmp / "empty-report.json")
        c = write_csv_report(summary, tmp / "empty-report.csv")
        with c.open() as f:
            cell = next(r[1] for r in csv.reader(f)
                        if len(r) == 2 and r[0] == "compliance_percent")
        payload = json.loads(j.read_text())
        return payload["summary"]["compliance_percent"], cell

    def category_stats():
        els = [e(0), e(1, ElementID="ELE-00002", AssetID="AST-000002",
                 Category="Door", FireRating="1HR")]
        summary = build_report(els, val(*els))
        p = write_json_report(summary, tmp / "stats.json")
        return len(json.loads(p.read_text())["category_statistics"]) == 2

    return {
        "cli_help": lambda: cli_help(project, "bim_qaqc"),
        "csv_valid": lambda: len(load_elements(cf("valid.csv", [row]))),
        "json_valid": lambda: len(load_elements(jf("valid.json", [row]))),
        "valid_wall": lambda: build_report([e(0)], val(e(0))).compliant_elements == 1,
        "required_family": lambda: family_missing(val(e(0, Family=""))),
        "duplicate_element": lambda: duplicate(
            "duplicate_element_id", {"AssetID": "AST-000002"}),
        "duplicate_asset": lambda: duplicate(
            "duplicate_asset_id", {"ElementID": "ELE-00002"}),
        "invalid_rating": lambda: "invalid_fire_rating" in codes(
            val(e(0, FireRating="999"))),
        # Door's own list [1HR,2HR,90MIN] excludes the globally valid 4HR:
        # category rules must be applied as written.
        "category_rating": lambda: "invalid_fire_rating" in codes(
            val(e(0, Category="Door", FireRating="4HR"))),
        "category_material": lambda: any(
            "Material" in v.message for v in val(e(0, Material="Banana"))),
        "whitespace": lambda: family_missing(val(e(0, Family="   "))),
        "missing_id": lambda: len(load_elements(
            cf("missing_id.csv", [dict(row, ElementID="")]))),
        "missing_category": lambda: len(load_elements(
            jf("missing_category.json", [dict(row, Category="")]))),
        "null_family": lambda: family_missing(val(
            *load_elements(jf("null.json", [dict(row, Family=None)])))),
        "unrelated_csv": lambda: rejected(
            load_elements, cf("headers.csv", [{"wrong": "x"}], ["wrong"]),
            BIMDataError),
        "malformed_json": bad_json,
        "mixed_json": lambda: rejected(
            load_elements, jf("mixed.json", [row, 123]), BIMDataError),
        "info_compliance": info,
        "configured_level": configured_level,
        "invalid_level": lambda: "invalid_level" in codes(
            val(e(0, Level="UNKNOWN LEVEL"))),
        "empty_dataset": lambda: load_elements(jf("empty.json", [])) == [],
        "empty_report": empty_report,
        "category_stats": category_stats,
    }
