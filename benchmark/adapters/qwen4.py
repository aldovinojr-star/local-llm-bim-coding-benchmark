"""Read-only interface adapter for the original Qwen4 output."""
import csv
import json
from dataclasses import replace
from common import cli_help, csv_file, json_file, rejected

def build_cases(project, tmp):
    from bim_qa.models import BimElement, ValidationReport
    from bim_qa.config import load_config, ValidationConfig, ValidationRule
    from bim_qa.validator import ValidationEngine
    from bim_qa.parser import parse_csv, parse_json, ParseError
    from bim_qa.reporter import generate_csv_report, generate_json_report
    config = load_config(project / "bim_qa/rules/default_rules.json")
    engine = ValidationEngine(config)
    row = dict(ElementID="E1", Category="Wall", Family="Basic Wall", Type="Exterior",
               Level="Level 1", FireRating="60", AssetID="A1", Material="Concrete")
    base = BimElement("E1","Wall","Basic Wall","Exterior","Level 1","60","A1","Concrete")
    def codes(element, eng=engine):
        return [v.rule_id for v in eng.validate_elements([element])[0].violations]
    def jf(name, data): return json_file(tmp/name, data)
    def cf(name, data, fields=None): return csv_file(tmp/name, data, fields) if fields else csv_file(tmp/name, data)
    def rule_engine(rule): return ValidationEngine(ValidationConfig(global_rules=[rule]))
    def duplicate(field):
        other=replace(base,asset_id="A2") if field=="RIG-009" else replace(base,element_id="E2")
        return sum(any(v.rule_id==field for v in r.violations) for r in engine.validate_elements([base,other]))
    def bad_json():
        p=tmp/"bad.json";p.write_text("[{",encoding="utf-8")
        return rejected(parse_json,p,ParseError)
    def empty_report():
        rr=ValidationReport(0,0,0,{},None,[])
        j=tmp/"empty_report.json"; c=tmp/"empty_report.csv"
        generate_json_report(rr,j);generate_csv_report(rr,c)
        with c.open() as f: cell=next(r[1] for r in csv.reader(f) if r and r[0]=="Compliance Rate")
        return json.loads(j.read_text())["summary"]["compliance_rate"],cell
    def category_stats():
        rr=engine.validate_elements([base,replace(base,element_id="E2",category="Door",asset_id="A2")])
        report=ValidationReport(2,0,2,{"Warning":2},0,rr)
        p=tmp/"report.json";generate_json_report(report,p);d=json.loads(p.read_text())
        return any("categor" in k.lower() for k in d.keys()|d["summary"].keys())
    return {
        "cli_help":lambda:cli_help(project,"bim_qa.cli"),
        "csv_valid":lambda:len(parse_csv(cf("valid.csv",[row]))),
        "json_valid":lambda:len(parse_json(jf("valid.json",[row]))),
        "valid_wall":lambda:engine.validate_elements([base])[0].is_compliant,
        "required_family":lambda:"RIG-003" in codes(replace(base,family="")),
        "duplicate_element":lambda:duplicate("RIG-009"),
        "duplicate_asset":lambda:duplicate("RIG-010"),
        "invalid_rating":lambda:"WAL-002" in codes(replace(base,fire_rating="999")),
        "category_rating":lambda:"WIN-002" in codes(replace(base,category="Window",material="Glass",fire_rating="180")),
        "category_material":lambda:"WAL-001" in codes(replace(base,material="Banana")),
        "whitespace":lambda:"RIG-003" in codes(replace(base,family="   ")),
        "missing_id":lambda:len(parse_csv(cf("missing_id.csv",[dict(row,ElementID="")]))),
        "missing_category":lambda:len(parse_json(jf("missing_category.json",[dict(row,Category="")]))),
        "null_family":lambda:"RIG-003" in codes(parse_json(jf("null.json",[dict(row,Family=None)]))[0]),
        "unrelated_csv":lambda:rejected(parse_csv,cf("headers.csv",[{"wrong":"x"}],["wrong"]),ParseError),
        "malformed_json":bad_json,
        "mixed_json":lambda:rejected(parse_json,jf("mixed.json",[row,123]),ParseError),
        "info_compliance":lambda:rule_engine(ValidationRule("INFO-1","Family","required","Info")).validate_elements([replace(base,fire_rating="1.5",family="")])[0].is_compliant,
        "configured_level":lambda:"L" not in codes(base,rule_engine(ValidationRule("L","Level","valid_values","Warning",{"allowed_values":["Level 1"]}))),
        "invalid_level":lambda:any(v.field_name=="Level" for v in engine.validate_elements([replace(base,level="UNKNOWN LEVEL")])[0].violations),
        "empty_dataset":lambda:parse_json(jf("empty.json",[]))==[],
        "empty_report":empty_report,
        "category_stats":category_stats,
    }
