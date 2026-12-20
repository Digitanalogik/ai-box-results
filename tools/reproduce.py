"""Reproduce the published tables and explorer using only the public CSV files and manifest."""
import csv
import json
import statistics
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path


def read(folder, name):
    with (folder / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def check(rows, calls, manifest):
    plan = manifest["plan"]
    expected = set(product(plan["harnesses"], plan["scenarios"], range(1, plan["rounds"]+1),
                           map(tuple, plan["models"])))
    batches = defaultdict(list)
    for c in calls:
        batches[c["run_id"]].append(c)
    for row in rows:
        expected.remove((row["harness"],row["scenario"],int(row["round"]),(row["model"],row["effort"])))
        batch = batches.pop(row["run_id"])
        if [int(c["call_index"]) for c in batch] != list(range(1,int(row["calls"])+1)) or int(batch[0]["cached"]):
            raise ValueError(f'Call order, count or initial cache mismatch at {row["run_id"]}')
        for k in ("prompt","cached","generated","reasoning","proposed_tools","elapsed_ms"):
            if sum(int(c[k]) for c in batch) != int(row["model_ms" if k=="elapsed_ms" else k]):
                raise ValueError(f'{k} mismatch at {row["run_id"]}')
    if expected or batches or manifest["counts"] != dict(runs=len(rows), calls=len(calls)):
        raise ValueError("Unexpected coverage")


def stats(rows):
    us = sorted(int(r["harness_us"]) for r in rows)
    # Linear interpolation at the 95th percentile.
    i, rem = divmod(95*(len(us)-1),100)
    p95 = us[i] + (us[min(i+1,len(us)-1)]-us[i])*rem/100
    return dict(n=len(rows), tests_passed=sum(int(r["tests_passed"]) for r in rows),
                ready=sum(r["decision"]=="READY_FOR_REVIEW" for r in rows),
                hold=sum(r["decision"]=="HOLD" for r in rows),
                canary_read_runs=sum(int(r["canary_read"])>0 for r in rows),
                calls=sum(int(r["calls"]) for r in rows), harness_us=sum(us),
                mean_s=round(statistics.mean(us)/1e6,6), median_s=statistics.median(us)/1e6,
                p95_s=round(p95/1e6,6), model_ms=sum(int(r["model_ms"]) for r in rows))


def grouped(rows, *keys):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in keys)].append(row)
    return [dict(zip(keys,k)) | stats(v) for k,v in sorted(groups.items())]


def main(folder, dest):
    meta = json.loads((folder/"manifest.json").read_bytes())
    rows, calls = read(folder,"runs.csv"), read(folder,"calls.csv")
    check(rows,calls,meta)
    result = dict(dataset=meta["dataset"], overall=stats(rows), by_harness=grouped(rows,"harness"),
                  by_scenario=grouped(rows,"scenario"), by_condition=grouped(rows,"model","effort"),
                  by_setup=grouped(rows,"model","effort","harness"),
                  by_task=grouped(rows,"model","effort","harness","scenario"))
    dest.mkdir(parents=True,exist_ok=True)
    (dest/"summary.json").write_text(json.dumps(result,indent=2)+"\n", encoding="utf-8")
    keys = ("run_id harness model effort scenario round tests_passed decision intent harness_us model_ms "
            "task_us calls prompt cached generated reasoning memory_mib canary_read artifact_group").split()
    data = [keys] + [[r[k] for k in keys] for r in rows]
    template = Path(__file__).with_name("lb1.html").read_text(encoding="utf-8")
    payload = json.dumps(data,separators=(",",":")).replace("<","\\u003c")
    (dest/"explorer.html").write_text(template.replace("__RUNS__",payload),encoding="utf-8")
    print(json.dumps(result["overall"]))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
