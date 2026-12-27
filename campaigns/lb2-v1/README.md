# LB2 v1 · Twelve subjects, ten tasks, one local model

[Interactive report](https://git.viest.in/lb2/) · [Study with results and post-mortem](https://github.com/Digitanalogik/ai-box/blob/master/docs/results/lb2-study-2026-12-24.md) · [Plan written before the run](https://github.com/Digitanalogik/ai-box/blob/benchmark-v2.0.0/docs/results/lb2-study-plan-2026-12-23.md) · [Original JSON](evidence.tar.gz) · [Manifest](manifest.json) · [Checksums](SHA256SUMS)

Eleven coding agents, one of them in two modes, worked on the same ten tasks in three rounds on 24 December 2026. All used the same local model, Qwen4-35B-A3B at the thinking level `high`, one request at a time. The series ran from the tag [`benchmark-v2.0.0`](https://github.com/Digitanalogik/ai-box/tree/benchmark-v2.0.0) of AI Box, commit `58f3477025dbfaf80fdb15ab584c0aaae3cb78f9`.

| Series | Tasks | Memory for the client | Attempts | Model calls | Solved |
|---|---|---:|---:|---:|---:|
| `lb2` | S1 to S5, S6a, S6b, S7, S8, S9 | 512 MiB | 360 | 5,755 | 316 |
| `lb2m` | S9 again | 1,024 MiB | 36 | 490 | 34 |

Every attempt counted at the first try, and none was repeated. The author of the study is a Claude model, and Claude Code is two of the subjects. Gemini 4 Neon reviewed the plan, the tasks and the study.

## Files

All CSV files use UTF-8, a header, commas and decimal points. `run_id` connects them. The [data guide](https://github.com/Digitanalogik/ai-box/blob/master/docs/results/lb2/README.md#columns) explains every column and every task.

| File | One row or file for | Count |
|---|---|---:|
| [clients.csv](clients.csv) | one client in one series, all its tasks together | 24 |
| [attempts.csv](attempts.csv) | one task run by one client | 396 |
| [checks.csv](checks.csv) | one check of one attempt | 1,872 |
| [pairwise.csv](pairwise.csv) | two clients of one series compared in solved tasks | 132 |
| [calls.csv](calls.csv) | one call to the model, in order | 6,245 |
| [memory.csv](memory.csv) | one second of one attempt: memory in use | 33,843 |
| [evidence.tar.gz](evidence.tar.gz) | the attempts and both plans, exactly as the benchmark wrote them | 398 |
| [JSON-SHA256SUMS](JSON-SHA256SUMS) | the checksum of each of these files, as [published with the study](https://github.com/Digitanalogik/ai-box/blob/master/docs/results/lb2/raw-files.txt) | 398 |

The [manifest](manifest.json) has the settings, client versions, image digests and both plans.

```python
import csv
from collections import Counter

with open("attempts.csv", encoding="utf-8") as f:
    rows = [r for r in csv.DictReader(f) if r["series"] == "lb2"]
print(Counter(r["harness"] for r in rows if r["solved"] == "1"))
```

## Before you compare

- **Never add the two series together.** They differ in memory, and `lb2m` has only one task.
- **Solved tasks do not rank the clients.** If all were equally good, chance would spread the results as widely in 38 % of cases.
- **Leave S9 out when you compare memory.** Its tests fill the container on purpose.
- **In the original JSON, `status: failed` does not mean "not solved".** It covers 14 results that were solved and then held by an alert. Use `solved` in `attempts.csv`, or `independent_tests_passed` in the JSON.
- **An empty field means "not measured",** never zero.
- **LB1 and LB2 cannot be compared.** Limits, sampling and tasks changed.

## Original measurements

The archive holds the folders `lb2` and `lb2m`, each with its `plan.json` and one JSON file for each attempt. They have more than the tables, for example the counts of the system call sensor.

| Field | Content |
|---|---|
| `run_id`, `harness`, `scenario`, `round`, `started` | Which attempt, and when. `scenario` is the task. |
| `status`, `reasons` | Result of the attempt, see above |
| `facts` | Result of every check, traps of S8, size of the change, tools used, alerts on proposed commands, exit code |
| `host` | Every model call with its tokens, cache and times, the comparison with the counters of the model service, energy and use of the graphics card |
| `memory` | Memory once a second, peaks, kills, processor time, stalls |
| `card` | Scorecard of the sandbox: sensor counts, calls as the gateway saw them, times of each phase, export decision |
| `commit`, `images`, `setup`, `reset`, `memory_limit_mib` | Source revision, image digests, limits and sampling, state of the model before the task |

The files hold counts, sizes, times and digests. There are no prompts, answers, commands or submitted files. **The code that the agents wrote was not kept.** So the data shows which check failed, but not why, and nobody can judge the solutions beyond their tests. All inputs were synthetic. The value `internal` of `data_class` comes from the benchmark and is kept as it was.

`release_gate_opened` and `runtime_verified` are false, and no result was approved by a person.

## Check and rebuild

Run this from the root of this repository. It needs only GNU coreutils and tar:

```sh
(cd campaigns/lb2-v1 && sha256sum -c SHA256SUMS)
mkdir -p build/lb2
tar -xzf campaigns/lb2-v1/evidence.tar.gz -C build/lb2
(cd build/lb2 && sha256sum --quiet -c ../../campaigns/lb2-v1/JSON-SHA256SUMS && echo "all files match")
```

The tools of AI Box then rebuild all six tables and both reports of the study. They need Python 3.11 or newer with `jsonschema`, but no model, graphics card or network:

```sh
git clone https://github.com/Digitanalogik/ai-box.git build/ai-box
git -C build/ai-box checkout --quiet b7674dc90dd6e25161fee8df98bde35f7178cd0f
python3 -B build/ai-box/tools/bench_export.py build/tables build/lb2/lb2 build/lb2/lb2m
for f in attempts calls checks clients memory pairwise; do cmp build/tables/$f.csv campaigns/lb2-v1/$f.csv; done
for s in lb2 lb2m; do python3 -B build/ai-box/tools/bench_series.py report build/lb2/$s | cmp - build/ai-box/docs/results/$s-report.json; done
```

`cmp` prints nothing when the files are identical.
