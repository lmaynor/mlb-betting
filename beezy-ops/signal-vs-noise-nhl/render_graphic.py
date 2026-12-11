#!/usr/bin/env python3
"""Render the beezy NHL signal-vs-noise graphic from values.json."""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

HERE = "/home/hatch/workspace/beezy/signal-vs-noise-nhl"
vals = json.load(open(f"{HERE}/values.json"))["targets"]
SK, GO, TM = vals["skaters"], vals["goalies"], vals["teams"]

# (label, target note, values-dict entry)
SECTIONS = [
    ("SKATERS · PRODUCTION AND SHOTS", [
        ("Points per game", "→ points", SK["pts_pg"]),
        ("Shot attempts per game", "→ shots on goal", SK["attempts_pg"]),
        ("Power-play points per game", "→ points", SK["ppp_pg"]),
        ("Close-range shots per game", "→ goals", SK["close_pg"]),
        ("Shots on goal per game", "→ goals", SK["sog_pg"]),
        ("Shooting %", "→ goals", SK["shoot_pct"]),
    ]),
    ("SKATERS · ROLE, STYLE AND NOISE", [
        ("Last 5 games' points", "→ points", SK["pts_last5_pg"]),
        ("Ice time per game", "→ points", SK["toi_pg"]),
        ("Home/road split", "→ points", SK["home_road_split"]),
        ("Plus-minus per game", "→ points", SK["pm_pg"]),
        ("Faceoff % (adapted)", "→ points", SK["fo_pct"]),
        ("Hits per game", "→ points", SK["hits_pg"]),
    ]),
    ("GOALIES · 39 WITH 25+ STARTS BOTH SEASONS", [
        ("Saves per start", "→ saves", GO["saves_per_start"]),
        ("Goals allowed per start", "→ goals allowed", GO["ga_per_start"]),
        ("Save %", "→ goals allowed", GO["save_pct"]),
    ]),
    ("TEAMS · ALL 32", [
        ("Goal differential per game", "→ itself", TM["goal_diff_pg"]),
        ("Shots allowed per game", "→ goal differential", TM["shots_allowed_pg"]),
    ]),
]

BG = "#12100e"
PANEL = "#1c1a17"
ORANGE = "#f26a1b"
BLUE = "#7db3e8"
TXT = "#f2ede6"
MUT = "#a89f92"

rows = []
for sec, items in SECTIONS:
    rows.append(("section", sec, None, None))
    for label, note, d in items:
        rows.append(("row", f"{label}  ", note, d))
N = len(rows)

fig, ax = plt.subplots(figsize=(10.6, 0.62 * N + 2.6))
fig.patch.set_facecolor(BG)
ax.set_facecolor(BG)

ax.text(0.0, N + 2.55, "NHL: which stats actually matter?", color=TXT,
        fontsize=21, fontweight="bold", ha="left", va="top")
ax.text(0.0, N + 1.72,
        "Do last season's numbers call this season's?  The beezy version, from our own banks.",
        color=MUT, fontsize=11.5, ha="left", va="top")
ax.legend(handles=[Patch(color=ORANGE, label="Predicts next season"),
                   Patch(color=BLUE, label="Repeats itself")],
          loc="upper right", bbox_to_anchor=(1.0, 1.055), frameon=False,
          labelcolor=TXT, fontsize=10.5)

for i, (kind, label, note, d) in enumerate(rows):
    y = N - 1 - i
    if kind == "section":
        ax.text(-1.28, y, label, color=ORANGE, fontsize=10.5,
                fontweight="bold", ha="left", va="center")
        continue
    ax.text(-1.28, y + 0.19, label, color=TXT, fontsize=11, ha="left", va="center")
    ax.text(-1.28, y - 0.24, note, color=MUT, fontsize=8.5, ha="left", va="center")
    for k, (key, color, dy) in enumerate((("predicts", ORANGE, 0.17),
                                          ("repeats", BLUE, -0.17))):
        v = d[key]
        ax.barh(y + dy, v, height=0.26, color=color, zorder=3)
        lab_x = v + 0.03 if v >= 0 else v - 0.03
        ha = "left" if v >= 0 else "right"
        ax.text(lab_x, y + dy, f"{v:.2f}", color=TXT, fontsize=9.5,
                ha=ha, va="center")

ax.axvline(0, color=MUT, lw=0.8, zorder=2)
ax.set_xlim(-1.3, 1.3)
ax.set_ylim(-1.3, N + 3.1)
ax.set_xticks([-1, -0.5, 0, 0.5, 1.0])
ax.set_xticklabels(["-1.00", "-0.50", "0", "0.50", "1.00"], color=MUT, fontsize=9)
ax.set_yticks([])
for s in ax.spines.values():
    s.set_visible(False)
ax.tick_params(length=0)

foot = ("Beezy version, from our own banks: 2024-25 stats vs 2025-26 outcomes, regular season, no prices. "
        "500 skaters (40+ games both seasons), 39 goalies (25+ starts both), all 32 teams.\n"
        "Predicts: how well last season's stat called this season's target. Repeats: how well the stat repeated itself. "
        "1.00 = perfect, 0 = no link. Close-range = shots within 20 feet.\n"
        "Faceoff % adapted: no bank records attempts, so it is the mean over games with at least one draw (n=176). "
        "The goalie sample is small: read the save % rows as no signal found, not a precise zero.")
ax.text(-1.28, -1.25, foot, color=MUT, fontsize=8.2, ha="left", va="top", wrap=True)

plt.tight_layout()
out = f"{HERE}/signal-vs-noise-nhl-beezy.png"
plt.savefig(out, dpi=200, facecolor=BG, bbox_inches="tight")
print("wrote", out)
