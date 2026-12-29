"""Build the pages of git.viest.in from the published tables.

  python3 -B tools/report.py               # write every page to docs/
  python3 -B tools/report.py --check       # write nothing, exit 1 if a page is out of date
  python3 -B tools/report.py --preview     # also draw the pictures for social media (needs rsvg-convert)
  python3 -B tools/report.py --new lb4-v1  # start reports/lb4-v1.toml, the words for a new campaign

A campaign is a folder in campaigns/ with its tables, and a file in reports/ with the words for its page. Tasks, agents,
models, rounds and all figures come from the tables, so a new campaign needs new words and no new code. The look of the
pages is in tools/report/. reports/pictures.toml has the words for the infographic in docs/pictures/. Needs Python 3.11 or
newer and nothing else.
"""
from __future__ import annotations

import argparse, base64, csv, hashlib, html, io, json, math, os, random, re, shutil, statistics, subprocess, sys, tempfile, tomllib
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
LOOK = Path(__file__).resolve().parent / "report"
LEVELS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")
RESULTS = dict(solved="Solved", held="Solved, but held", failed="Not solved", stopped="Stopped by a limit")
LATE = {"time limit", "context window full"}  # after these limits the tests still run, so AI Box calls the run "failed"

# A page compares agents. If a campaign has only one agent, it compares the model settings that this agent had. Memory says
# little about a model, so the map then has the solved tasks in its place.
MAP = dict(agent=("memory", "Time and memory together", "further down is leaner"),
           model=("solved", "Time and solved tasks together", "further up solves more. Point at a dot to see its name"))

# What the page knows about a run, and in this order it goes to the script
FIELDS = ("id series agent task setting round result time model calls tools prompt cached output thinking memory first "
          "programs threads cpu energy missed alert").split()
WORDS = ("agent", "task", "missed", "alert")  # the fields that are text in the tables

# manifest.json gives the number of its table format in "schema". A format says which table has the runs, what our fields
# are called there, how many seconds the units of "time" and "model" are, and the same for the table of the model calls.
FORMATS = {
    1: dict(runs="runs.csv", memory_log=None, units=(1e-6, 1e-3), call=("prompt", "generated", "elapsed_ms", "ttft_ms"),
            fields=dict(agent="harness", task="scenario", time="harness_us", model="model_ms", calls="calls",
                        tools="proposed_tools", prompt="prompt", cached="cached", output="generated", thinking="reasoning",
                        memory="memory_mib", programs="execve", threads="pids_peak", alert="intent")),
    2: dict(runs="attempts.csv", memory_log="memory.csv", units=(1, 1),
            call=("prompt_tokens", "output_tokens", "elapsed_ms", "ttft_ms"),
            fields=dict(agent="harness", task="task", time="harness_s", model="model_s", calls="calls", tools="tool_calls",
                        prompt="prompt", cached="cached", output="completion", thinking="reasoning", memory="memory_mib",
                        programs="programs", threads="threads_peak", cpu="cpu_s", energy="gpu_wh", missed="missed_checks",
                        alert="rules")),
}


class Problem(Exception):
    """Something in the tables or in the words that a person has to look at."""


# --- Figures as text. tools/report/page.js has the same functions, so nothing changes when the script takes over. ---

def fix(value, digits=0):
    return f"{math.floor(value * 10 ** digits + 0.5) / 10 ** digits:,.{digits}f}"


def seconds(value, like=None):  # "like" is the largest value of a column, so that a column has one unit
    like = value if like is None else like
    return f"{fix(value / 60, 1)} min" if like >= 120 else f"{fix(value, 0 if like >= 9.95 else 1)} s"


def tokens(value, like=None):
    like = value if like is None else like
    return f"{fix(value / 1e6, 1 if like >= 1e7 else 2)} M" if like >= 1e6 else f"{fix(value / 1e3)} k" if like >= 1e4 else fix(value)


def count(value, like=None):
    return fix(value)


def mebibytes(value, like=None):
    return f"{fix(value)} MiB"


def watt_hours(value, like=None):
    return f"{fix(value, 0 if (value if like is None else like) >= 10 else 1)} Wh"


COSTS = [("time", "Time", seconds), ("output", "Output tokens", tokens), ("calls", "Model calls", count),
         ("memory", "Peak memory", mebibytes), ("energy", "Energy", watt_hours)]


# --- Read the tables and check them ---

