"""Execute the common audit using a submission-specific, read-only adapter.

Run independently in a disposable environment: adapters import untrusted model
output. This runner is not an operating-system security sandbox.
"""
import argparse
import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from spec import CHECKS

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("submission",choices=("qwen4","glimmer","qwen4-128k","glimmer-splash-64k","glimmer-splash-128k","custom"))
    p.add_argument("--project",type=Path,help="Path to custom or overridden project")
    p.add_argument("--adapter",type=Path,help="Python adapter defining build_cases(project, tmp)")
    p.add_argument("--json",type=Path,help="Optional result file")
    args=p.parse_args()
    defaults={"qwen4":"qwen4-original","glimmer":"glimmer-original"}
    if args.submission=="custom" and (args.project is None or args.adapter is None):
        p.error("custom requires --project and --adapter")
    project=(args.project or ROOT/"submissions"/defaults.get(args.submission,args.submission)/"project").resolve()
    adapter=(args.adapter or HERE/"adapters"/f"{args.submission}.py").resolve()
    if not project.is_dir() or not adapter.is_file():p.error("project or adapter not found")
    sys.path.insert(0,str(project))
    sys.dont_write_bytecode=True
    spec=importlib.util.spec_from_file_location("submission_adapter",adapter)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    rows=[]
    with tempfile.TemporaryDirectory(prefix="bim-audit-") as td:
        cases=module.build_cases(project,Path(td))
        if set(cases)!=set(key for key,_,_ in CHECKS):
            p.error("adapter must implement all 23 check IDs, no extras")
        for key,name,expected in CHECKS:
            try:
                actual=cases[key]()
                passed=type(actual) is type(expected) and actual==expected
            except Exception as exc:
                actual=f"{type(exc).__name__}: {exc}"
                passed=False
            rows.append({"id":key,"check":name,"expected":expected,"actual":actual,"passed":passed})
            print(f"{'PASS' if passed else 'FAIL'} | {name} | actual={actual!r}")
    passed=sum(r["passed"] for r in rows)
    result={"submission":args.submission,"checks_passed":passed,"checks_total":len(rows),"checks":rows}
    print(f"RESULT: {passed}/{len(rows)}")
    if args.json:
        args.json.parent.mkdir(parents=True,exist_ok=True)
        args.json.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    return 0 if passed==len(rows) else 1

if __name__=="__main__":raise SystemExit(main())
