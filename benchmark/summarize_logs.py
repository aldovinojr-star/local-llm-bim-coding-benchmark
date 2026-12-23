"""Summarize captured Splash / oMLX completion logs, without assuming full coverage."""
import argparse
import json
import re
import statistics
from datetime import datetime
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("engine",choices=("splash","omlx"))
    p.add_argument("logfile",type=Path)
    p.add_argument("--benchmark-only",action="store_true",help="oMLX: keep requests explicitly capped at 16000/16384 (original Glimmer selection heuristic)")
    p.add_argument("--output-limit",type=int,help="Configured Splash output limit (required for accurate comparison)")
    a=p.parse_args()
    if a.engine=="splash" and not a.output_limit:p.error("Splash requires --output-limit (e.g. 16384 or 32768)")
    dates=[]
    rows=[]
    for line in a.logfile.read_text(encoding="utf-8",errors="replace").splitlines():
        if a.engine=="splash":
            if "Started · request" in line or "Done · request" in line:
                ts=re.search(r"\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\]",line)
                if ts:dates.append(datetime.fromisoformat(ts[1]))
            if "Done · request" not in line:continue
            m=re.search(r"input ([\d,]+).*?output ([\d,]+).*?([\d.]+) tok/s",line)
            if not m:continue
            i,o,rate=m.groups()
            rows.append((int(i.replace(",","")),int(o.replace(",","")),float(rate),a.output_limit))
        else:
            m=re.search(r"(\d+) tokens in ([\d.]+)s \(([\d.]+) tok/s\), prompt: (\d+), finish_reason=\w+, max_tokens=(\d+), request_max_tokens=(\w+)",line)
            if not m:continue
            o,_,rate,i,limit,req=m.groups()
            if a.benchmark_only and req not in ("16000","16384"):continue
            rows.append((int(i),int(o),float(rate),int(limit)))
    if not rows:p.error("no matching completions")
    print(json.dumps({"captured_requests":len(rows),"output_tokens":sum(r[1] for r in rows),"median_reported_tok_per_sec":statistics.median(r[2] for r in rows),"peak_reported_tok_per_sec":max(r[2] for r in rows),"max_input":max(r[0] for r in rows),"max_input_plus_output":max(r[0]+r[1] for r in rows),"max_single_output":max(r[1] for r in rows),"captured_interval_seconds":int((max(dates)-min(dates)).total_seconds()) if dates else None,"output_limit_hits":sum(r[1]>=r[3] for r in rows)},indent=2))
if __name__=="__main__":main()
