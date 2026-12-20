"""Make the README figure from the six matched comparisons in summary.json."""
from pathlib import Path
import json
import sys


def render(data):
    names = {"pi":"Pi","goose":"Goose","opencode":"OpenCode","qwen-code":"Qwen Code",
             "deepseek":"DeepSeek","hermes":"Hermes","cline":"Cline","vibe":"Vibe"}
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="532" viewBox="0 0 1080 532">',
           '<title>LB1 client time in seconds, summed over 15 runs per cell</title>',
           '<desc>Pi leads four conditions. Goose leads two. Smaller numbers are faster.</desc>',
           '<rect width="1080" height="532" rx="14" fill="#102e36"/>',
           '<g font-family="system-ui, sans-serif" fill="#ffffff">',
           '<text x="30" y="46" font-size="26" font-weight="700">Client time by model and effort</text>',
           '<text x="30" y="75" font-size="17" fill="#c6dcdd">Seconds for 15 tasks per cell. The fastest client in each column is highlighted.</text>']
    for i, label in enumerate(names.values()):
        svg.append(f'<text x="30" y="{188+41*i}" font-size="19">{label}</text>')
    for m,model in enumerate(["qwen4","qwen38"]):
        start = 173+443*m
        label = "Qwen4" if m==0 else "Qwen3.8"
        svg.append(f'<text x="{start+213}" y="111" text-anchor="middle" fill="#92ddc9" font-size="20" font-weight="700">{label}</text>')
        for i,effort in enumerate(["low", "medium" if m else "high", "xhigh"]):
            x = start+143*i
            svg.append(f'<text x="{x+69}" y="141" text-anchor="middle" font-size="17">{effort}</text>')
            times = {r["harness"]:r["harness_us"]/1e6 for r in data["by_setup"]
                     if (r["model"],r["effort"])==(model,effort)}
            for j,h in enumerate(names):
                y = 163+41*j
                win = times[h]==min(times.values())
                fill,fg = ("#92ddc9","#0f3139") if win else ("#203f49","#ffffff")
                svg.append(f'<rect x="{x}" y="{y}" width="138" height="35" rx="5" fill="{fill}"/>')
                svg.append(f'<text x="{x+69}" y="{y+25}" text-anchor="middle" font-size="19" font-weight="{700 if win else 400}" fill="{fg}">{times[h]:.1f}</text>')
    svg += ['<text x="30" y="516" font-size="15" fill="#c6dcdd">AI Box   /   LB1 v1   ·   720 runs   ·   Includes holds, excludes model reloads</text>', '</g></svg>']
    return "\n".join(svg)+"\n"


if __name__=="__main__":
    Path(sys.argv[2]).write_text(render(json.loads(Path(sys.argv[1]).read_bytes())),encoding="utf-8")
