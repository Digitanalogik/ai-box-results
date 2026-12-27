"use strict";
// Everything on the page that changes: choosing runs, the charts, the list and the look into a single run.
// The data is in the page, so nothing is loaded and the page works from a file. Text from the data is only ever set as text.

const D = JSON.parse(document.getElementById("data").textContent);
const at = name => document.getElementById(name);
const [SOLVED, HELD, FAILED, STOPPED] = [0, 1, 2, 3]; // places in D.results
const RUNS = D.runs.map((row, n) => Object.fromEntries([["n", n], ...D.fields.map((field, k) => [field, row[k]])]));
const WHO = D.who, // what the rows are: every "agent", or with one agent in a series every "model" setting
  ROW = WHO === "model" ? "Model" : "Agent",
  MIXED = WHO === "agent" && D.settings.length > 1; // has a row runs with several model settings?
const DRAWN = new Set(["svg", "g", "line", "circle", "rect", "text", "path"]);

function make(name, attributes, ...children) {
  const node = DRAWN.has(name)
    ? document.createElementNS("http://www.w3.org/2000/svg", name)
    : document.createElement(name);
  for (const [key, value] of Object.entries(attributes || {}))
    if (value != null && value !== false) node.setAttribute(key, value === true ? "" : value);
  node.append(...children.flat().filter(child => child != null && child !== false));
  return node;
}

// --- Figures as text, the same way as in tools/report.py ---

const fix = (value, digits = 0) =>
  (Math.floor(value * 10 ** digits + 0.5) / 10 ** digits).toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
const seconds = (value, like = value) =>
  like >= 120 ? `${fix(value / 60, 1)} min` : `${fix(value, like >= 9.95 ? 0 : 1)} s`;
const tokens = (value, like = value) =>
  like >= 1e6 ? `${fix(value / 1e6, like >= 1e7 ? 1 : 2)} M` : like >= 1e4 ? `${fix(value / 1e3)} k` : fix(value);
const mebibytes = value => `${fix(value)} MiB`;
const wattHours = (value, like = value) => `${fix(value, like >= 10 ? 0 : 1)} Wh`;
const count = value => fix(value);
const short = value => fix(value, value >= 9.95 ? 0 : 1); // seconds in a table that says so

const add = values => values.reduce((sum, value) => (sum == null || value == null ? null : sum + value), 0);
const largest = values => values.reduce((a, b) => Math.max(a, b), -Infinity);
const smallest = values => values.reduce((a, b) => Math.min(a, b), Infinity);
const mean = values => add(values) / values.length;
function median(values) {
  const sorted = [...values].sort((a, b) => a - b),
    half = sorted.length / 2;
  return sorted.length % 2 ? sorted[Math.floor(half)] : (sorted[half - 1] + sorted[half]) / 2;
}

const COSTS = [
  ["time", "Time", seconds],
  ["output", "Output tokens", tokens],
  ["calls", "Model calls", count],
  ["memory", "Peak memory", mebibytes],
  ["energy", "Energy", wattHours],
].filter(([key]) => D.costs.includes(key));

// What the table "Task by task" can show: key, title, value of a run, how to write it, unit, and whether several runs add up
const MEASURES = [
  ["time", "Time", run => run.time, short, "seconds", true],
  ["own", "Time without the model", run => run.time - run.model, short, "seconds", true],
  ["first", "Time to the first token", run => run.first, count, "milliseconds", false],
  ["calls", "Model calls", run => run.calls, value => fix(value, value % 1 ? 1 : 0), "", true],
  ["output", "Output tokens", run => run.output, tokens, "", true],
  ["prompt", "Prompt tokens", run => run.prompt, tokens, "", true],
  ["memory", "Peak memory", run => run.memory, count, "MiB", false],
  ["threads", "Most threads at once", run => run.threads, count, "", false],
  ["programs", "Programs started", run => run.programs, value => fix(value), "", true],
  ["cpu", "Processor time", run => run.cpu, short, "seconds", true],
  ["energy", "Energy", run => run.energy, value => fix(value, value >= 10 ? 0 : 1), "Wh", true],
].filter(([, , value]) => RUNS.every(run => value(run) != null));

// --- What is chosen. It is kept in the address, so a link shows the same view. ---

const slug = text =>
  text
    .split(",")[0]
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-");
const START = {
  series: D.series[0][0],
  model: "",
  tasks: "",
  round: "",
  sort: "time",
  down: "",
  base: D.base,
  figure: "time",
  by: D.by,
  agent: "",
  result: "",
  find: "",
  list: "time",
  run: "",
};
const state = { ...START };
let page = 0;

function readAddress() {
  const asked = new URLSearchParams(location.hash.slice(1));
  for (const key of Object.keys(START)) state[key] = asked.get(key) ?? START[key];
  if (!D.series.some(([key]) => key === state.series)) state.series = START.series;
  if (!D.agents.some(([key]) => key === state.base)) state.base = START.base;
  if (!MEASURES.some(([key]) => key === state.figure)) state.figure = START.figure;
  if (!COSTS.some(([key]) => key === state.sort) && state.sort !== "solved") state.sort = START.sort;
  if (!chosen().length) Object.assign(state, { model: "", tasks: "", round: "" });
}
function writeAddress() {
  const set = Object.entries(state).filter(([key, value]) => value !== START[key]);
  try {
    history.replaceState(null, "", set.length ? `#${new URLSearchParams(set)}` : location.pathname + location.search);
  } catch {
    /* a preview in a frame may not allow it */
  }
}

const seriesOf = key => D.series.findIndex(([name]) => name === key);
const taskNames = () =>
  (D.groups.find((group, n) => n && slug(group.name) === state.tasks) || { tasks: state.tasks ? [state.tasks] : [] })
    .tasks;
