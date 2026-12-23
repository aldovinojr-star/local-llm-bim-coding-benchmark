"""Read-only interface adapter for the original Glimmer output."""
import csv
import json
from common import cli_help, csv_file, json_file, rejected

def build_cases(project, tmp):
    from bim_qa.models import BimElement, ParseError, Severity
    from bim_qa.config import load_config, config_from_dict
    from bim_qa.validator import Validator
    from bim_qa.parsers import parse_csv, parse_json
    from bim_qa.reports import build_json_report, write_json_report, write_summary_csv
    engine=Validator(load_config(project/"config/rules.json"))
    row=dict(ElementID="E1",Category="Walls",Family="Basic Wall",Type="Exterior",
             Level="L1",FireRating="60",AssetID="A1",Material="Concrete")
    def e(**kw):return BimElement.from_mapping(dict(row,**kw))
    def val(*items,eng=engine):return eng.validate(items)
    def codes(result):return [v.rule for v in result.violations]
    def family_missing(result):return any(v.rule=="missing_required" and v.field=="Family" for v in result.violations)
    def jf(name,data):return json_file(tmp/name,data)
    def cf(name,data,fields=None):return csv_file(tmp/name,data,fields) if fields else csv_file(tmp/name,data)
    def duplicate(rule):
        other=e(AssetID="A2") if rule=="duplicate_element_id" else e(ElementID="E2")
        return sum(any(v.rule==rule for v in r.violations) for r in val(e(),other).element_results)
    def bad_json():
        p=tmp/"bad.json";p.write_text("[{",encoding="utf-8")
        return rejected(parse_json,p,ParseError)
    def info():
        rr=val(e(Level="l1",FireRating="60"))
        return rr.element_results[0].compliant and all(v.severity==Severity.INFO for v in rr.violations)
    def empty_report():
        rr=val()
        j=write_json_report(tmp/"empty_report.json",rr)
        c=write_summary_csv(tmp/"empty_report.csv",rr)
        with c.open() as f: cell=next(csv.DictReader(f))["compliance_percentage"]
        return json.loads(j.read_text())["summary"]["compliance_percentage"],cell
    custom=Validator(config_from_dict({"valid_levels":["Level 1"],"category_rules":{"Walls":{"allowed_fire_ratings":["60 min"]}}}))
    return {
        "cli_help":lambda:cli_help(project,"bim_qa"),
        "csv_valid":lambda:len(parse_csv(cf("valid.csv",[row])).elements),
        "json_valid":lambda:len(parse_json(jf("valid.json",[row])).elements),
        "valid_wall":lambda:val(e()).element_results[0].compliant,
        "required_family":lambda:family_missing(val(e(Family=""))),
        "duplicate_element":lambda:duplicate("duplicate_element_id"),
        "duplicate_asset":lambda:duplicate("duplicate_asset_id"),
        "invalid_rating":lambda:"invalid_fire_rating" in codes(val(e(FireRating="999"))),
        "category_rating":lambda:"invalid_fire_rating" in codes(val(e(Category="Windows",Material="Glass",FireRating="180"))),
        "category_material":lambda:"material_not_allowed" in codes(val(e(Material="Banana"))),
        "whitespace":lambda:family_missing(val(e(Family="   "))),
        "missing_id":lambda:len(parse_csv(cf("missing_id.csv",[dict(row,ElementID="")])).elements),
        "missing_category":lambda:len(parse_json(jf("missing_category.json",[dict(row,Category="")])).elements),
        "null_family":lambda:family_missing(val(*parse_json(jf("null.json",[dict(row,Family=None)])).elements)),
        "unrelated_csv":lambda:rejected(parse_csv,cf("headers.csv",[{"wrong":"x"}],["wrong"]),ParseError),
        "malformed_json":bad_json,
        "mixed_json":lambda:rejected(parse_json,jf("mixed.json",[row,123]),ParseError),
        "info_compliance":info,
        "configured_level":lambda:"invalid_level" not in codes(val(e(Level="Level 1"),eng=custom)),
        "invalid_level":lambda:"invalid_level" in codes(val(e(Level="UNKNOWN LEVEL"))),
        "empty_dataset":lambda:parse_json(jf("empty.json",[])).elements==[],
        "empty_report":empty_report,
        "category_stats":lambda:len(build_json_report(val(e(),e(ElementID="E2",AssetID="A2",Category="Doors",Material="Steel")))["category_statistics"])==2,
    }
