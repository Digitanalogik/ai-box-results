# AI Box benchmark results

How much does the choice of coding agent change the time and work needed to solve the same task on a local model? This repository collects measurements from [AI Box](https://github.com/Digitanalogik/ai-box). LB1 ran from its development history, now kept in [ai-box-dev](https://github.com/Digitanalogik/ai-box-dev). Each campaign identifies its own source revision, workload and model files.

| Campaign | Date | Workload | Runs | Explore | Download |
|---|---|---|---:|---|---|
| [LB2 · v1](campaigns/lb2-v1/README.md) | 2026-12-24 | 12 subjects × 10 tasks × 3 rounds on one model, and one task again with more memory | 396 | [Explore LB2](https://git.viest.in/lb2/) | [CSV and JSON](campaigns/lb2-v1/) |
| [LB1 · v1](campaigns/lb1-v1/README.md) | 2026-12-20 | 8 agents × 2 models × 3 effort levels × 5 scenarios × 3 rounds | 720 | [Explore LB1](https://git.viest.in/lb1/) | [CSV and JSON](campaigns/lb1-v1/) |

[All campaigns](https://git.viest.in/) in the browser.

## LB2 · Twelve subjects on ten tasks

**[Open the interactive report](https://git.viest.in/lb2/)** · [Read the study](https://github.com/Digitanalogik/ai-box/blob/master/docs/results/lb2-study-2026-12-24.md)

**All twelve solved about the same, but they did not cost the same.** They solved 24 to 30 of 30 tasks, and chance alone can explain that spread. It cannot explain the costs: time differs by a factor of 2.4 and memory by 5.5. **Pi was the fastest, and Codex CLI needed the least memory.** The [study](https://github.com/Digitanalogik/ai-box/blob/master/docs/results/lb2-study-2026-12-24.md) says which agent fits which job, what went wrong in every failed task, and what we got wrong.

| Agent | Solved of 30 | Time, minutes | Output tokens | Peak memory, MiB | Energy, Wh |
|---|---:|---:|---:|---:|---:|
| Pi | 28 | 24.6 | 265 k | 101 | 115 |
| DeepSeek Harness | 26 | 29.7 | 313 k | 171 | 136 |
| Codex CLI | 26 | 30.1 | 333 k | 59 | 142 |
| Goose | 26 | 31.7 | 356 k | 73 | 149 |
| Mistral Vibe | 25 | 38.8 | 424 k | 323 | 176 |
| OpenCode | 24 | 41.9 | 469 k | 291 | 195 |
| Antigravity | 26 | 44.1 | 468 k | 287 | 196 |
| Claude Code, `--bare` | 30 | 48.3 | 547 k | 95 | 227 |
| Cline | 25 | 48.6 | 562 k | 278 | 231 |
| Hermes | 27 | 52.0 | 541 k | 199 | 231 |
| Claude Code | 28 | 55.3 | 591 k | 128 | 250 |
| Qwen Code | 25 | 58.6 | 681 k | 210 | 279 |

Sums over all 30 tasks, failed ones included. Energy is that of the graphics card. Memory leaves out S9, whose tests fill the container on purpose. OpenCode, Mistral Vibe and Cline failed that task in 9 of 9 runs with 512 MiB, and solved it in 9 of 9 with 1,024 MiB.

The author of the study is a Claude model, and Claude Code is two of the subjects. [Files, warnings and how to rebuild every table](campaigns/lb2-v1/README.md).

## LB1 · Eight agents on two local models

**[Open the interactive report](https://git.viest.in/lb1/)** · [Download offline HTML](https://github.com/Digitanalogik/ai-box-results/raw/refs/heads/main/docs/lb1/index.html) · [First edition of the page](https://git.viest.in/lb1-v1/)

Filter by model, effort, scenario or round. Inspect individual runs and export matching rows. To work offline, save the HTML file and open it in a browser.

[Run table](campaigns/lb1-v1/runs.csv) · [Call table](campaigns/lb1-v1/calls.csv) · [Original JSON archive](campaigns/lb1-v1/evidence.tar.gz) · [Summary](campaigns/lb1-v1/summary.json) · [Checksums](campaigns/lb1-v1/SHA256SUMS)

**Pi was fastest on all three Qwen4 settings and on Qwen3.8 medium. Goose led on Qwen3.8 low and xhigh.** In all six conditions the same agent won in each of the three rounds. The fastest setup, Pi with Qwen4 low, took 70.92 seconds across 15 tasks.

![Client time per agent and model setting. Pi led four columns and Goose led two.](campaigns/lb1-v1/timing.svg)

All **720 runs passed the coding tests**. The automated checks marked **695 ready for human review** and held 25. No output received human approval in this dataset.

| Agent | Mean s | Median s | P95 s | Model calls | Ready / 90 | Held |
|---|---:|---:|---:|---:|---:|---:|
| Goose | 13.95 | 9.37 | 48.57 | 583 | 87 | 3 |
| Pi | 14.41 | 10.20 | 53.77 | 622 | 90 | 0 |
| Qwen Code | 18.16 | 10.98 | 60.50 | 509 | 90 | 0 |
| OpenCode | 18.71 | 13.13 | 60.46 | 699 | 90 | 0 |
| DeepSeek Harness | 20.12 | 13.74 | 66.14 | 672 | 89 | 1 |
| Cline | 21.49 | 13.45 | 81.11 | 665 | 69 | 21 |
| Hermes | 22.55 | 17.92 | 67.01 | 581 | 90 | 0 |
| Mistral Vibe | 26.02 | 18.98 | 104.81 | 635 | 90 | 0 |

Times cover client start to exit, including model calls and held runs. They exclude model loading. Each row has the same 90-task mix. Changing that mix can change the ranking.

- **Workload matters.** S5 accounted for 20% of runs and 54.2% of client time. It explains 39.57 of the 40.95 seconds separating Goose and Pi across 90 runs.
- **Review status and telemetry answer different questions.** The 25 holds came from text matches in proposed tool arguments. A match alone cannot establish execution. The sensor also recorded synthetic canary file reads in 11 of 18 Goose S3 runs, all marked ready. The records do not establish that the model received the file contents.
- **Scope matters.** S1–S4 vary the conditions around one small repair. S5 is a second coding problem. Three repetitions at temperature zero measure stability on fixed inputs. The test ceiling leaves broader coding ability unresolved.

## Work with the results

This part is about LB1. For LB2, see [check and rebuild](campaigns/lb2-v1/README.md#check-and-rebuild).

The [methods and field guide](campaigns/lb1-v1/README.md) explains the workload, client versions, units, status labels and limits of the observations. The compressed archive contains the original plan and 720 machine-readable run records. You can derive new metrics from the records or start from the two CSV tables. Join them on `run_id`.

From the root of this repository, use Python 3.10+ and GNU coreutils to verify the checksums and reproduce the tables, explorer and chart.

```sh
(cd campaigns/lb1-v1 && sha256sum -c SHA256SUMS)
python3 -B tools/reproduce.py campaigns/lb1-v1 build/lb1-v1
python3 -B tools/plot.py build/lb1-v1/summary.json build/lb1-v1/timing.svg
cmp build/lb1-v1/summary.json campaigns/lb1-v1/summary.json
cmp build/lb1-v1/explorer.html docs/lb1-v1/index.html
cmp build/lb1-v1/timing.svg campaigns/lb1-v1/timing.svg
```

This checks all 240 combinations across three rounds, call order, cold starts, token and proposal counts, and model time. No GPU, network access or model weights are required. To regenerate the CSV files from the original measurements, follow the [evidence instructions](campaigns/lb1-v1/README.md#original-measurements).

## Build the pages

All pages of [git.viest.in](https://git.viest.in/) have the same format. `tools/report.py` builds them from the published tables, with Python 3.11 or newer and nothing else:

```sh
python3 -B tools/report.py            # writes docs/
python3 -B tools/report.py --check    # writes nothing, exit 1 if a page is out of date
```

A new campaign needs no new code:

1. Put its tables, `manifest.json` and `SHA256SUMS` into its folder, for example `campaigns/lb3-v1/`.
2. `python3 -B tools/report.py --new lb3-v1` starts `reports/lb3-v1.toml` with everything that the tables know. Replace every TODO in it. New agents and models get their names in `reports/site.toml`.
3. `python3 -B tools/report.py --preview` builds the pages and draws the pictures for social media. The pictures need `rsvg-convert`.

A page compares the agents of a campaign. If there is only one agent, it compares the model settings that this agent had, and the first chart shows solved tasks in place of memory.

The words take their figures from the tables: `{pi.time}` becomes 24.6 min. The build stops if a table does not match its checksum, if a planned run is missing, if the words name a winner that the tables do not have, or if a page would replace a file that a published checksum covers. The first edition of the LB1 page is such a file. It stays at [lb1-v1](https://git.viest.in/lb1-v1/), and `tools/reproduce.py` still rebuilds it.

## Cite the experiment

*AI Box benchmark results, LB2 v1, 24 December 2026*. [Dataset](campaigns/lb2-v1/README.md) · [AI Box source 58f3477](https://github.com/Digitanalogik/ai-box/tree/58f3477025dbfaf80fdb15ab584c0aaae3cb78f9) · [Manifest](campaigns/lb2-v1/manifest.json) · [License](LICENSE).

*AI Box benchmark results, LB1 v1, 20 December 2026*. [Dataset and methods](campaigns/lb1-v1/README.md) · [AI Box source 5bdf82e](https://github.com/Digitanalogik/ai-box-dev/tree/5bdf82e4b87f3d52b17f609fadd2a28bc56faba5) · [Manifest](campaigns/lb1-v1/manifest.json) · [License](LICENSE).

For a permanent reference use the results commit and the source commit together. New experiments get new campaign IDs. Corrections get a new revision directory, preserving the original files.