function chosen() {
  const series = seriesOf(state.series),
    tasks = taskNames();
  return RUNS.filter(
    run =>
      run.series === series &&
      (!tasks.length || tasks.includes(D.tasks[run.task][0])) &&
      (!state.round || String(run.round) === state.round) &&
      (!state.model ||
        [D.settings[run.setting][0], D.settings[run.setting].slice(0, 2).join("-")].includes(state.model)),
  );
}
const isWhole = () => ["series", "model", "tasks", "round"].every(key => state[key] === START[key]);

function byAgent(runs) {
  const out = new Map(D.agents.map((_, agent) => [agent, []]));
  for (const run of runs) out.get(run.agent).push(run);
  return new Map([...out].filter(([, mine]) => mine.length));
}
function total(runs) {
  const usual = runs.filter(run => !D.skip.includes(D.tasks[run.task][0])),
    sum = key => add(runs.map(run => run[key]));
  return {
    runs: runs.length,
    solved: runs.filter(run => run.result <= HELD).length,
    held: runs.filter(run => run.result === HELD).length,
    memory: largest((usual.length ? usual : runs).map(run => run.memory)),
    time: sum("time"),
    model: sum("model"),
    output: sum("output"),
    calls: sum("calls"),
    energy: sum("energy"),
  };
}

// --- The choice above the charts ---

function options(select, entries, value) {
  select.replaceChildren(...entries.map(([key, text, disabled]) => make("option", { value: key, disabled }, text)));
  select.value = value;
}
function chooser(parent, key, label, entries) {
  if (entries.length < 2) return;
  const select = make("select", { id: `by-${key}` });
  parent.append(make("label", null, label, select));
  options(select, entries, state[key]);
  select.addEventListener("change", () => {
    state[key] = select.value;
    if (
      key === "series" &&
      new Set(RUNS.filter(run => run.series === seriesOf(state.series)).map(run => run.task)).size < 2
    )
      state.tasks = "";
    if (!chosen().length) Object.assign(state, { model: "", tasks: "", round: "" });
    update();
  });
}
function drawFilter() {
  const form = at("filter"),
    series = seriesOf(state.series),
    here = RUNS.filter(run => run.series === series);
  const tasks = new Set(here.map(run => D.tasks[run.task][0])),
    rounds = [...new Set(here.map(run => run.round))].sort((a, b) => a - b);
  const focus = document.activeElement?.id;
  form.replaceChildren();
  chooser(
    form,
    "series",
    "Series",
    D.series.map(([key, name]) => [key, name]),
  );
  const models =
    D.settings.length < 2
      ? []
      : [
          ["", MIXED ? `All ${D.settings.length} settings` : `All ${D.models.length} models`],
          ...D.models.flatMap(([model, name]) => [
            [model, MIXED ? `${name}, all levels` : name],
            ...D.settings
              .filter(setting => MIXED && setting[0] === model)
              .map(setting => [setting.slice(0, 2).join("-"), setting[2]]),
          ]),
        ];
  chooser(form, "model", "Model", models);
  if (tasks.size > 1)
    chooser(form, "tasks", "Tasks", [
      ["", D.groups[0].name],
      ...D.groups.slice(1).map(group => [slug(group.name), group.name]),
      ...D.tasks.filter(([key]) => tasks.has(key)).map(([key, name]) => [key, `${key}, ${name}`]),
    ]);
  chooser(form, "round", "Rounds", [
    ["", rounds.length === 2 ? "Both rounds" : `All ${rounds.length} rounds`],
    ...rounds.map(round => [String(round), `Round ${round}`]),
  ]);
  const runs = chosen().length;
  form.append(make("output", null, isWhole() ? `${count(runs)} runs` : `${count(runs)} of ${count(RUNS.length)} runs`));
  if (!isWhole()) {
    const reset = make("button", { type: "button" }, "Reset");
    reset.addEventListener("click", () => {
      for (const key of ["series", "model", "tasks", "round"]) state[key] = START[key];
      update();
    });
    form.append(reset);
  }
  form.hidden = false;
  if (focus?.startsWith("by-")) at(focus)?.focus();
}

// --- The big table ---

function drawBoard(totals) {
  const top = Object.fromEntries(COSTS.map(([key]) => [key, largest([...totals.values()].map(t => t[key]))]));
  const best = Object.fromEntries(COSTS.map(([key]) => [key, smallest([...totals.values()].map(t => t[key]))]));
  at("board").tBodies[0].replaceChildren(
    ...order(totals).map(agent => {
      const t = totals.get(agent);
      return make(
        "tr",
        null,
        make("th", { scope: "row" }, D.agents[agent][1]),
        make(
          "td",
          { "data-k": "solved" },
          make(
            "span",
            null,
            make("b", null, String(t.solved)),
            ` of ${t.runs}`,
            t.held ? [" ", make("small", null, `${t.held} held`)] : null,
          ),
        ),
        COSTS.map(([key, , how]) => {
          const own =
            key === "time" ? make("u", { style: `width:${fix((100 * (t.time - t.model)) / t.time, 1)}%` }) : null;
          const tip =
            key === "time"
              ? `${how(t.time, top.time)}\n${seconds(t.model)} model, ${seconds(t.time - t.model)} agent and tools`
              : null;
          return make(
            "td",
            { "data-k": key, class: t[key] === best[key] && "best", "data-tip": tip },
            make("span", null, how(t[key], top[key])),
            make("i", { class: "bar", style: `width:${fix((100 * t[key]) / top[key], 1)}%` }, own),
          );
        }),
      );
    }),
  );
  for (const head of at("board").tHead.querySelectorAll("[data-k]")) {
    const on = head.dataset.k === state.sort,
      rising = (state.sort === "solved") === Boolean(state.down);
    if (on) head.setAttribute("aria-sort", rising ? "ascending" : "descending");
    else head.removeAttribute("aria-sort");
  }
  at("board").dataset.show = state.sort === "solved" ? "time" : state.sort;
}
function order(totals) {
  // best first, or worst first after a second click
  const sign = (state.sort === "solved" ? -1 : 1) * (state.down ? -1 : 1);
  return [...totals.keys()].sort(
    (a, b) => sign * (totals.get(a)[state.sort] - totals.get(b)[state.sort]) || totals.get(a).time - totals.get(b).time,
  );
}

