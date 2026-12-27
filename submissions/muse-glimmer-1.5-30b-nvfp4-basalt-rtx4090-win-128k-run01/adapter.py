"""Read-only interface adapter for Muse Glimmer 1.5 30B 128K (Basalt-RTX40, RTX 4090, Windows).

Maps the 23 common checks onto the bim_qa API (parsers.load_csv/load_json,
config.load_config, validator.validate_elements, reports.build_report/
write_json_report/write_csv_report). No validation logic is added.
Category names follow this submission's own rules (Walls/Doors/Windows).
"""
import csv,json
from common import cli_help,csv_file,json_file,rejected

def build_cases(project,tmp):
    from bim_qa.models import BIMElement,Severity
    from bim_qa.config import load_config
    from bim_qa.validator import validate_elements
    from bim_qa.parsers import load_csv,load_json,ParseError
    from bim_qa.reports import build_report,write_json_report,write_csv_report
    cfg=load_config(project/"config/default_rules.json")
    row=dict(ElementID="E1",Category="Walls",Family="Basic Wall",Type="Exterior",
             Level="L1",FireRating="60",AssetID="A1",Material="Concrete")
    def jf(name,data):return json_file(tmp/name,data)
    def cf(name,data,fields=None):return csv_file(tmp/name,data,fields) if fields else csv_file(tmp/name,data)
    # Elements are built through the submission's own JSON parser (its normalisation layer).
    counter=[0]
    def els(*rows):
        counter[0]+=1
        return load_json(jf(f"els{counter[0]}.json",list(rows)))
    def e(**kw):return dict(row,**kw)
    def val(*rows,config=cfg):return validate_elements(els(*rows) if rows else [],config)
    def codes(rr):return [v.rule for v in rr.violations]
    def family_missing(rr):return any(v.rule=="MISSING_REQUIRED_FIELD" and v.field=="Family" for v in rr.violations)
    def dup(rule):
        other=e(AssetID="A2") if rule=="DUPLICATE_ELEMENT_ID" else e(ElementID="E2")
        return sum(any(v.rule==rule for v in r.violations) for r in val(e(),other).element_results)
    def bad_json():
        p=tmp/"bad.json";p.write_text("[{",encoding="utf-8")
        return rejected(load_json,p,ParseError)
    def info():
        # Built-in Info rule of this submission: generic placeholder material.
        rr=val(e(Material="Generic"))
        r=rr.element_results[0]
        return r.compliant and bool(r.violations) and all(v.severity==Severity.INFO for v in r.violations)
    custom=load_config(jf("custom.json",{"valid_levels":["Level 1"],"categories":{"Walls":{"allowed_fire_ratings":["60"]}}}))
    def empty_report():
        rr=validate_elements([],cfg)
        j=write_json_report(tmp/"empty-report.json",build_report(rr))
        c=write_csv_report(tmp/"empty-report.csv",rr)
        with c.open(newline="",encoding="utf-8") as f:
            cell=next((r[4] for r in csv.reader(f) if r and r[0]=="TOTAL"),"MISSING_ROW")
        return json.loads(j.read_text(encoding="utf-8"))["summary"]["compliance_percentage"],cell
    def category_stats():
        rr=val(e(),e(ElementID="E2",AssetID="A2",Category="Doors",Material="Steel"))
        p=write_json_report(tmp/"stats.json",build_report(rr))
        return len(json.loads(p.read_text(encoding="utf-8"))["category_statistics"])==2
    return {
        "cli_help":lambda:cli_help(project,"bim_qa"),
        "csv_valid":lambda:len(load_csv(cf("valid.csv",[row]))),
        "json_valid":lambda:len(load_json(jf("valid.json",[row]))),
        "valid_wall":lambda:val(e()).element_results[0].compliant,
        "required_family":lambda:family_missing(val(e(Family=""))),
        "duplicate_element":lambda:dup("DUPLICATE_ELEMENT_ID"),
        "duplicate_asset":lambda:dup("DUPLICATE_ASSET_ID"),
        "invalid_rating":lambda:"INVALID_FIRE_RATING" in codes(val(e(FireRating="999"))),
        "category_rating":lambda:"INVALID_FIRE_RATING" in codes(val(e(Category="Windows",Material="Glass",FireRating="180"))),
        # No material rule exists in this submission; any Material finding above Info would count.
        "category_material":lambda:any(v.field=="Material" and v.severity!=Severity.INFO for v in val(e(Material="Banana")).violations),
        "whitespace":lambda:family_missing(val(e(Family="   "))),
        "missing_id":lambda:len(load_csv(cf("missing_id.csv",[e(ElementID="")]))),
        "missing_category":lambda:len(load_json(jf("missing_category.json",[e(Category="")]))),
        "null_family":lambda:family_missing(val(e(Family=None))),
        "unrelated_csv":lambda:rejected(load_csv,cf("headers.csv",[{"wrong":"x"}],["wrong"]),ParseError),
        "malformed_json":bad_json,
        "mixed_json":lambda:rejected(load_json,jf("mixed.json",[row,123]),ParseError),
        "info_compliance":info,
        "configured_level":lambda:"INVALID_LEVEL" not in codes(val(e(Level="Level 1"),config=custom)),
        "invalid_level":lambda:"INVALID_LEVEL" in codes(val(e(Level="UNKNOWN LEVEL"))),
        "empty_dataset":lambda:load_json(jf("empty.json",[]))==[],
        "empty_report":empty_report,
        "category_stats":category_stats,
    }
