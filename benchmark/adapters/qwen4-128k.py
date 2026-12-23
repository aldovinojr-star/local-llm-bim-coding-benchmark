"""Read-only interface adapter for Qwen4 128K."""
import csv,json,subprocess,sys
from common import csv_file,json_file,rejected

def build_cases(project,tmp):
    from bim_qa.config import RuleConfig
    from bim_qa.validator import BIMValidator
    from bim_qa.parser import BIMParser,ParseError
    from bim_qa.reporter import BIMReporter
    from bim_qa.models import Severity
    cfg_path=project/"bim_qa/rules/default_rules.json"
    cfg=json.loads(cfg_path.read_text())
    engine=BIMValidator(RuleConfig(cfg_path));parser=BIMParser()
    row=dict(ElementID="E1",Category="Wall",Family="Basic Wall",Type="Exterior",Level="1",FireRating="2-hour",AssetID="A1",Material="Concrete")
    def e(**kw):return dict(row,**kw)
    def val(*items,eng=engine):return eng.validate_elements(list(items))
    def codes(rr):return [v.rule for r in rr.element_results for v in r.violations]
    def family_missing(rr):return any(v.rule=="missing_required_field" and v.field=="Family" for r in rr.element_results for v in r.violations)
    def jf(name,data):return json_file(tmp/name,data)
    def cf(name,data,fields=None):return csv_file(tmp/name,data,fields) if fields else csv_file(tmp/name,data)
    def duplicate(rule):
        other=e(AssetID="A2") if rule=="duplicate_element_id" else e(ElementID="E2")
        return sum(any(v.rule==rule for v in r.violations) for r in val(e(),other).element_results)
    def bad_json():
        p=tmp/"bad.json";p.write_text("[{",encoding="utf-8")
        return rejected(parser.parse_json,p,ParseError)
    def info():
        c=json.loads(json.dumps(cfg));c["severity_levels"]["missing_required_field"]="Info"
        eng=BIMValidator(RuleConfig(jf("info.json",c)))
        r=val(e(Family=""),eng=eng).element_results[0]
        return r.is_compliant and bool(r.violations) and all(v.severity==Severity.INFO for v in r.violations)
    def configured_level():
        c=json.loads(json.dumps(cfg));c["valid_levels"]=["Level 1"];c["category_rules"]["Wall"]["valid_levels"]=["Level 1"]
        eng=BIMValidator(RuleConfig(jf("levels.json",c)))
        return "invalid_level" not in codes(val(e(Level="Level 1"),eng=eng))
    def empty_report():
        rr=val(); j=tmp/"empty-report.json";c=tmp/"empty-report.csv"
        reporter=BIMReporter();reporter.generate_json_report(rr,j);reporter.generate_csv_report(rr,c)
        with c.open() as f:cell=next(csv.DictReader(f),{}).get("compliance_percentage","MISSING_COLUMN_OR_ROW")
        return json.loads(j.read_text())["compliance_percentage"],cell
    def category_stats():
        rr=val(e(),e(ElementID="E2",AssetID="A2",Category="Door",FireRating="1-hour"))
        p=tmp/"stats.json";BIMReporter().generate_json_report(rr,p)
        return len(json.loads(p.read_text())["category_stats"])==2
    def cli_help():
        # Declared console-script entry point, without installing the package.
        r=subprocess.run([sys.executable,"-B","-c","from bim_qa.cli import main; raise SystemExit(main())","--help"],cwd=project,capture_output=True,timeout=30)
        return r.returncode if b"usage:" in r.stdout else -1
    return {
        "cli_help":cli_help,
        "csv_valid":lambda:len(parser.parse_csv(cf("valid.csv",[row]))),
        "json_valid":lambda:len(parser.parse_json(jf("valid.json",[row]))),
        "valid_wall":lambda:val(e()).element_results[0].is_compliant,
        "required_family":lambda:family_missing(val(e(Family=""))),
        "duplicate_element":lambda:duplicate("duplicate_element_id"),
        "duplicate_asset":lambda:duplicate("duplicate_asset_id"),
        "invalid_rating":lambda:"invalid_fire_rating" in codes(val(e(FireRating="999"))),
        "category_rating":lambda:"invalid_fire_rating" in codes(val(e(Category="Window",Material="Glass",FireRating="180"))),
        "category_material":lambda:any(v.field=="Material" for r in val(e(Material="Banana")).element_results for v in r.violations),
        "whitespace":lambda:family_missing(val(e(Family="   "))),
        "missing_id":lambda:len(parser.parse_csv(cf("missing_id.csv",[e(ElementID="")]))),
        "missing_category":lambda:len(parser.parse_json(jf("missing_category.json",[e(Category="")]))),
        "null_family":lambda:family_missing(val(*parser.parse_json(jf("null.json",[e(Family=None)])))),
        "unrelated_csv":lambda:rejected(parser.parse_csv,cf("headers.csv",[{"wrong":"x"}],["wrong"]),ParseError),
        "malformed_json":bad_json,
        "mixed_json":lambda:rejected(parser.parse_json,jf("mixed.json",[row,123]),ParseError),
        "info_compliance":info,
        "configured_level":configured_level,
        "invalid_level":lambda:"invalid_level" in codes(val(e(Level="UNKNOWN LEVEL"))),
        "empty_dataset":lambda:parser.parse_json(jf("empty.json",[]))==[],
        "empty_report":empty_report,
        "category_stats":category_stats
    }