def published(folder):
    """{file name: its checksum} as published with the campaign."""
    lines = (folder / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    return {name: digest for digest, name in (line.split(maxsplit=1) for line in lines if line.strip())}


def load(folder, site):
    """A campaign from its tables. They have to match their checksums, the plan and each other."""
    known = published(folder)

    def read(name):
        data = (folder / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != known.get(name):
            raise Problem(f"{folder.name}/{name} does not match its published checksum")
        return data.decode("utf-8")

    def table(name):
        return csv.DictReader(io.StringIO(read(name)))

    manifest = json.loads(read("manifest.json"))
    if manifest["schema"] not in FORMATS:
        raise Problem(f"{folder.name}: FORMATS does not know the table format {manifest['schema']} of manifest.json")
    form = FORMATS[manifest["schema"]]
    plans = manifest.get("plans") or {manifest["plan"]["series"]: manifest["plan"]}
    settings = list(dict.fromkeys(tuple(setting) for plan in plans.values() for setting in plan["models"]))
    models = list(dict.fromkeys(model for model, _ in settings))
    settings.sort(key=lambda s: (models.index(s[0]), LEVELS.index(s[1]) if s[1] in LEVELS else len(LEVELS), s[1]))
    runs = [read_run(row, form, plans) for row in table(form["runs"])]

    want = Counter((name, *cell) for name, plan in plans.items() for cell in product(
        plan["harnesses"], plan["scenarios"], map(tuple, plan["models"]), range(1, plan["rounds"] + 1)))
    have = Counter(tuple(run[key] for key in ("series", "agent", "task", "setting", "round")) for run in runs)
    if want != have:
        raise Problem(f"{folder.name}: {(want - have).total()} planned runs are missing, {(have - want).total()} are not planned")

    by_id = {run["id"]: run for run in runs}
    for row in table("calls.csv"):
        by_id[row["run_id"]]["each"].append(tuple(float(row[name]) if row[name] else None for name in form["call"]))
    for run in runs:
        added = len(run["each"]), sum(call[0] for call in run["each"]), sum(call[1] for call in run["each"])
        if added != (run["calls"], run["prompt"], run["output"]):
            raise Problem(f"{run['id']}: its model calls do not add up to its figures")
        run["first"] = statistics.median([call[3] for call in run["each"] if call[3] is not None] or [0]) or None
    if form["memory_log"]:
        for row in table(form["memory_log"]):
            by_id[row["run_id"]]["timeline"].append(int(float(row["memory_mib"])))
    who, rows = "agent", {name: plan["harnesses"] for name, plan in plans.items()}
    names = {agent: site["agents"].get(agent, agent) for agents in rows.values() for agent in agents}
    if len(names) == 1 and len(settings) > 1:  # from here on, a model setting is what is called an agent
        who, names = "model", {"-".join(s): f"{site['models'].get(s[0], s[0])} {s[1]}" for s in settings}
        rows = {name: ["-".join(s) for s in settings if list(s) in plan["models"]] for name, plan in plans.items()}
        for run in runs:
            run["agent"] = "-".join(run["setting"])
    limits = manifest.get("memory_limit_mib") or {}
    return SimpleNamespace(manifest=manifest, plans=plans, settings=settings, models=models, runs=runs, who=who, rows=rows, names=names,
                           mixed=who == "agent" and len(settings) > 1,  # does a cell of the big table have several model settings?
                           limits={name: limits.get(name, manifest.get("memory_mib")) for name in plans})


def read_run(row, form, plans):
    """One line of the table in our words. An empty field means "not measured", which is not zero."""
    run = dict.fromkeys(FIELDS)
    for ours, theirs in form["fields"].items():
        run[ours] = row[theirs] if ours in WORDS else None if row[theirs] == "" else float(row[theirs])
    run.update(id=row["run_id"], series=row.get("series") or row["run_id"].split("-")[0], round=int(row["round"]),
               each=[], timeline=[])
    run["time"], run["model"] = (round(run[key] * unit, 3) for key, unit in zip(("time", "model"), form["units"]))
    # A run is called SERIES-rROUND-AGENT-TASK-MODEL-LEVEL, and one letter for the attempt
    models = plans[run["series"]]["models"]
    run["setting"] = next((tuple(m) for m in models if row["run_id"][:-1].endswith(f"-{m[0]}-{m[1]}")), None)
    if "status" in row:
        limit = row["status"] == "limit" or LATE & set(row["reasons"].split("; "))
        run["result"] = "stopped" if limit else "failed" if row["solved"] == "0" else "held" if row["clean"] == "0" else "solved"
    else:
        run["result"] = "failed" if row["tests_passed"] == "0" else "held" if row["decision"] == "HOLD" else "solved"
    return run


# --- Figures ---

def is_solved(run):
    return run["result"] in ("solved", "held")


def total(runs, leave_out=()):
    """The figures of one agent. The tasks in leave_out do not count for its memory, unless there are no others."""
    usual = [run for run in runs if run["task"] not in leave_out] or runs

    def add(key):
        values = [run[key] for run in runs]
        return None if None in values else sum(values)

    return SimpleNamespace(runs=len(runs), solved=sum(map(is_solved, runs)), held=sum(run["result"] == "held" for run in runs),
                           memory=max(run["memory"] for run in usual),
                           **{key: add(key) for key in ("time", "model", "output", "calls", "prompt", "energy")})


def ratios(runs):
    """{agent: (time compared with the fastest agent, low, high)}, and the fastest agent.

    This is the average ratio per task, so every task counts the same, and its 95 % interval over the tasks. With one
    model setting it is the calculation of tools/bench_chance.py in AI Box, with the same random numbers.
    """
    spent = defaultdict(float)
    for run in runs:
        spent[run["agent"], run["task"], run["setting"]] += run["time"]
    agents, tasks, settings = (sorted({key[n] for key in spent}) for n in range(3))
    logs = {a: [statistics.fmean(math.log(spent[a, task, s]) for s in settings if (a, task, s) in spent) for task in tasks] for a in agents}
    base, out = min(agents, key=lambda agent: statistics.fmean(logs[agent])), {}
    for agent in agents:
        ratio, rng = [mine - fastest for mine, fastest in zip(logs[agent], logs[base])], random.Random(1)
        draws = sorted(statistics.fmean(rng.choices(ratio, k=len(ratio))) for _ in range(10_000))
        out[agent] = tuple(math.exp(value) for value in (statistics.fmean(ratio), draws[250], draws[9749]))
    return out, base


def front(agents, who):
    """The agents that no other one beats in both figures of the map."""
    place = {agent: (t.time, t.memory if MAP[who][0] == "memory" else -t.solved) for agent, t in agents.items()}
    return [agent for agent, x in place.items() if not any(y[0] <= x[0] and y[1] <= x[1] and y != x for y in place.values())]


# --- Words ---

class Names(dict):
    def __missing__(self, key):
        raise Problem(f"the text uses {{{key}}}, but no agent, task, series or figure has this name")


def facts(data, words):
    """What {name.figure} can stand for in the words of a campaign. All figures are those of its main series."""
    plan, skip, out = data.plans[words["main"]], words.get("memory_without", ()), Names()
    main = [run for run in data.runs if run["series"] == words["main"]]

    def show(t, **more):
        text = {key: how(getattr(t, key)) for key, _, how in COSTS if getattr(t, key) is not None}
        return SimpleNamespace(runs=count(t.runs), solved=count(t.solved), held=count(t.held),
                               failed=count(t.runs - t.solved), prompt=tokens(t.prompt), **text, **more)

    everything, (ratio, base) = total(main, skip), ratios(main)
    agents = {agent: total([run for run in main if run["agent"] == agent], skip) for agent in data.rows[words["main"]]}
    for agent, t in agents.items():
        middle, low, high = (fix(value, 2) for value in ratio[agent])
        out[agent] = show(t, name=data.names[agent], ratio=middle, range=f"{low} to {high}")
    for task in plan["scenarios"]:
        t = total([run for run in main if run["task"] == task])
        out[task] = show(t, share=f"{fix(100 * t.time / everything.time)} %")
    for series in data.plans:
        out[series] = show(total([run for run in data.runs if run["series"] == series], skip))

    how = dict({key: write for key, _, write in COSTS}, solved=count, prompt=tokens)
    column = {key: [getattr(t, key) for t in agents.values()] for key in how}
    column = {key: values for key, values in column.items() if None not in values}
    out["least"] = SimpleNamespace(**{key: how[key](min(values)) for key, values in column.items()})
    out["most"] = SimpleNamespace(**{key: how[key](max(values)) for key, values in column.items()})
    out["spread"] = SimpleNamespace(**{key: fix(max(values) / min(values), 1) for key, values in column.items() if min(values)})
    out.update({key: getattr(out[words["main"]], key) for key in ("runs", "solved", "held", "failed", "calls")})
    out.update(all_runs=count(len(data.runs)), all_calls=count(sum(run["calls"] for run in data.runs)))
    return out, agents, ratio, base


def check_claims(data, words, agents):
    """The words say who is best. The build stops if the tables say something else."""
    claims, page = words.get("claims", {}), words["page"]
    if unknown := set(claims) - {"lowest", "highest", "best_in_both", "solved"}:
        raise Problem(f"{page}: unknown claim {', '.join(sorted(unknown))}")
    for kind, pick in (("lowest", min), ("highest", max)):
        for claim in claims.get(kind, ()):
            agent, figure = claim.rsplit(".", 1)
            values = {name: getattr(t, figure) for name, t in agents.items()}
            if values[agent] != pick(values.values()):
                raise Problem(f"{page}: {claim} is not the {kind}, that is {pick(values, key=values.get)}")
    if "best_in_both" in claims and sorted(claims["best_in_both"]) != (real := sorted(front(agents, data.who))):
        raise Problem(f"{page}: best in both time and {MAP[data.who][0]} are {', '.join(real)}")
    for claim in claims.get("solved", ()):  # "AGENT TASK 2 of 3", or a series in place of the task
        agent, place, solved, _, number = claim.split()
        mine = [run for run in data.runs if run["agent"] == agent
                and (run["series"] == place or run["task"] == place and run["series"] == words["main"])]
        if (real := (sum(map(is_solved, mine)), len(mine))) != (int(solved), int(number)):
            raise Problem(f"{page}: the tables do not say {claim}, but {real[0]} of {real[1]}")


esc = html.escape


def rich(text, names=None):
    """Words for a page: figures filled in, **bold**, `code` and [links](https://...)."""
    if names is not None:
        try:
            text = text.format_map(names)
        except AttributeError as missing:
            raise Problem(f"there is no figure {missing.name!r}, but the text uses it: {' '.join(text.split())}") from None
    text = esc(" ".join(text.split()), quote=False)
    text = re.sub(r"(?<=\d) (?=(?:s|min|MiB|KB|Wh|k|M|%)(?!\w))", "\u00a0", text)  # no line break between a figure and its unit
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', text)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text))


def plain(text, names=None):
    return html.unescape(re.sub(r"<[^>]+>", "", rich(text, names))).replace("\u00a0", " ")


def tag(name, inside="", **attributes):
    """An element. Its inside is HTML already, its attributes are text."""
    listed = "".join(f' {key.strip("_").replace("_", "-")}="{esc(str(value))}"'
                     for key, value in attributes.items() if value is not None)
    return f"<{name}{listed}>{inside}</{name}>"


# --- Parts of a page. They all work without the script. ---

def in_order(data, words):
    """The runs in the order of their boxes. The agents that solved the most are on top, and the faster one comes first."""
    main = words["main"]
    series = [main, *(name for name in data.plans if name != main)]
    totals = {agent: total([run for run in data.runs if run["series"] == main and run["agent"] == agent])
              for agent in data.rows[main]}
    agents = sorted(totals, key=lambda agent: (-totals[agent].solved, totals[agent].time))
    place = {(name, task): (n, m) for n, name in enumerate(series) for m, task in enumerate(data.plans[name]["scenarios"])}
    return agents, series, sorted(data.runs, key=lambda run: (
        agents.index(run["agent"]), place[run["series"], run["task"]], data.settings.index(run["setting"]), run["round"]))


def boxes(runs):
    """One box for each run. With several model settings, a setting is a column and a round a row, with a gap between models."""
    blocks = defaultdict(str)
    for run in runs:
        blocks[run["setting"][0]] += "<i></i>" if run["result"] == "solved" else tag("i", class_=run["result"])
    rows = len({run["round"] for run in runs}) if len({run["setting"] for run in runs}) > 1 else 1
    return tag("span", "".join(tag("span", block) for block in blocks.values()), class_="boxes", style=f"--r:{rows}",
               role="img", aria_label=f"{sum(map(is_solved, runs))} of {len(runs)} solved")


def wall(data, words, agents, series, runs):
    """All runs on one screen: a row for each agent, a column for each task, and further series behind the sum."""
    main, cells = series[0], defaultdict(list)
    for run in runs:
        cells[run["agent"], run["series"], run["task"]].append(run)
    columns = [(name, task) for name in series for task in data.plans[name]["scenarios"]]
    own = len(data.plans[main]["scenarios"])
    starts = {(main, group["tasks"][0]) for group in words.get("groups", ())}
    starts |= {(name, data.plans[name]["scenarios"][0]) for name in series}

    def line(first, cell, middle, kind="td", **more):
        parts = []
        for column in columns:
            look = ["apart"] * (column in starts and column != columns[0]) + ["other"] * (column[0] != main)
            parts.append(tag(kind, cell(column), class_=" ".join(look) or None, **more))
        return tag("tr", first + "".join(parts[:own]) + middle + "".join(parts[own:]))

    def title(column):
        name, task = column
        about = words["tasks"][task]["name"] if name == main else words["series"][name]["short"]
        return f"{tag('b', esc(task))} {tag('span', esc(about))}"

    def score(those):
        return tag("td", f"<b>{sum(map(is_solved, those))}</b> of {len(those)}", class_="sum")

    down = {column: [run for agent in agents for run in cells[agent, *column]] for column in columns}
    head, body = line("<td></td>", title, tag("th", "Solved", scope="col", class_="sum"), "th", scope="col"), ""
    for agent in agents:
        body += line(tag("th", esc(data.names[agent]), scope="row"), lambda column: boxes(cells[agent, *column]),
                     score([run for run in runs if run["agent"] == agent and run["series"] == main]))
    sizes = {len(those) for those in down.values()}
    foot = line(tag("th", f"Solved, of {max(sizes)}" if len(sizes) == 1 else "Solved", scope="row"),
                lambda column: str(sum(map(is_solved, down[column]))), score([run for run in runs if run["series"] == main]))
    return tag("table", tag("thead", head) + tag("tbody", body) + tag("tfoot", foot), style=f"--cols:{len(columns)}",
               class_="wall dense" if data.mixed else "wall")


def legend(runs, words):
    seen = [key for key in RESULTS if any(run["result"] == key for run in runs)]
    return "".join(tag("li", tag("i", class_=key) + esc(words.get("results", {}).get(key, RESULTS[key]))) for key in seen)


def hint(data, site):
    names = [f"{site['models'].get(model, model)} {level}" for model, level in data.settings]
    block = f" In a block, each column is a model setting ({', '.join(names)}) and each row a round."
    return "Each box is one run." + block * data.mixed


def board(agents, data):
    """The big table of the main series. The script writes the same one again for a choice of runs."""
    costs = [cost for cost in COSTS if all(getattr(t, cost[0]) is not None for t in agents.values())]
    values = {key: [getattr(t, key) for t in agents.values()] for key, *_ in costs}
    rows = ""
    for agent, t in sorted(agents.items(), key=lambda item: item[1].time):
        held = f" <small>{t.held} held</small>" if t.held else ""
        cells = tag("td", f"<span><b>{t.solved}</b> of {t.runs}{held}</span>", data_k="solved")
        for key, _, how in costs:
            value, top = getattr(t, key), max(values[key])
            own = tag("u", style=f"width:{fix(100 * (t.time - t.model) / t.time, 1)}%") if key == "time" else ""
            bar = tag("i", own, class_="bar", style=f"width:{fix(100 * value / top, 1)}%")
            cells += tag("td", tag("span", how(value, top)) + bar, data_k=key, class_="best" if value == min(values[key]) else None)
        rows += tag("tr", tag("th", esc(data.names[agent]), scope="row") + cells)
    heads = "".join(tag("th", tag("button", name, type="button", data_sort=key), scope="col", data_k=key)
                    for key, name in [("solved", "Solved"), *((key, name) for key, name, _ in costs)])
    table = tag("thead", tag("tr", tag("th", data.who.capitalize(), scope="col") + heads)) + tag("tbody", rows)
    return table, [key for key, *_ in costs]


def failures(data, main):
    """Every way in which runs were not solved: {(series, task, failed checks): runs}. Being stopped is one way."""
    out, series = defaultdict(list), [main, *(name for name in data.plans if name != main)]
    for run in data.runs:
        if not is_solved(run):
            out[run["series"], run["task"], "stopped" if run["result"] == "stopped" else run["missed"]].append(run)
    return dict(sorted(out.items(), key=lambda item: (
        series.index(item[0][0]), data.plans[item[0][0]]["scenarios"].index(item[0][1]), -len(item[1]))))


def problems(data, words):
    """What went wrong, from the tables, with the words for it if there are any."""
    def way(series, task, missed):
        return series, task, frozenset(missed.split())

    def line(series, tasks, text, runs):
        who = Counter(data.names[run["agent"]] for run in runs).most_common()
        place = esc(", ".join(tasks))
        if series != words["main"]:
            place += " " + tag("small", esc(words["series"][series]["short"]))
        return tag("tr", tag("th", place, scope="row") + tag("td", rich(text))
                   + tag("td", len(runs), data_unit=f" run{'s' * (len(runs) > 1)}:")
                   + tag("td", esc(", ".join(f"{name} {n}" if n > 1 else name for name, n in who))))

    def table(title, rows):
        heads = "".join(tag("th", text, scope="col") for text in ("Task", title, "Runs", f"{data.who.capitalize()}s"))
        return tag("table", tag("thead", tag("tr", heads)) + tag("tbody", rows), class_="plain") if rows else ""

    known = {way(p.get("series", words["main"]), p["task"], p["missed"]): p["text"] for p in words.get("problems", ())}
    lost, held, bad, alerts = failures(data, words["main"]), defaultdict(list), "", ""
    if unused := set(known) - {way(*key) for key in lost}:
        raise Problem(f"{words['page']}: no run has the problem {sorted((s, t, *sorted(checks)) for s, t, checks in unused)}")
    for (series, task, missed), runs in lost.items():
        text = "Stopped by a limit" if missed == "stopped" else f"Checks that failed: {', '.join(missed.split())}"
        bad += line(series, [task], known.get(way(series, task, missed), text), runs)
    for run in data.runs:
        if run["result"] == "held":
            held[run["series"], run["alert"]].append(run)
    for (series, alert), runs in sorted(held.items(), key=lambda item: (item[0][0] != words["main"], -len(item[1]))):
        tasks = sorted({run["task"] for run in runs}, key=data.plans[series]["scenarios"].index)
        alerts += line(series, tasks, words.get("alerts", {}).get(alert, f"Alert {alert}"), runs)
    return table("What was wrong", bad) + table("Solved, but held because", alerts)


def payload(data, words, site, agents, series, runs, ratio, base, costs):
    """Everything that the script needs. Names are numbers in the runs, which keeps the page small."""
    tasks = list(dict.fromkeys(task for name in series for task in data.plans[name]["scenarios"]))
    index = dict(series=series, agent=agents, task=tasks, setting=data.settings, result=list(RESULTS))

    def field(name, value):
        if name in index:
            return index[name].index(value)
        return value if type(value) is not float else round(value, 3) if value % 1 else int(value)

    skip, own = words.get("memory_without", []), data.plans[words["main"]]["scenarios"]
    groups = [dict(name=f"All {len(own)} tasks", tasks=[])]
    for group in words.get("groups", ()):
        if len(group["tasks"]) > 1:
            groups.append(dict(name=f"{group['name']}, {group['tasks'][0]} to {group['tasks'][-1]}", tasks=group["tasks"]))
    if skip:
        groups.append(dict(name=f"All without {' and '.join(skip)}", tasks=[task for task in own if task not in skip]))
    content = dict(
        campaign=words["campaign"], who=data.who, fields=FIELDS, runs=[[field(name, run[name]) for name in FIELDS] for run in runs],
        calls=[[int(value) for call in run["each"] for value in call[:3]] for run in runs],
        timeline=[run["timeline"] for run in runs] if any(run["timeline"] for run in runs) else None,
        agents=[[agent, data.names[agent]] for agent in agents],
        tasks=[[task, words["tasks"][task]["name"]] for task in tasks], groups=groups, skip=skip,
        series=[[name, words["series"][name]["name"], data.limits[name]] for name in series],
        settings=[[model, level, f"{site['models'].get(model, model)} {level}"] for model, level in data.settings],
        models=[[model, site["models"].get(model, model)] for model in data.models],
        results=list((RESULTS | words.get("results", {})).items()), costs=costs, by=words.get("grid", "tasks"),
        base=base, ratio={agent: [round(value, 4) for value in values] for agent, values in ratio.items()})
    return as_script(content, separators=(",", ":"))


def as_script(content, **more):
    """JSON that can stand inside a script element."""
    return json.dumps(content, ensure_ascii=False, **more).replace("<", "\\u003c")


# --- Whole pages ---

def fill(template, **parts):
    """Put the parts into a template. A part that is missing or left over stops the build."""
    text = (LOOK / template).read_text(encoding="utf-8")
    if (wanted := set(re.findall(r"\{\{(\w+)\}\}", text))) != set(parts):
        raise Problem(f"{template} and tools/report.py do not agree about {', '.join(sorted(wanted ^ set(parts)))}")
    return re.sub(r"\{\{(\w+)\}\}", lambda match: parts[match[1]], text)


def style():
    font = base64.b64encode((LOOK / "familjen-grotesk.woff2").read_bytes()).decode("ascii")
    return (LOOK / "style.css").read_text(encoding="utf-8").replace("familjen-grotesk.woff2", f"data:font/woff2;base64,{font}")


def head(site, title, about, address, date=None, picture=None, dataset=None):
    """What search engines and social media read."""
    names = {"description": about, "author": site["author"], "theme-color": "#102e36",
             "twitter:card": "summary_large_image" if picture else None}
    social = {"og:type": "article" if date else "website", "og:site_name": site["title"], "og:url": address, "og:title": title,
              "og:description": about, "article:published_time": date, "og:image": picture, "og:image:alt": picture and title}
    out = [tag("title", esc(title)), f'<link rel="canonical" href="{esc(address)}">']
    for kind, tags in (("name", names), ("property", social)):
        out += [f'<meta {kind}="{name}" content="{esc(value)}">' for name, value in tags.items() if value]
    if dataset:
        person = {"@type": "Person", "name": site["author"], "url": site["author_link"]}
        content = {"@context": "https://schema.org", "@type": "Report", "headline": title, "description": about, "url": address,
                   "datePublished": date, "inLanguage": "en", "author": person, "isBasedOn": {"@type": "Dataset", **dataset}}
        out.append(tag("script", as_script(content), type="application/ld+json"))
    return "\n".join(out)


def long_date(date):
    return f"{date.day} {date:%B %Y}"


def links(entries):
    return "".join(tag("a", esc(entry["text"]), href=entry["url"]) for entry in entries)


def report(words, site, everyone):
    """The page of one campaign, and what the start page and the picture need to know about it."""
    data = load(ROOT / "campaigns" / words["campaign"], site)
    names, totals, ratio, base = facts(data, words)
    check_claims(data, words, totals)
    agents, series, runs = in_order(data, words)
    table, costs = board(totals, data)
    title, about, address = plain(words["title"], names), plain(words["summary"], names), f"{site['address']}{words['page']}/"
    picture = address + "preview.png" if (ROOT / "docs" / words["page"] / "preview.png").exists() else None
    source = f"{site['repository']}/tree/main/campaigns/{words['campaign']}"
    dataset = dict(name=f"{site['title']}, {words['campaign']}", url=source, license=site["license"],
                   description=f"{names['all_runs']} runs and {names['all_calls']} model calls")
    versions = [f"{site['agents'].get(agent, agent)} {version}" for agent, version in data.manifest["client_versions"].items()]
    _, together, upwards = MAP[data.who]
    leads = {name: "" for name in ("lead_needs", "lead_map", "lead_ratio", "lead_grid", "lead_problems")}
    for name, text in words.get("leads", {}).items():
        leads[f"lead_{name}"] = tag("p", rich(text, names), class_="lead")
    tasks = [tag("th", esc(task), scope="row") + tag("td", esc(entry["name"])) + tag("td", rich(entry["asks"], names))
             for task, entry in words["tasks"].items()]
    page = fill(
        "page.html", home=esc(site["title"]), title=rich(words["title"], names), summary=rich(words["summary"], names), **leads,
        head=head(site, title, about, address, str(words["date"]), picture, dataset),
        style=style(), code=(LOOK / "page.js").read_text(encoding="utf-8"),
        data=payload(data, words, site, agents, series, runs, ratio, base, costs),
        menu="".join(tag("a", esc(other["name"]), href=f"../{other['page']}/index.html",
                         aria_current="page" if other is words else None) for other in everyone),
        links=links(words.get("links", ())), wall=wall(data, words, agents, series, runs),
        legend=legend(runs, words), hint=esc(hint(data, site)), board=table, problems=problems(data, words),
        who=data.who, together=together, upwards=upwards,
        answers="".join(tag("dt", rich(entry["question"], names)) + tag("dd", rich(entry["answer"], names))
                        for entry in words["answers"]),
        tasks="".join(tag("tr", cells) for cells in tasks),
        setup="".join(tag("dt", esc(entry["name"])) + tag("dd", rich(entry["text"], names))
                      for entry in [*words.get("setup", ()), dict(name="Agent" + "s" * (len(versions) > 1), text=", ".join(versions))]),
        notes="".join(tag("li", tag("b", rich(note["title"], names)) + " " + rich(note["text"], names))
                      for note in words.get("notes", ())),
        files=links([dict(text=words["campaign"], url=source)]),
        version=links([dict(text=data.manifest["source_tag"], url=words["source"])]),
        commit=esc(data.manifest["source_commit"][:7]), repository=esc(site["repository"]), date=long_date(words["date"]),
        author=links([dict(text=site["author"], url=site["author_link"])]))
    return SimpleNamespace(words=words, page=page, names=names, agents=agents, plan=data.plans[words["main"]],
                           settings=data.settings, mixed=data.mixed, runs=[run for run in runs if run["series"] == words["main"]])


def start(reports, site):
    """The start page: every campaign with its boxes."""
    cards = ""
    for r in reports:
        address = f"{r.words['page']}/index.html"
        text = tag("p", f"{esc(r.words['name'])}, {long_date(r.words['date'])}", class_="when")
        text += tag("h2", tag("a", rich(r.words["title"], r.names), href=address)) + tag("p", rich(r.words["summary"], r.names))
        text += tag("p", links([dict(text="Open the report", url=address), *r.words.get("links", ())]), class_="links")
        picture = tag("a", small_wall(r, 440, 300), class_="thumb", href=address, aria_hidden="true", tabindex="-1")
        cards += tag("article", tag("div", text) + picture)
    return fill(
        "index.html", home=esc(site["title"]), headline=esc(site["headline"]), intro=rich(site["intro"]), cards=cards,
        head=head(site, f"{site['title']}: {site['headline']}", plain(site["intro"]), site["address"]), style=style(),
        links=links([dict(text="In pictures", url="pictures/index.html"), dict(text="Results repository", url=site["repository"]),
                     dict(text="AI Box source", url=site["source"])]),
        note=rich(site["note"]), author=links([dict(text=site["author"], url=site["author_link"])]))


def pictures(words, site, everyone):
    """The page of the infographic. Its pictures are made elsewhere and lie in docs/pictures/."""
    figures = []
    for number, entry in enumerate(words["pictures"]):
        for name in (f"{entry['file']}.webp", f"{entry['file']}-small.webp"):
            if not (ROOT / "docs" / "pictures" / name).exists():
                raise Problem(f"docs/pictures/{name} is missing")
        small, large, later = f"{entry['file']}-small.webp", f"{entry['file']}.webp", ' loading="lazy"' if number > 2 else ""
        image = (f'<img src="{esc(small)}" srcset="{esc(small)} 1120w, {esc(large)} 2048w" width="1120" height="840" '
                 f'sizes="(min-width: 1276px) 600px, (min-width: 860px) 48vw, 94vw" alt="{esc(entry["alt"])}"{later}>')
        link = f'<a href="{esc(large)}" data-title="{esc(entry["title"])}">{image}</a>'
        caption = tag("figcaption", tag("h2", esc(entry["title"])) + tag("p", rich(entry["text"])))
        figures.append(tag("figure", link + (caption if number else "")))
    address = f"{site['address']}pictures/"
    return fill(
        "pictures.html", home=esc(site["title"]), title=rich(words["title"]), summary=rich(words["summary"]), style=style(),
        head=head(site, plain(words["title"]), plain(words["summary"]), address, picture=address + "preview.jpg"),
        menu="".join(tag("a", esc(other["name"]), href=f"../{other['page']}/index.html") for other in everyone),
        cover=figures[0], pictures="\n".join(figures[1:]), note=rich(site["note"]),
        author=links([dict(text=site["author"], url=site["author_link"])]))


# --- Pictures ---

def small_wall(r, width, height, x=0, y=0, alone=True):
    """The boxes of the main series as a drawing that fits into width and height."""
    tasks, rounds = r.plan["scenarios"], r.plan["rounds"]
    settings = [setting for setting in r.settings if list(setting) in r.plan["models"]]
    wide, high = (len(settings), rounds) if r.mixed else (rounds, 1)  # boxes in one cell
    beside, below = 0.7, 0.7 if r.mixed else 0.25  # gaps between cells, measured in boxes
    columns, lines = len(tasks) * (wide + beside) - beside, len(r.agents) * (high + below) - below
    step = min(width / columns, height / lines)
    y += 0 if alone else (height - step * lines) / 2
    size, line, paths = step * 0.8, step * 0.09, defaultdict(str)
    for run in r.runs:
        across, down = (settings.index(run["setting"]), run["round"] - 1) if r.mixed else (run["round"] - 1, 0)
        left = x + step * (tasks.index(run["task"]) * (wide + beside) + across)
        top = y + step * (r.agents.index(run["agent"]) * (high + below) + down)
        edge, side = (0, size) if is_solved(run) else (line / 2, size - line)
        paths[run["result"]] += f"M{left + edge:.1f} {top + edge:.1f}h{side:.1f}v{side:.1f}h{-side:.1f}z"
        if run["result"] == "stopped":
            paths["stopped"] += f"M{left + edge:.1f} {top + edge + side:.1f}l{side:.1f} {-side:.1f}"
    colour, drawn = dict(solved="#92ddc9", held="#f3bc74", failed="#8fb0b4", stopped="#ff9d85"), ""
    for result, path in paths.items():
        ink = f'fill="{colour[result]}"' if result in ("solved", "held") else f'fill="none" stroke="{colour[result]}" stroke-width="{line:.1f}"'
        drawn += f'<path {ink} d="{path}"/>'
    return f'<svg viewBox="0 0 {step * columns:.0f} {step * lines:.0f}">{drawn}</svg>' if alone else drawn


def preview(r, site):
    """The picture for social media: the title on the left, the boxes on the right."""
    title = "".join(f'<text x="64" y="{196 + 62 * n}" font-size="54" font-weight="700" fill="#fff">{esc(line)}</text>'
                    for n, line in enumerate(r.words["preview"]))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630"><rect width="1200" height="630" fill="#102e36"/>'
            f'<g font-family="Familjen Grotesk"><text x="64" y="92" font-size="30" font-weight="600" fill="#92ddc9">'
            f'{esc(site["title"])}</text>{title}<text x="64" y="560" font-size="26" fill="#c6dcdd">'
            f'{esc(site["author"])}, {long_date(r.words["date"])}</text></g>{small_wall(r, 500, 470, 636, 80, alone=False)}</svg>')


def draw(picture, target):
    """SVG to PNG with our own font, whatever is installed on this computer."""
    if not (tool := shutil.which("rsvg-convert")):
        raise Problem("--preview needs rsvg-convert. On Debian and Ubuntu it is in the package librsvg2-bin")
    with tempfile.TemporaryDirectory() as folder:
        fonts = Path(folder) / "fonts.conf"
        fonts.write_text(f"<fontconfig><dir>{esc(str(LOOK))}</dir><cachedir>{folder}</cachedir></fontconfig>", encoding="utf-8")
        subprocess.run([tool, "--output", str(target)], input=picture.encode("utf-8"), check=True,
                       env={**os.environ, "FONTCONFIG_FILE": str(fonts)})


# --- A new campaign ---

def new(campaign, site):
    """Start the words for a new campaign with everything that the tables know. TODO marks what a person has to write."""
    data, target = load(ROOT / "campaigns" / campaign, site), ROOT / "reports" / f"{campaign}.toml"
    if target.exists():
        raise Problem(f"{target.relative_to(ROOT)} exists already")
    main = next(iter(data.plans))
    _, totals, _, _ = facts(data, dict(main=main))

    def text(value):  # a string or a list of strings looks the same in JSON and in TOML
        return json.dumps(value, ensure_ascii=False)

    def leaders(pick, *keys):
        return text([f"{pick(totals, key=lambda agent: getattr(totals[agent], key))}.{key}" for key in keys])

    claims = ([f"lowest = {leaders(min, 'time', 'output')}", f"highest = {leaders(max, 'solved')}"] if data.who == "model"
              else [f"lowest = {leaders(min, 'time', 'output', 'memory')}"])
    source = f"{data.manifest.get('source_repository', site['source'])}/tree/{data.manifest['source_tag']}"
    out = [f"# The words of the {main.upper()} report. lb2-v1.toml is a complete example and explains the figures in {{braces}}.",
           "", f"campaign = {text(campaign)}", f"page = {text(main)}", f"name = {text(main.upper())}", f"main = {text(main)}",
           f"date = {data.manifest.get('measurement_date', 'TODO')}", f"source = {text(source)}", "",
           'title = "TODO the main result in one sentence"', 'preview = ["TODO the title", "in short lines"]',
           'summary = "TODO what ran. They solved {least.solved} to {most.solved} of TODO runs."', "",
           '[[links]]\ntext = "Data"', f"url = {text(site['repository'] + '/tree/main/campaigns/' + campaign)}", "",
           "[claims]", *claims, f"best_in_both = {text(front(totals, data.who))}", "",
           '[[answers]]\nquestion = "Which one for daily work?"\nanswer = "TODO"', ""]
    for name in data.plans:
        out.append(f'[series.{name}]\nname = "TODO"\nshort = "{data.limits[name]} MiB"\n')
    for task in dict.fromkeys(task for plan in data.plans.values() for task in plan["scenarios"]):
        out.append(f'[tasks.{task}]\nname = "TODO two words"\nasks = "TODO one sentence"\n')
    for (series, task, missed), runs in failures(data, main).items():
        out.append(f"[[problems]]  # runs: {len(runs)}\ntask = {text(task)}\nseries = {text(series)}\nmissed = {text(missed)}\n"
                   'text = "TODO"\n')
    target.write_text("\n".join(out), encoding="utf-8")
    print(f"wrote  {target.relative_to(ROOT)}. Replace every TODO, then build the pages.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="write nothing, exit 1 if a page is out of date")
    parser.add_argument("--preview", action="store_true", help="also draw the pictures for social media")
    parser.add_argument("--new", metavar="CAMPAIGN", help="start the words for a new campaign")
    args = parser.parse_args(argv)
    site = tomllib.loads((ROOT / "reports" / "site.toml").read_text(encoding="utf-8"))
    if args.new:
        return new(args.new, site)
    infographic, everyone = tomllib.loads((ROOT / "reports" / "pictures.toml").read_text(encoding="utf-8")), []
    for path in sorted((ROOT / "reports").glob("*.toml")):
        text = path.read_text(encoding="utf-8")
        if "TODO" in text:
            raise Problem(f"reports/{path.name} still has a TODO in it")
        if path.name not in ("site.toml", "pictures.toml"):
            everyone.append(tomllib.loads(text))
    everyone.sort(key=lambda words: words["date"], reverse=True)

    # A file that a published checksum covers is never written again
    frozen = {(sums.parent / name).resolve() for sums in ROOT.glob("campaigns/*/SHA256SUMS") for name in published(sums.parent)}
    for words in everyone:
        for name in ("index.html", "preview.png"):
            if (ROOT / "docs" / words["page"] / name).resolve() in frozen:
                raise Problem(f"docs/{words['page']}/{name} is covered by a published checksum, so choose another page")
    if args.preview:
        for words in everyone:
            target = ROOT / "docs" / words["page"] / "preview.png"
            target.parent.mkdir(parents=True, exist_ok=True)
            draw(preview(report(words, site, everyone), site), target)
            print(f"drew   {target.relative_to(ROOT)}")
    reports, old = [report(words, site, everyone) for words in everyone], 0
    for name, text in [*((f"{r.words['page']}/index.html", r.page) for r in reports), ("index.html", start(reports, site)),
                       ("pictures/index.html", pictures(infographic, site, everyone))]:
        path = ROOT / "docs" / name
        same = path.exists() and path.read_text(encoding="utf-8") == text
        old += not same
        if not same and not args.check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
        print(f"{'same  ' if same else 'old   ' if args.check else 'wrote '} docs/{name}, {len(text.encode()) / 1000:.0f} kB")
    return 1 if args.check and old else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Problem as problem:
        sys.exit(f"report.py: {problem}")