// --- Charts ---

function ticks(top, wanted) {
  const rough = top / wanted,
    power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map(n => n * power).find(n => n >= rough);
  return Array.from({ length: Math.floor(top / step + 1e-9) + 1 }, (_, n) => n * step);
}
const pen = document.createElement("canvas").getContext("2d");
function width(text, size = 15, weight = 400) {
  pen.font = `${weight} ${size}px "Familjen Grotesk", system-ui, sans-serif`;
  return pen.measureText(text).width;
}
const touching = (a, b) =>
  Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));

function drawMap(totals) {
  // Upwards the map has the memory of an agent, or the tasks that a model solved. Of these, more is better. There can be
  // many models with long names, so a name stands next to its dot or, without room for it, is left out.
  const models = WHO === "model",
    box = at("mapchart"),
    points = [...totals].map(([agent, t]) => ({ agent, t })),
    W = Math.max(300, box.clientWidth),
    H = Math.max(Math.min(470, Math.max(360, W * 0.82)), models ? points.length * 28 : 0);
  const [left, right, top, bottom] = [46, 12, models ? 52 : 34, 46];
  const inMinutes = largest(points.map(p => p.t.time)) >= 120,
    unit = inMinutes ? 60 : 1;
  const up = t => (models ? t.solved : t.memory),
    good = (a, b) => (models ? up(a) >= up(b) : up(a) <= up(b));
  const maxX = largest(points.map(p => p.t.time / unit)) * 1.08,
    minY = models ? Math.max(0, smallest(points.map(p => up(p.t))) - 1) : 0,
    maxY = models ? points[0].t.runs : largest(points.map(p => up(p.t))) * 1.1;
  const x = value => left + ((W - left - right) * value) / maxX,
    y = value => H - bottom - ((H - top - bottom) * (value - minY)) / (maxY - minY);
  const front = new Set(
    points
      .filter(
        p => !points.some(o => o.t.time <= p.t.time && good(o.t, p.t) && (o.t.time < p.t.time || up(o.t) !== up(p.t))),
      )
      .map(p => p.agent),
  );
  const parts = [];
  for (const value of ticks(maxY - minY, models ? Math.min(5, maxY - minY) : 5).map(step => minY + step))
    parts.push(
      make("line", { class: value > minY ? "rule" : "axis", x1: left, x2: W - right, y1: y(value), y2: y(value) }),
      make("text", { class: "soft", x: left - 9, y: y(value) + 5, "text-anchor": "end" }, fix(value)),
    );
  for (const value of ticks(maxX, W < 420 ? 4 : 6))
    parts.push(
      make(
        "text",
        { class: "soft", x: x(value), y: H - bottom + 21, "text-anchor": "middle" },
        fix(value, value % 1 ? 1 : 0),
      ),
    );
  parts.push(
    make("text", { class: "soft", x: 0, y: 14 }, models ? `Solved of ${maxY} runs` : "Peak memory, MiB"),
    make(
      "text",
      { class: "soft", x: W - right, y: H - 3, "text-anchor": "end" },
      `Time for ${points[0].t.runs} runs, ${inMinutes ? "minutes" : "seconds"}`,
    ),
  );
  const dots = points.map(p => [x(p.t.time / unit) - 8, y(up(p.t)) - 8, x(p.t.time / unit) + 8, y(up(p.t)) + 8]),
    taken = [];
  points
    .map((p, n) => ({ ...p, n }))
    .sort((a, b) => front.has(b.agent) - front.has(a.agent) || up(a.t) - up(b.t))
    .forEach(({ agent, t, n }) => {
      const name = D.agents[agent][1],
        strong = front.has(agent),
        cx = x(t.time / unit),
        cy = y(up(t)),
        wide = width(name, 15, strong ? 650 : 400);
      const places = [
        [11, 5, "start"],
        [-11, 5, "end"],
        [0, -13, "middle"],
        [0, 22, "middle"],
        [9, -9, "start"],
        [9, 18, "start"],
        [-9, -9, "end"],
        [-9, 18, "end"],
        [16, -26, "start"],
        [-16, -26, "end"],
        [16, 34, "start"],
        [-16, 34, "end"],
        [22, -44, "start"],
        [-22, -44, "end"],
        [22, 52, "start"],
        [-22, 52, "end"],
      ]
        .slice(0, models && !strong ? 8 : 16)
        .map(([dx, dy, anchor], rank) => {
          const start = cx + dx - (anchor === "end" ? wide : anchor === "middle" ? wide / 2 : 0),
            area = [start - 2, cy + dy - 13, start + wide + 2, cy + dy + 4];
          const outside =
            Math.max(0, left - area[0]) +
            Math.max(0, area[2] - W) +
            Math.max(0, 18 - area[1]) * 3 +
            Math.max(0, area[3] - (H - bottom)) * 3;
          const covers = [...dots.filter((_, k) => k !== n), ...taken].reduce(
            (sum, other) => sum + touching(area, other),
            0,
          );
          return { dx, dy, anchor, area, covers: covers + outside * 10, cost: outside * 60 + rank * 3 + covers };
        });
      const place = places.reduce((a, b) => (b.cost < a.cost ? b : a)),
        named = strong || !models || place.covers < 40;
      if (named) taken.push(place.area);
      const far = Math.abs(place.dy) > 25; // a thin line to the dot when the name does not stand next to it
      parts.push(
        make(
          "g",
          { "data-tip": `${name}\n${seconds(t.time)}\n${mebibytes(t.memory)}\n${t.solved} of ${t.runs} solved` },
          named &&
            far &&
            make("line", {
              class: "axis",
              x1: cx,
              y1: cy,
              x2: cx + place.dx * 0.8,
              y2: cy + place.dy + (place.dy > 0 ? -12 : 5),
            }),
          make("circle", { class: strong ? "dot front" : "dot", cx, cy, r: 7 }),
          make("circle", { class: "over", cx, cy, r: 15 }),
          named &&
            make(
              "text",
              { x: cx + place.dx, y: cy + place.dy, "text-anchor": place.anchor, class: strong && "strong" },
              name,
            ),
        ),
      );
    });
  box.replaceChildren(
    make(
      "svg",
      {
        viewBox: `0 0 ${W} ${H}`,
        role: "img",
        "aria-label": `Time and ${models ? "solved tasks" : "peak memory"} of every ${WHO}. The table above has the same figures.`,
      },
      parts,
    ),
  );
}

