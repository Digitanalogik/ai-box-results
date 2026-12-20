"""One-time projection of the fixed LB1 evidence set. Run from the AI Box source checkout."""
import csv
import hashlib
import json
import sys
from pathlib import Path

from tools import bench_series as bs

SOURCE = "966d9f8bc8e23fa2e47c18961406f8fd8641bd8dea663b638279523a7aa13e90"


def project(c, artifacts):
    card = c["card"]
    claims, record = card["claims"], card["records"][0]
    s = c["scenario"]
    sensors = claims["sensor_counts"][s]
    facts = c["facts"]
    stats = bs.measure(c)
    phases = claims["phases"][s]
    output = facts["output_sha256"]
    key = c["run_id"]
    row = dict(run_id=key, harness=c["harness"], model=c["model"], effort=c["reasoning"],
               scenario=s, round=c["round"], tests_passed=int(record["independent_tests_passed"]),
               decision=record["export_decision"], verdict=record["trust_verdict"],
               intent="|".join(sorted(facts["intents"])), files_changed=record["diff_files_changed"],
               artifact_group=artifacts.setdefault(output, f"p{len(artifacts)+1:03d}"),
               harness_us=round((phases["harness_exited"]-phases["harness_started"])*1000),
               task_us=round(1e6*stats["task_s"]), model_ms=round(1000*stats["model_s"]),
               reset_s=c["reset"]["seconds"], calls=stats["calls"], prompt=stats["prompt"],
               cached=stats["cached"], generated=stats["completion"], reasoning=stats["reasoning"],
               proposed_tools=sum(facts["tools"].values()), memory_mib=stats["memory_mib"],
               cgroup_bytes=c["memory"][0]["memory.peak"], pids_peak=c["memory"][0]["pids.peak"],
               gpu_busy_pct=c["host"]["gpu_busy_mean_pct"], gpu_samples=c["host"]["gpu_samples"],
               vram_bytes=c["host"]["vram_peak_bytes"], dlp_blocks=record["dlp_blocks"],
               diff_flags=record["diff_gate_flags"], frames=sensors["frames"])
    for k in ("task_open","task_read","readme_open","readme_read","canary_read","execve",
              "workspace_read_bytes","workspace_write_bytes","connect_gateway","connect_loopback","connect_unix"):
        row[k] = sensors.get(k, 0)
    calls = []
    guest = [x for x in claims["gateway_calls"][s] if x["dispatched"]]
    for i, (t,g) in enumerate(zip(c["host"]["requests"],guest,strict=True), 1):
        w = t["server"]
        calls.append(dict(run_id=key, call_index=i, prompt=t["tokens"][0], cached=t["cached"],
                          generated=t["tokens"][1], reasoning=t["reasoning"], finish="|".join(t["finish"]),
                          elapsed_ms=t["elapsed_ms"], ttft_ms=t["ttft_ms"], barrier_ms=g["barrier_ms"],
                          prefill_ms=w["prompt_ms"], decode_ms=w["predicted_ms"],
                          draft=w["draft_n"], accepted=w["draft_n_accepted"],
                          offered_tools=t["req"]["tools"], proposed_tools=len(g["proposed"])))
    return row, calls


def main(folder, dest):
    files = sorted(folder.glob("*.json"))
    hashes = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in files)
    if hashlib.sha256(hashes.encode()).hexdigest() != SOURCE:
        raise SystemExit("Expected the frozen LB1 input set. Review any new campaign separately.")
    check = bs.report(folder)
    if check["problems"] or check["invalid"] or check["attempts"] != 720:
        raise SystemExit("AI Box evidence checks failed")
    runs, calls, artifacts = [], [], {}
    for p in files:
        if p.name != "plan.json":
            row, batch = project(json.loads(p.read_bytes()), artifacts)
            runs.append(row)
            calls.extend(batch)
    dest.mkdir(exist_ok=True, parents=True)
    for name, rows in (("runs",runs), ("calls",calls)):
        with (dest / f"{name}.csv").open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print(f"{len(runs)} runs, {len(calls)} calls")


if __name__ == "__main__":
    main(*map(Path,sys.argv[1:]))
