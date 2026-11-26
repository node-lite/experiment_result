import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = Path("/mnt/Data/xingkun/node-lite/ctdp_only")
OUT = BASE / "figures"
OUT.mkdir(exist_ok=True)
summary = json.load(open(BASE / "analysis" / "summary.json"))
amort = summary.get("amortization", [])
install_runs = [json.loads(l) for l in open(BASE / "install_runs.jsonl")] if (BASE / "install_runs.jsonl").exists() else []

methods = ["B0", "B1", "B2", "M"]
colors = {"B0": "#9e9e9e", "B1": "#1f77b4", "B2": "#ff7f0e", "M": "#d62728"}
labels = {"B0": "B0 Fresh", "B1": "B1 Native cache", "B2": "B2 Prewarm", "M": "M CTDP"}

# Figure 1: cumulative real time including offline preparation
main = {r["method"]: r for r in summary["main"]}
fig, ax = plt.subplots(figsize=(6.4, 4.0))
for m in methods:
    r = main.get(m)
    if not r:
        continue
    ys = [r["offline_prep_s"],
          r["offline_prep_s"] + r["round1_batch_s"],
          r["offline_prep_s"] + r["round1_batch_s"] + r["round2_batch_s"]]
    ax.plot([0, 1, 2], ys, marker="o", color=colors[m], label=labels[m])
ax.set_xlabel("Completed rounds (each round = all pilot profiles once)")
ax.set_ylabel("Cumulative wall-clock (s), including offline prep")
ax.set_xticks([0, 1, 2])
ax.grid(True, alpha=0.3)
ax.legend()
ax.set_title("Cumulative preparation cost including offline prep")
fig.tight_layout()
fig.savefig(OUT / "fig1_cumulative_time.png", dpi=180)
fig.savefig(OUT / "fig1_cumulative_time.svg")
plt.close(fig)

# Figure 2: install-to-ready latency distribution
data = {}
for r in install_runs:
    if r.get("phase") != "install":
        continue
    data.setdefault((r["method"], r["round"]), []).append(r.get("install_to_ready_ms", 0))
fig, ax = plt.subplots(figsize=(7.2, 4.2))
positions, values, ticklabels, cols = [], [], [], []
pos = 1
for m in methods:
    for rnd in (1, 2):
        vals = data.get((m, rnd), [])
        if not vals:
            continue
        positions.append(pos)
        values.append(vals)
        ticklabels.append(f"{m}\nr{rnd}")
        cols.append(colors[m])
        pos += 1
    pos += 0.6
bp = ax.boxplot(values, positions=positions, widths=0.6, patch_artist=True, showfliers=True)
for patch, c in zip(bp["boxes"], cols):
    patch.set_facecolor(c)
    patch.set_alpha(0.5)
ax.set_xticks(positions)
ax.set_xticklabels(ticklabels, fontsize=8)
ax.set_ylabel("Install-to-ready (ms, log scale)")
ax.set_yscale("log")
ax.grid(True, axis="y", alpha=0.3)
ax.set_title("Per-profile install-to-ready latency (10 pilot profiles)")
fig.tight_layout()
fig.savefig(OUT / "fig2_latency.png", dpi=180)
fig.savefig(OUT / "fig2_latency.svg")
plt.close(fig)
print("figures written", sorted(p.name for p in OUT.iterdir()))
