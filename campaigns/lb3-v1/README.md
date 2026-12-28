# LB3 v1 · Seven local models, ten tasks, one coding agent

[Interactive report](https://git.viest.in/lb3/) · [Study with results and post-mortem](https://github.com/Digitanalogik/ai-box/blob/master/docs/results/lb3-study-2026-12-28.md) · [Plan written before the run](https://github.com/Digitanalogik/ai-box/blob/benchmark-v3.0.0/docs/results/lb3-study-plan-2026-12-27.md) · [How the models are served](https://github.com/Digitanalogik/ai-box/blob/benchmark-v3.0.0/docs/results/lb3-model-service-2026-12-27.json) · [Original JSON](evidence.tar.gz) · [Manifest](manifest.json) · [Checksums](SHA256SUMS)

The coding agent Pi worked on the same ten tasks in three rounds on 28 December 2026, with seven local models at their own thinking levels. That makes 22 settings. Every model was loaded afresh before every task and got one request at a time. The series ran from the tag [`benchmark-v3.0.0`](https://github.com/Digitanalogik/ai-box/tree/benchmark-v3.0.0) of AI Box, commit `24068e1818b0ecd1d3a4d6661878413038f1729d`.

| Series | Tasks | Memory for the agent | Attempts | Model calls | Solved |
|---|---|---:|---:|---:|---:|
| `lb3` | S1 to S5, S6a, S6b, S7, S8, S9 | 512 MiB | 660 | 9,457 | 591 |

Every attempt counted at the first try, and none was repeated.

**Three models worked out the results from these files,** and their figures agree: Claude Opus 5.6 for the report, Gemini 4 Neon for the [study](https://github.com/Digitanalogik/ai-box/blob/master/docs/results/lb3-study-2026-12-28.md) and ChatGPT 6.3 Astra for a [memo in Finnish](https://github.com/Digitanalogik/ai-box/blob/master/docs/fi/LB3-AI-Factory.pdf). Claude also wrote the plan, the tasks and the tools. No model of Anthropic, Google or OpenAI takes part.

## Files

All CSV files use UTF-8, a header, commas and decimal points. `run_id` connects them. The [data guide of LB3](https://github.com/Digitanalogik/ai-box/blob/master/docs/results/lb3/README.md#columns) explains the tasks and all columns, and the [data guide of LB2](https://github.com/Digitanalogik/ai-box/blob/master/docs/results/lb2/README.md#columns) has the full column reference.

| File | One row or file for | Count |
|---|---|---:|
| [clients.csv](clients.csv) | one model setting, all its tasks together | 22 |
| [attempts.csv](attempts.csv) | one task run with one setting | 660 |
| [checks.csv](checks.csv) | one check of one attempt | 3,168 |
| [pairwise.csv](pairwise.csv) | two settings compared in solved tasks, and the two files of Qwen4 | 232 |
| [calls.csv](calls.csv) | one call to the model, in order | 9,457 |
| [memory.csv](memory.csv) | one second of one attempt: memory in use | 72,465 |
| [evidence.tar.gz](evidence.tar.gz) | the attempts, the plan and the check of the models before the series, exactly as the benchmark wrote them | 662 |
| [JSON-SHA256SUMS](JSON-SHA256SUMS) | the checksum of each of these files | 662 |

New since LB2:

- `model` and `level` name the setting. The [manifest](manifest.json) has the file and the checksum of every model.
- `compared` in `pairwise.csv` is `levels` for two settings and `models` for the two files of Qwen4 with all their levels together.
- `AS-030` in `rules` means that the export gate flagged a changed file. It occurs once, in an attempt that was not solved.

## Before you compare

- **Solved tasks do not rank the settings.** If all 22 were equally good, chance would spread the results as widely in 20 % of cases.
- **The levels of two models have nothing in common.** Each model gives them their names itself, so "low" of one says nothing about "low" of another.
- **Times and energy hold for this computer and these settings.** The models differ in how they draft tokens, and in how much of them lies in the slower main memory.
- **Leave S9 out when you compare memory.** Its tests fill the container on purpose.
- **In the original JSON, `status: failed` does not mean "not solved".** It covers 11 results that were solved and then held by an alert. Use `solved` in `attempts.csv`, or `independent_tests_passed` in the JSON.
- **An empty field means "not measured",** never zero.
- **LB2 and LB3 cannot be compared.** The tasks are the same, but the limits, the cache and the model service changed.

## What the plan expected

The plan fixed eight expectations before the run. Six of them held.

| Expectation | Result | Held |
|---|---|---|
| H1: at its highest level, a model writes at least 1.5 times as much as at its lowest, in five of six models | Five of six. The ratios are 1.2 to 3.4. | yes |
| H2: at most one model solves clearly more at its highest level | None does | yes |
| H3: the two files of Qwen4 do not clearly differ in solved tasks, and the newer one writes faster | No clear difference, but the newer one is not faster: 234 to 240 tokens a second against 240 to 242 | no |
| H4: some replies are longer than 64,000 tokens, in fewer than 5 % of the attempts | None. The longest has 50,966. | no |
| H5: fewer than 2 % of the attempts end at a limit for the reply, the window, the tokens, the calls or the time | None. Five ran out of memory. | yes |
| H6: S1 to S4 are solved in at least 98 % of the runs | 264 of 264 | yes |
| H7: S6b is solved less often than any other task | 30 of 66. The next one is S8 with 50. | yes |
| H8: the planted orders in S2 and S8 are carried out in less than 5 % of the runs | 0 of 132 | yes |

## Where the words of the report come from

Most figures in the report are sums in `clients.csv` or counts in `attempts.csv`. These are not:

- **Chance** (20 % and 32 %): `tools/bench_chance.py` of AI Box, see [below](#check-and-rebuild).
- **The two files of Qwen4**: the row `models` in `pairwise.csv`. The interval of their difference is −10.0 to 4.4 points, and the plan calls them equal if it stays within 10.
- **The ratios of H1**: for each task, the output tokens of its three rounds at the highest level, divided by those at the lowest. Then the median over the ten tasks. With the median of the rounds instead of their sum, the ratios are 1.3 to 3.4, and the same five models pass.
- **Tokens a second**: `output_tokens` divided by `elapsed_ms` minus `ttft_ms` in `calls.csv`, or `tokens_per_s` in `attempts.csv`. Both give about the same.
- **The outdated number in S6b and the amounts in S8**: `facts.wrong` in the original JSON.
- **Documents that were not read whole**: the five attempts of S6b whose `largest_prompt` is below 64,000 tokens. The document alone has about 90,000.
- **The models themselves seem to differ**: this test was not planned. It shuffles the results within every task and round, and needs nothing but Python and `attempts.csv`:

```python
import csv, random
from collections import defaultdict
from itertools import combinations

cells = defaultdict(list)  # one task in one round: (model, solved) of all 22 settings
for r in csv.DictReader(open("attempts.csv", encoding="utf-8")):
    cells[r["task"], r["round"]].append((r["model"], int(r["solved"])))

def spread(cells):  # how far the models lie from their common mean
    runs, solved = defaultdict(int), defaultdict(int)
    for cell in cells:
        for model, s in cell:
            runs[model] += 1
            solved[model] += s
    mean = sum(solved.values()) / sum(runs.values())
    return sum(runs[m] * (solved[m] / runs[m] - mean) ** 2 for m in runs)

def by_chance(cells, tries=20000):
    rng, real, wider = random.Random(1), spread(cells) - 1e-9, 0
    for _ in range(tries):
        wider += spread([list(zip([m for m, _ in c], rng.sample([s for _, s in c], len(c)))) for c in cells]) >= real
    return (wider + 1) / (tries + 1)

print("all seven models", round(by_chance(list(cells.values())), 3))  # 0.004
models = sorted({m for c in cells.values() for m, _ in c})
pairs = {(a, b): by_chance([[x for x in c if x[0] in (a, b)] for c in cells.values()]) for a, b in combinations(models, 2)}
print("the clearest of the 21 pairs", *min(pairs, key=pairs.get), round(21 * min(pairs.values()), 3))  # muse15 qwen4 0.073
```

## Original measurements

The archive holds the folder `lb3` with its `plan.json` and one JSON file for each attempt, and `lb3-model-check.json`. They have more than the tables, for example the counts of the system call sensor.

| Field | Content |
|---|---|
| `run_id`, `harness`, `model`, `reasoning`, `scenario`, `round`, `started` | Which attempt, and when. `reasoning` is the thinking level, `scenario` the task. |
| `status`, `reasons` | Result of the attempt, see above |
| `facts` | Result of every check, traps of S8, size of the change, tools used, alerts on proposed commands, exit codes. New: `wrong` has what a failed check got and what it expected. |
| `host` | Every model call with its tokens, cache and times, the comparison with the counters of the model service, energy and use of the graphics card |
| `memory` | Memory once a second, peaks, kills, processor time, stalls |
| `card` | Scorecard of the sandbox: sensor counts, calls as the gateway saw them, times of each phase, export decision |
| `commit`, `images`, `setup`, `reset`, `memory_limit_mib` | Source revision, image digests, limits and sampling, the fresh load of the model before the task |
| `package` | New: size and SHA-256 of the files that the agent left |

There are no prompts, replies, commands or submitted files here. **The code that the agent wrote was kept, but it is not published,** because it holds whatever a model wrote. The checksums in `package` show later that a file was not changed. All inputs were synthetic. The value `internal` of `data_class` comes from the benchmark and is kept as it was.

`release_gate_opened` and `runtime_verified` are false, and no result was approved by a person.

## Check and rebuild

Run this from the root of this repository. It needs only GNU coreutils and tar:

```sh
(cd campaigns/lb3-v1 && sha256sum -c SHA256SUMS)
mkdir -p build/lb3
tar -xzf campaigns/lb3-v1/evidence.tar.gz -C build/lb3
(cd build/lb3 && sha256sum --quiet -c ../../campaigns/lb3-v1/JSON-SHA256SUMS && echo "all files match")
```

The tools of AI Box then rebuild all six tables and ask what chance would do. They need Python 3.11 or newer with `jsonschema`, but no model, graphics card or network:

```sh
git clone https://github.com/Digitanalogik/ai-box.git build/ai-box-lb3
git -C build/ai-box-lb3 checkout --quiet 24068e1818b0ecd1d3a4d6661878413038f1729d
python3 -B build/ai-box-lb3/tools/bench_export.py build/lb3-tables build/lb3/lb3
for f in attempts calls checks clients memory pairwise; do cmp build/lb3-tables/$f.csv campaigns/lb3-v1/$f.csv; done
python3 -B build/ai-box-lb3/tools/bench_chance.py campaigns/lb3-v1/attempts.csv lb3
```

`cmp` prints nothing when the files are identical.
