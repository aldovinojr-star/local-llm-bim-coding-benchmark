"""Read-only interface adapter for Qwen4 35B A3B 128K (Basalt-RTX40, RTX 4090, Windows).

Maps the 23 common checks onto the bim_qc API (parsers.parse_*_file,
config.parse_config_dict/load_config, engine.ValidationEngine,
report.write_json_report/write_summary_csv). No validation logic is added.
Category names follow this submission's own rules (Wall/Door, no Window rules).
"""
import csv,json
from common import cli_help,csv_file,json_file,rejected

def build_cases(project,tmp):
    from bim_qc.config import load_config,parse_config_dict
    from bim_qc.engine import ValidationEngine
    from bim_qc.parsers import parse_csv_file,parse_json_file,ParseError
    from bim_qc.report import write_json_report,write_summary_csv
    from bim_qc.models import Severity
    cfg_path=project/"config/rules.json"
    raw_cfg=json.loads(cfg_path.read_text(encoding="utf-8"))
    engine=ValidationEngine(load_config(cfg_path))
    row=dict(ElementID="E1",Category="Wall",Family="Basic Wall",Type="Exterior",
             Level="Level 1",FireRating="2h",AssetID="A1",Material="Concrete")
    def e(**kw):return dict(row,**kw)
    def val(*items,eng=engine):return eng.validate(list(items))
    def codes(rr):return [v.rule_id for v in rr.violations]
    # Violations carry no field attribute; the required-field rule names the field in its message.
    def family_missing(rr):return any(v.rule_id=="REQ-MISSING" and "'Family'" in v.message for v in rr.violations)
    def jf(name,data):return json_file(tmp/name,data)
    def cf(name,data,fields=None):return csv_file(tmp/name,data,fields) if fields else csv_file(tmp/name,data)
    def dup(rule):
        other=e(AssetID="A2") if rule=="DUP-ELEMENT" else e(ElementID="E2")
        # Each duplicate finding belongs to exactly one record: count records flagged.
        return sum(1 for v in val(e(),other).violations if v.rule_id==rule)
    def bad_json():
        p=tmp/"bad.json";p.write_text("[{",encoding="utf-8")
        return rejected(parse_json_file,p,ParseError)
    def info():
        # Built-in Info rule of this submission: placeholder AssetID.
        rr=val(e(AssetID="TBD"))
        return rr.compliant_elements==1 and bool(rr.violations) and all(v.severity==Severity.INFO for v in rr.violations)
    def configured_level():
        c=json.loads(json.dumps(raw_cfg));c["levels"]["allowed_values"]=["Level 1"]
        eng=ValidationEngine(parse_config_dict(c))
        return "LEVEL-INVALID" not in codes(val(e(Level="Level 1"),eng=eng))
    def empty_report():
        rr=val()
        j=write_json_report(rr,tmp/"empty-report.json")
        c=write_summary_csv(rr,tmp/"empty-summary.csv")
        with c.open(newline="",encoding="utf-8") as f:
            cell=next((r["CompliancePercent"] for r in csv.DictReader(f) if r["Category"]=="TOTAL"),"MISSING_ROW")
        return json.loads(j.read_text(encoding="utf-8"))["summary"]["compliance_percent"],cell
    def category_stats():
        rr=val(e(),e(ElementID="E2",AssetID="A2",Category="Door",Material="Steel",FireRating="1h"))
        p=write_json_report(rr,tmp/"stats.json")
        return len(json.loads(p.read_text(encoding="utf-8"))["category_statistics"])==2
    return {
        "cli_help":lambda:cli_help(project,"bim_qc"),
        "csv_valid":lambda:len(parse_csv_file(cf("valid.csv",[row]))),
        "json_valid":lambda:len(parse_json_file(jf("valid.json",[row]))),
        "valid_wall":lambda:val(e()).compliant_elements==1,
        "required_family":lambda:family_missing(val(e(Family=""))),
        "duplicate_element":lambda:dup("DUP-ELEMENT"),
        "duplicate_asset":lambda:dup("DUP-ASSET"),
        "invalid_rating":lambda:"FIRE-INVALID" in codes(val(e(FireRating="999"))),
        "category_rating":lambda:"FIRE-INVALID" in codes(val(e(Category="Window",Material="Glass",FireRating="180"))),
        "category_material":lambda:"MAT-NOT-ALLOWED" in codes(val(e(Material="Banana"))),
        "whitespace":lambda:family_missing(val(e(Family="   "))),
        "missing_id":lambda:len(parse_csv_file(cf("missing_id.csv",[e(ElementID="")]))),
        "missing_category":lambda:len(parse_json_file(jf("missing_category.json",[e(Category="")]))),
        "null_family":lambda:family_missing(val(*parse_json_file(jf("null.json",[e(Family=None)])))),
        "unrelated_csv":lambda:rejected(parse_csv_file,cf("headers.csv",[{"wrong":"x"}],["wrong"]),ParseError),
        "malformed_json":bad_json,
        "mixed_json":lambda:rejected(parse_json_file,jf("mixed.json",[row,123]),ParseError),
        "info_compliance":info,
        "configured_level":configured_level,
        "invalid_level":lambda:"LEVEL-INVALID" in codes(val(e(Level="UNKNOWN LEVEL"))),
        "empty_dataset":lambda:parse_json_file(jf("empty.json",[]))==[],
        "empty_report":empty_report,
        "category_stats":category_stats,
    }
