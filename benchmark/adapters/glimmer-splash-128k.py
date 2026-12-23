"""Read-only interface adapter for Glimmer 128K."""
import csv,json
from common import cli_help,csv_file,json_file,rejected

def build_cases(project,tmp):
    from bim_qa.models import Element,Severity
    from bim_qa.config import load_config
    from bim_qa.validators import validate_elements
    from bim_qa.parsers import parse_csv,parse_json,ParseError
    from bim_qa.reports import write_json_report,write_csv_report
    cfg=load_config(project/"config/rules.json")
    row=dict(ElementID="E1",Category="Walls",Family="Basic Wall",Type="Exterior",
             Level="L1",FireRating="60 min",AssetID="A1",Material="Concrete")
    def e(row_number=1,**kw):return Element(dict(row,**kw),row_number=row_number)
    def val(*items,config=cfg):return validate_elements(list(items),config)
    def codes(rr):return [v.code for v in rr.violations]
    def family_missing(rr):return any(v.code=="MISSING_REQUIRED" and v.field=="Family" for v in rr.violations)
    def jf(name,data):return json_file(tmp/name,data)
    def cf(name,data,fields=None):return csv_file(tmp/name,data,fields) if fields else csv_file(tmp/name,data)
    def dup(code):
        other=e(2,AssetID="A2") if code=="DUPLICATE_ELEMENT_ID" else e(2,ElementID="E2")
        return len({v.row_number for v in val(e(),other).violations if v.code==code})
    def bad_json():
        p=tmp/"bad.json";p.write_text("[{",encoding="utf-8")
        return rejected(parse_json,p,ParseError)
    def info():
        rr=val(e())
        return rr.compliant_elements==1 and bool(rr.violations) and all(v.severity==Severity.INFO for v in rr.violations)
    def empty_report():
        rr=val()
        j=write_json_report(rr,tmp/"empty-report.json")
        c=write_csv_report(rr,tmp/"empty-report.csv")
        with c.open() as f: cell=next(r[1] for r in csv.reader(f) if len(r)==2 and r[0]=="CompliancePercentage")
        return json.loads(j.read_text())["compliance_percentage"],cell
    custom=load_config(jf("custom.json",{"valid_levels":["Level 1"],"categories":{"Walls":{"valid_fire_ratings":["60 min"]}}}))
    def category_stats():
        rr=val(e(),e(2,ElementID="E2",AssetID="A2",Category="Doors",Material="Steel",Hardware="Handle"))
        p=write_json_report(rr,tmp/"stats.json")
        return len(json.loads(p.read_text())["category_statistics"])==2
    return {
        "cli_help":lambda:cli_help(project,"bim_qa"),
        "csv_valid":lambda:len(parse_csv(cf("valid.csv",[row]))),
        "json_valid":lambda:len(parse_json(jf("valid.json",[row]))),
        "valid_wall":lambda:val(e()).compliant_elements==1,
        "required_family":lambda:family_missing(val(e(Family=""))),
        "duplicate_element":lambda:dup("DUPLICATE_ELEMENT_ID"),
        "duplicate_asset":lambda:dup("DUPLICATE_ASSET_ID"),
        "invalid_rating":lambda:"INVALID_FIRE_RATING" in codes(val(e(FireRating="999"))),
        "category_rating":lambda:"INVALID_FIRE_RATING" in codes(val(e(Category="Windows",Material="Glass",FireRating="180 min"))),
        "category_material":lambda:"INVALID_MATERIAL" in codes(val(e(Material="Banana"))),
        "whitespace":lambda:family_missing(val(e(Family="   "))),
        "missing_id":lambda:len(parse_csv(cf("missing_id.csv",[dict(row,ElementID="")]))),
        "missing_category":lambda:len(parse_json(jf("missing_category.json",[dict(row,Category="")]))),
        "null_family":lambda:family_missing(val(*parse_json(jf("null.json",[dict(row,Family=None)])))),
        "unrelated_csv":lambda:rejected(parse_csv,cf("headers.csv",[{"wrong":"x"}],["wrong"]),ParseError),
        "malformed_json":bad_json,
        "mixed_json":lambda:rejected(parse_json,jf("mixed.json",[row,123]),ParseError),
        "info_compliance":info,
        "configured_level":lambda:"INVALID_LEVEL" not in codes(val(e(Level="Level 1"),config=custom)),
        "invalid_level":lambda:"INVALID_LEVEL" in codes(val(e(Level="UNKNOWN LEVEL"))),
        "empty_dataset":lambda:parse_json(jf("empty.json",[]))==[],
        "empty_report":empty_report,
        "category_stats":category_stats,
    }