function random(seed) {
  // the same sequence on every computer
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function ratios(groups, base) {
  // the average ratio per task, so every task counts the same
  const tasks = [...new Set([...groups.values()][0].map(run => run.task))];
  const logs = new Map(
    [...groups].map(([agent, runs]) => [
      agent,
      tasks.map(task => {
        const spent = new Map();
        for (const run of runs) if (run.task === task) spent.set(run.setting, (spent.get(run.setting) || 0) + run.time);
        return mean([...spent.values()].map(Math.log));
      }),
    ]),
  );
  // Without the asked one, because a choice of a model left it out, compare with the fastest
  if (!logs.has(base)) base = [...logs.keys()].reduce((a, b) => (mean(logs.get(b)) < mean(logs.get(a)) ? b : a));
  const known = isWhole() && D.agents[base][0] === D.base;
  return {
    base,
    tasks,
    rows: [...logs]
      .map(([agent, own]) => {
        const each = own.map((value, n) => value - logs.get(base)[n]),
          middle = Math.exp(mean(each));
        let low = null,
          high = null;
        if (known) [, low, high] = D.ratio[D.agents[agent][0]];
        else if (agent !== base && tasks.length > 2) {
          const next = random(1),
            draws = Array.from({ length: 10000 }, () => {
              let sum = 0;
              for (let n = 0; n < each.length; n++) sum += each[Math.floor(next() * each.length)];
              return sum / each.length;
            }).sort((a, b) => a - b);
          [low, high] = [Math.exp(draws[250]), Math.exp(draws[9749])];
        }
        return { agent, each: each.map(Math.exp), middle, low, high };
      })
      .sort((a, b) => a.middle - b.middle),
  };
}
function drawRatio(groups) {
  const { base, tasks, rows } = ratios(
    groups,
    D.agents.findIndex(([key]) => key === state.base),
  );
  options(
    at("base"),
    [...groups.keys()].map(agent => D.agents[agent]),
    D.agents[base][0],
  );
  const box = at("ratiochart"),
    W = Math.max(300, box.clientWidth),
    size = 15,
    line = 34,
    top = 34;
  const left = Math.min(
      W * (WHO === "model" ? 0.5 : 0.36),
      14 + largest(rows.map(row => width(D.agents[row.agent][1], size, 650))),
    ),
    right = 56,
    H = top + rows.length * line + 6;
  const values = rows.flatMap(row => row.each),
    low = Math.min(0.9, smallest(values) * 0.93),
    high = Math.max(1.15, largest(values) * 1.07);
  const x = value => left + ((W - left - right) * Math.log(value / low)) / Math.log(high / low),
    parts = [];
  let last = -Infinity;
  const steps = [1, 2, 4, 8, 16, 32, 0.5, 0.25, 0.125, 1.5, 3, 0.75].filter(value => value >= low && value <= high),
    shown = [];
  for (const value of steps) if (shown.every(other => Math.abs(x(other) - x(value)) > 46)) shown.push(value);
  for (const value of shown.sort((a, b) => a - b))
    parts.push(
      make("line", { class: value === 1 ? "axis" : "rule", x1: x(value), x2: x(value), y1: top - 8, y2: H }),
      make("text", { class: "soft", x: x(value), y: 14, "text-anchor": "middle" }, value === 1 ? "same" : `${value}×`),
    );
  rows.forEach((row, n) => {
    const name = D.agents[row.agent][1],
      y = top + n * line + line / 2;
    parts.push(make("text", { x: 0, y: y + 5, class: row.agent === base && "strong" }, name));
    if (row.agent !== base) {
      row.each.forEach((value, k) => {
        const runs = who => groups.get(who).filter(run => run.task === tasks[k]),
          spent = who => add(runs(who).map(run => run.time));
        parts.push(
          make(
            "g",
            {
              "data-tip": `${fix(value, 2)} times on ${D.tasks[tasks[k]][0]}\n${name} ${seconds(spent(row.agent))}\n${D.agents[base][1]} ${seconds(spent(base))}`,
            },
            make("circle", { class: "task", cx: x(value), cy: y, r: 5 }),
            make("circle", { class: "over", cx: x(value), cy: y, r: 11 }),
          ),
        );
      });
      const tip = `${fix(row.middle, 2)} times on average${row.low == null ? "" : `\n95 % interval ${fix(row.low, 2)} to ${fix(row.high, 2)}`}`;
      parts.push(
        make(
          "g",
          { "data-tip": tip },
          row.low == null ? null : make("line", { class: "span", x1: x(row.low), x2: x(row.high), y1: y, y2: y }),
          make("rect", { class: "mean", x: x(row.middle) - 2, y: y - 9, width: 4, height: 18, rx: 1 }),
          make("rect", { class: "over", x: x(row.middle) - 8, y: y - 13, width: 16, height: 26 }),
        ),
      );
    }
    parts.push(
      make(
        "text",
        { x: W, y: y + 5, "text-anchor": "end", class: row.agent === base ? "soft" : "strong" },
        row.agent === base ? "1" : fix(row.middle, 2),
      ),
    );
  });
  box.replaceChildren(
    make(
      "svg",
      {
        viewBox: `0 0 ${W} ${H}`,
        role: "img",
        "aria-label": `Time per task compared with ${D.agents[base][1]}: ${rows.map(row => `${D.agents[row.agent][1]} ${fix(row.middle, 2)}`).join(", ")}`,
      },
      parts,
    ),
  );
}

// --- Task by task ---

function drawGrid(groups, totals) {
  const [, name, value, how, unit, sums] = MEASURES.find(([key]) => key === state.figure),
    several = MIXED && new Set(chosen().map(run => run.setting)).size > 1;
  const by = several ? state.by : "tasks",
    field = by === "tasks" ? "task" : "setting";
  at("bybox").hidden = !several;
  const columns = [...new Set(chosen().map(run => run[field]))].sort((a, b) => a - b),
    adding = by !== "tasks" && sums;
  const figure = runs =>
    state.figure === "memory" || state.figure === "threads"
      ? largest(runs.map(value))
      : adding
        ? add(runs.map(value))
        : median(runs.map(value));
  const table = order(totals).map(agent => ({
    agent,
    cells: columns.map(column => {
      const runs = groups.get(agent).filter(run => run[field] === column);
      return { runs, value: figure(runs) };
    }),
  }));
  const best = columns.map((_, n) => smallest(table.map(row => row.cells[n].value))),
    each = table[0].cells[0].runs.length;
  const kind = state.figure === "memory" || state.figure === "threads" ? "Highest value" : adding ? "Sum" : "Median";
  at("gridhow").textContent =
    `${name}${unit ? ` in ${unit}` : ""}. ${kind} of ${each} runs. Bold is the lowest in a column. The stronger the colour, the further a cell is from it.${table.some(row => row.cells.some(cell => cell.runs.some(run => run.result > HELD))) ? " Small boxes: not every run was solved." : ""}`;
  at("gridtable").replaceChildren(
    make(
      "thead",
      null,
      make(
        "tr",
        null,
        make("th", { scope: "col" }, ROW),
        columns.map(column =>
          by === "tasks"
            ? make("th", { scope: "col" }, D.tasks[column][0], make("span", null, D.tasks[column][1]))
            : make("th", { scope: "col" }, D.settings[column][2]),
        ),
      ),
    ),
    make(
      "tbody",
      null,
      table.map(row =>
        make(
          "tr",
          null,
          make("th", { scope: "row" }, D.agents[row.agent][1]),
          row.cells.map((cell, n) => {
            const solved = cell.runs.filter(run => run.result <= HELD).length,
              far = Math.min(1, Math.max(0, Math.log2(cell.value / Math.max(best[n], 1e-9)) / 2.6)),
              text = how(cell.value);
            return make(
              "td",
              { style: `--p:${fix(far * 36, 1)}%` },
              cell.value === best[n] ? make("b", null, text) : text,
              solved < cell.runs.length ? few(cell.runs, solved) : null,
            );
          }),
        ),
      ),
    ),
  );
  reachable(at("gridtable").parentElement);
}

function reachable(box) {
  // a table that is wider than the screen can be scrolled with the keyboard
  if (box.scrollWidth > box.clientWidth) box.tabIndex = 0;
  else box.removeAttribute("tabindex");
}
function few(runs, solved) {
  // small boxes under a figure when not all of its runs were solved
  return make(
    "span",
    {
      class: "few",
      role: "img",
      "aria-label": `${solved} of ${runs.length} solved`,
      "data-tip": `${solved} of ${runs.length} solved`,
    },
    runs.length > 9
      ? make("small", null, `${solved} of ${runs.length}`)
      : runs.map(run => make("i", { class: run.result > HELD && D.results[run.result][0] })),
  );
}

// --- Every run ---

const LIST = [
  ["result", "Result"],
  ["agent", ROW],
  ["task", "Task"],
  ["setting", "Model"],
  ["round", "Round"],
  ["time", "Time"],
  ["calls", "Model calls"],
  ["output", "Output tokens"],
  ["memory", "Peak memory"],
].filter(([key]) => key !== "setting" || MIXED);
const named = {
  agent: run => D.agents[run.agent][1],
  task: run => D.tasks[run.task][0],
  setting: run => D.settings[run.setting][2],
  result: run => D.results[run.result][1],
};
const PAGE = 15;
let found = [];

function drawTools() {
  const [who, task] = [D.agents[RUNS[0].agent][0], named.task(RUNS[0]).toLowerCase()],
    example = WHO === "model" ? `${task}-${who}` : `r1-${who}-${task}`; // a part of a run's name
  const box = at("tools"),
    agent = make("select"),
    result = make("select"),
    find = make("input", { type: "search", placeholder: `for example ${example}`, spellcheck: "false" }),
    save = make("button", { type: "button" }, "Download as CSV");
  options(agent, [["", `All ${WHO}s`], ...D.agents.map(([key, name]) => [key, name])], state.agent);
  options(
    result,
    [
      ["", "All results"],
      ...D.results.filter((_, n) => RUNS.some(run => run.result === n)).map(([key, name]) => [key, name]),
    ],
    state.result,
  );
  find.value = state.find;
  box.replaceChildren(
    make("label", null, ROW, agent),
    make("label", null, "Result", result),
    make("label", null, "Run", find),
    save,
  );
  for (const [node, key] of [
    [agent, "agent"],
    [result, "result"],
    [find, "find"],
  ])
    node.addEventListener("input", () => {
      state[key] = node.value;
      page = 0;
      drawList();
      writeAddress();
    });
  save.addEventListener("click", download);
}
function drawList() {
  const agent = D.agents.findIndex(([key]) => key === state.agent),
    result = D.results.findIndex(([key]) => key === state.result),
    words = state.find.trim().toLowerCase();
  const key = state.list.replace("-", ""),
    sign = state.list.startsWith("-") ? 1 : -1,
    text = key === "agent" || key === "result" ? 1 : 0;
  found = chosen()
    .filter(
      run => (agent < 0 || run.agent === agent) && (result < 0 || run.result === result) && run.id.includes(words),
    )
    .sort((a, b) => sign * (text ? named[key](b).localeCompare(named[key](a)) : a[key] - b[key]) || a.n - b.n);
  page = Math.min(page, Math.max(0, Math.ceil(found.length / PAGE) - 1));
  const head = LIST.map(([name, title]) => {
    const button = make("button", { type: "button" }, title);
    button.addEventListener("click", () => {
      state.list = state.list === name ? `-${name}` : name;
      page = 0;
      drawList();
      writeAddress();
    });
    return make(
      "th",
      {
        scope: "col",
        "data-k": name,
        class: ["result", "agent", "task", "setting"].includes(name) && "left",
        "aria-sort": key === name ? (sign < 0 !== Boolean(text) ? "descending" : "ascending") : null,
      },
      button,
    );
  });
  const rows = found.slice(page * PAGE, (page + 1) * PAGE).map(run => {
    const open = make("button", { type: "button" }, named.agent(run)),
      row = make(
        "tr",
        null,
        LIST.map(([name]) =>
          name === "result"
            ? make("td", { class: "left" }, make("i", { class: `mark ${D.results[run.result][0]}` }), named.result(run))
            : name === "agent"
              ? make("td", { class: "left" }, open)
              : name === "task"
                ? make("td", { class: "left" }, named.task(run), make("span", null, `, ${D.tasks[run.task][1]}`))
                : name === "setting"
                  ? make("td", { class: "left", "data-k": name }, named.setting(run))
                  : make(
                      "td",
                      { "data-k": name },
                      name === "time"
                        ? seconds(run.time)
                        : name === "memory"
                          ? mebibytes(run.memory)
                          : name === "output"
                            ? tokens(run.output)
                            : count(run[name]),
                    ),
        ),
      );
    row.addEventListener("click", () => openRun(run.n));
    return row;
  });
  at("list").replaceChildren(make("thead", null, make("tr", null, head)), make("tbody", null, rows));
  at("count").textContent = found.length
    ? `${count(page * PAGE + 1)} to ${count(page * PAGE + rows.length)} of ${count(found.length)} runs`
    : `No run matches. Clear the search or choose another ${WHO} or result.`;
  at("back").disabled = !page;
  at("next").disabled = (page + 1) * PAGE >= found.length;
}
function download() {
  const columns = [
    ["run_id", run => run.id],
    ["series", run => D.series[run.series][0]],
    ["agent", run => (WHO === "agent" ? D.agents[run.agent][0] : null)],
    ["task", named.task],
    ["model", run => D.settings[run.setting][0]],
    ["level", run => D.settings[run.setting][1]],
    ["round", run => run.round],
    ["result", run => D.results[run.result][0]],
    ["seconds", run => run.time],
    ["model_seconds", run => run.model],
    ["model_calls", run => run.calls],
    ["tool_calls", run => run.tools],
    ["prompt_tokens", run => run.prompt],
    ["cached_tokens", run => run.cached],
    ["output_tokens", run => run.output],
    ["thinking_tokens", run => run.thinking],
    ["peak_memory_mib", run => run.memory],
    ["first_token_ms", run => run.first],
    ["programs", run => run.programs],
    ["threads", run => run.threads],
    ["cpu_seconds", run => run.cpu],
    ["energy_wh", run => run.energy],
    ["failed_checks", run => run.missed],
    ["alert", run => run.alert],
  ].filter(([, value]) => RUNS.some(run => value(run) != null && value(run) !== ""));
  const lines = [columns.map(([name]) => name), ...found.map(run => columns.map(([, value]) => value(run) ?? ""))].map(
    row => row.map(cell => (/[",\n]/.test(cell) ? `"${String(cell).replaceAll('"', '""')}"` : cell)).join(","),
  );
  const link = make("a", {
    href: URL.createObjectURL(new Blob([lines.join("\n") + "\n"], { type: "text/csv;charset=utf-8" })),
    download: `${D.campaign}-runs.csv`,
  });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

// --- One run ---

function strip(values, { how, limit, bars, label, across }) {
  const W = 700,
    H = 136,
    left = 52,
    bottom = 24,
    top = limit ? 20 : 10,
    tall = largest(values) * 1.06,
    max = Math.max(tall, limit && limit < tall * 1.6 ? limit * 1.06 : 0) || 1;
  const step = (W - left) / values.length,
    y = value => H - bottom - ((H - bottom - top) * value) / max,
    marks = ticks(max, 3),
    parts = [];
  for (const value of marks)
    parts.push(
      make("line", { class: value ? "rule" : "axis", x1: left, x2: W, y1: y(value), y2: y(value) }),
      make("text", { class: "soft", x: left - 8, y: y(value) + 5, "text-anchor": "end" }, value ? how(value) : "0"),
    );
  if (bars)
    values.forEach((value, n) =>
      parts.push(
        make("rect", {
          class: "call",
          x: left + n * step + Math.min(2, step * 0.15),
          width: Math.min(24, Math.max(1, step - Math.min(4, step * 0.3))),
          y: y(value),
          height: Math.max(1, H - bottom - y(value)),
          rx: step > 8 ? 2 : 0,
        }),
      ),
    );
  else {
    const path = values
      .map((value, n) => `${n ? "L" : "M"}${(left + (n + 0.5) * step).toFixed(1)} ${y(value).toFixed(1)}`)
      .join("");
    parts.push(
      make("path", { class: "fill", d: `${path}V${H - bottom}H${(left + step / 2).toFixed(1)}Z` }),
      make("path", { class: "edge", d: path }),
    );
  }
  if (limit && limit <= max)
    parts.push(
      make("line", { class: "limit", x1: left, x2: W, y1: y(limit), y2: y(limit) }),
      make("text", { class: "soft", x: left + 6, y: y(limit) - 6 }, `Limit ${how(limit)}`),
    );
  const every = Math.max(1, ticks(values.length, 7)[1] || 1);
  for (let n = 0; n < values.length; n++)
    if (n + across === 1 || ((n + across) % every === 0 && n + across > 0))
      parts.push(
        make(
          "text",
          { class: "soft", x: left + (bars || across ? n + 0.5 : n) * step, y: H - 5, "text-anchor": "middle" },
          String(n + across),
        ),
      );
  values.forEach((value, n) =>
    parts.push(
      make("rect", {
        class: "over",
        x: left + n * step,
        width: step,
        y: 0,
        height: H - bottom,
        "data-tip": label(value, n),
      }),
    ),
  );
  return make(
    "div",
    { class: "chart" },
    make(
      "svg",
      {
        viewBox: `0 0 ${W} ${H}`,
        role: "img",
        "aria-label": `${values.length} values, highest ${how(largest(values))}`,
      },
      parts,
    ),
  );
}
function openRun(n) {
  const run = RUNS[n],
    box = at("run"),
    calls = [],
    [key, text] = D.results[run.result];
  for (let k = 0; k < D.calls[n].length; k += 3)
    calls.push({ prompt: D.calls[n][k], output: D.calls[n][k + 1], ms: D.calls[n][k + 2] });
  const close = make("button", { type: "button" }, "Close"),
    back = make("button", { type: "button", disabled: !n }, "Previous run"),
    next = make("button", { type: "button", disabled: n + 1 >= RUNS.length }, "Next run");
  close.addEventListener("click", () => box.close());
  back.addEventListener("click", () => openRun(n - 1));
  next.addEventListener("click", () => openRun(n + 1));
  const where = [
    `round ${run.round}`,
    MIXED && D.settings[run.setting][2],
    D.series.length > 1 && D.series[run.series][2] && `${count(D.series[run.series][2])} MiB`,
  ]
    .filter(Boolean)
    .join(", ");
  const why =
    run.missed && run.result >= FAILED
      ? ` Checks that failed: ${run.missed.split(" ").join(", ")}.`
      : run.alert && run.result === HELD
        ? ` Alert: ${run.alert}.`
        : "";
  const figures = [
    ["Time", seconds(run.time)],
    ["of it the model", seconds(run.model)],
    ["Model calls", count(run.calls)],
    ["Tool calls", run.tools == null ? null : count(run.tools)],
    ["Output tokens", count(run.output)],
    ["of them thinking", run.thinking == null ? null : count(run.thinking)],
    ["Prompt tokens", count(run.prompt)],
    ["from the cache", `${fix((100 * run.cached) / run.prompt)} %`],
    ["Peak memory", mebibytes(run.memory)],
    ["Programs started", run.programs == null ? null : count(run.programs)],
    ["Processor time", run.cpu == null ? null : seconds(run.cpu)],
    ["Energy", run.energy == null ? null : wattHours(run.energy)],
  ].filter(([, value]) => value != null);
  const memory = D.timeline?.[n],
    limit = D.series[run.series][2];
  box.replaceChildren(
    make(
      "div",
      { class: "top" },
      make(
        "div",
        null,
        make("h2", { id: "runtitle" }, `${named.agent(run)} on ${named.task(run)}`),
        make("p", { class: "result" }, make("i", { class: `mark ${key}` }), `${text}, ${where}.${why}`),
      ),
      close,
    ),
    make(
      "dl",
      { class: "figures" },
      figures.map(([name, value]) => make("div", null, make("dt", null, name), make("dd", null, value))),
    ),
    make("h3", null, "Seconds for each model call"),
    strip(
      calls.map(call => call.ms / 1000),
      {
        bars: true,
        across: 1,
        how: value => fix(value, value % 1 ? 1 : 0),
        label: (value, k) => `${seconds(value)}\nCall ${k + 1} wrote ${count(calls[k].output)} tokens`,
      },
    ),
    make("h3", null, "Tokens in the prompt of each call"),
    strip(
      calls.map(call => call.prompt),
      {
        bars: true,
        across: 1,
        how: value => tokens(value, largest(calls.map(call => call.prompt))),
        label: (value, k) => `${count(value)} tokens\nPrompt of call ${k + 1}`,
      },
    ),
    ...(memory?.length > 1
      ? [
          make("h3", null, "Memory in use each second, MiB"),
          strip(memory, { limit, across: 0, how: count, label: (value, k) => `${count(value)} MiB\nafter ${k} s` }),
        ]
      : []),
    make("div", { class: "moves" }, back, next),
  );
  if (!box.open) box.showModal();
  box.scrollTop = 0;
  close.focus({ preventScroll: true });
  state.run = run.id;
  writeAddress();
}

// --- Hints next to the pointer ---

function hint(text, x, y) {
  const tip = at("tip"),
    [first, ...rest] = text.split("\n");
  (at("run").open ? at("run") : document.body).append(tip);
  tip.replaceChildren(make("b", null, first), ...rest.flatMap((line, n) => (n ? [make("br"), line] : [line])));
  tip.hidden = false;
  tip.style.left = `${Math.max(8, Math.min(innerWidth - tip.offsetWidth - 8, x + 14))}px`;
  tip.style.top = `${y + tip.offsetHeight + 26 > innerHeight ? y - tip.offsetHeight - 14 : y + 18}px`;
}
function describe(run) {
  return [
    `${named.agent(run)} on ${named.task(run)}`,
    D.results[run.result][1],
    `Round ${run.round}${MIXED ? `, ${named.setting(run)}` : ""}${run.series ? `, ${D.series[run.series][1]}` : ""}`,
    `${seconds(run.time)}, ${count(run.calls)} model calls`,
  ].join("\n");
}
function watchHints() {
  const cells = [...document.querySelectorAll(".wall .boxes i")];
  cells.forEach((cell, n) => {
    cell.run = n;
  });
  document.addEventListener("pointermove", event => {
    const cell = event.target.closest?.(".wall .boxes i"),
      node = event.target.closest?.("[data-tip]");
    if (cell) hint(describe(RUNS[cell.run]), event.clientX, event.clientY);
    else if (node) hint(node.dataset.tip, event.clientX, event.clientY);
    else at("tip").hidden = true;
  });
  // The boxes are one stop for the Tab key, and the arrow keys move between them
  const wall = document.querySelector(".wall");
  let spot = 0;
  wall.tabIndex = 0;
  wall.setAttribute("aria-describedby", "hint");
  at("hint").append(" Select one to see what happened in it.");
  const mark = on => {
    cells.forEach(cell => cell.classList.remove("at"));
    if (on) {
      const cell = cells[spot],
        area = cell.getBoundingClientRect();
      cell.classList.add("at");
      hint(describe(RUNS[spot]), area.right, area.bottom);
    } else at("tip").hidden = true;
  };
  wall.addEventListener("click", event => {
    const cell = event.target.closest(".boxes i");
    if (cell) {
      at("tip").hidden = true;
      openRun((spot = cell.run));
    }
  });
  wall.addEventListener("focus", () => {
    if (wall.matches(":focus-visible")) mark(true);
  });
  wall.addEventListener("blur", () => mark(false));
  document.addEventListener(
    "scroll",
    () => {
      if (cells[spot].classList.contains("at")) mark(true);
      else at("tip").hidden = true;
    },
    { passive: true, capture: true },
  );
  wall.addEventListener("keydown", event => {
    const row = RUNS.filter(run => run.agent === RUNS[0].agent).length,
      step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: row, ArrowUp: -row }[event.key];
    if (step && RUNS[spot + step]) {
      spot += step;
      mark(true);
      event.preventDefault();
    }
    if (event.key === "Enter") {
      event.preventDefault();
      openRun(spot);
    } // or the same key press would close it again
  });
}

// --- Start ---

function update() {
  const runs = chosen(),
    groups = byAgent(runs),
    totals = new Map([...groups].map(([agent, mine]) => [agent, total(mine)]));
  document.body.classList.toggle("part", !isWhole());
  for (const lead of document.querySelectorAll("#needs .lead, #pair .lead, #grid .lead")) lead.hidden = !isWhole();
  drawFilter();
  drawBoard(totals);
  drawMap(totals);
  drawRatio(groups);
  drawGrid(groups, totals);
  page = 0;
  drawList();
  for (const [name, value] of [
    ["sort", state.sort === "solved" ? "time" : state.sort],
    ["measure", state.figure],
    ["by", state.by],
  ])
    at(name).value = value;
  writeAddress();
}
function begin() {
  for (const name of ["pair", "grid", "runs"]) at(name).hidden = false;
  readAddress();
  const wanted = state.run;
  options(
    at("sort"),
    COSTS.map(([key, name]) => [key, name]),
    state.sort,
  );
  options(
    at("measure"),
    MEASURES.map(([key, name]) => [key, name]),
    state.figure,
  );
  options(
    at("by"),
    [
      ["tasks", "Tasks"],
      ["settings", "Model settings"],
    ],
    state.by,
  );
  for (const [name, key] of [
    ["sort", "sort"],
    ["base", "base"],
    ["measure", "figure"],
    ["by", "by"],
  ])
    at(name).addEventListener("change", () => {
      state[key] = at(name).value;
      if (key === "sort") state.down = "";
      update();
    });
  at("board").tHead.addEventListener("click", event => {
    const key = event.target.closest("[data-sort]")?.dataset.sort;
    if (key) {
      state.down = state.sort === key && !state.down ? "1" : "";
      state.sort = key;
      update();
    }
  });
  at("back").addEventListener("click", () => {
    page--;
    drawList();
  });
  at("next").addEventListener("click", () => {
    page++;
    drawList();
  });
  at("run").addEventListener("close", () => {
    state.run = "";
    document.body.append(at("tip"));
    at("tip").hidden = true;
    writeAddress();
  });
  at("run").addEventListener("click", event => {
    if (event.target === at("run")) at("run").close();
  });
  drawTools();
  update();
  watchHints();
  let wide = innerWidth;
  addEventListener("resize", () => {
    if (innerWidth !== wide) {
      wide = innerWidth;
      const groups = byAgent(chosen());
      drawMap(new Map([...groups].map(([agent, mine]) => [agent, total(mine)])));
      drawRatio(groups);
      reachable(at("gridtable").parentElement);
    }
  });
  addEventListener("hashchange", () => {
    readAddress();
    drawTools();
    update();
  });
  const run = RUNS.findIndex(each => each.id === wanted);
  if (run >= 0) openRun(run);
}
if (document.fonts?.ready) document.fonts.ready.then(begin);
else begin();
