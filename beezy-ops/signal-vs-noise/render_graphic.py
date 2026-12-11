#!/usr/bin/env python3
"""Render beezy's Signal vs. Noise infographic from values.json (verified numbers only). v2 layout."""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = "/home/hatch/workspace/beezy/signal-vs-noise"
vals = json.load(open(f"{HERE}/values.json"))
T = vals["targets"]["points_per_minute"]

ROWS = [
    ("ppm", "Points per minute", "results"),
    ("ppg", "Points per game", "results"),
    ("poss_used_per_min", "Possessions used", "volume"),
    ("fga_per_min", "Shot attempts per minute", "volume"),
    ("pts_last5_ppg", "Points, last 5 games", "form"),
    ("fta_per_min", "Free throw attempts", "volume"),
    ("mpg", "Minutes per game", "role"),
    ("pts_final_game", "Points, final game", "form"),
    ("start_rate", "Start rate", "role"),
    ("ast_per_min", "Assists per minute", "role"),
    ("ft_pct", "Free throw %", "results"),
    ("fga3_per_min", "3-point attempts", "volume"),
    ("ts_pct", "True shooting %", "results"),
    ("fg3_pct", "3-point %", "results"),
    ("fg_pct", "Field goal %", "results"),
    ("home_road_split", "Home/road split", "form"),
    ("fg3a_rate", "3-point attempt rate", "profile"),
]
CAT_COLOR = {"results": "#FFD23F", "volume": "#4DA3FF", "profile": "#3ED598",
             "role": "#E8EEF7", "form": "#FF7BAC"}
CAT_LABEL = {"results": "Results", "volume": "Shot volume", "profile": "Shot profile",
             "role": "Role", "form": "Form & splits"}

data = []
for key, name, cat in ROWS:
    d = T[key]
    data.append({"key": key, "name": name, "cat": cat,
                 "predicts": d["predicts"], "repeats": d["repeats"]})
data.sort(key=lambda r: -r["predicts"])
for i, r in enumerate(data, 1):
    r["rank"] = i

BG = "#0A1322"
PANEL = "#0F1B31"
EDGE = "#22314E"
TEXT = "#E8EEF7"
MUTED = "#8FA3BF"
BAR = "#57B6FF"

fig = plt.figure(figsize=(10, 14.6), dpi=200)
fig.patch.set_facecolor(BG)

# ---------- header ----------
fig.text(0.055, 0.968, "BEEZY RESEARCH  ·  2024-25 → 2025-26 STUDY",
         color=MUTED, fontsize=10.5, fontweight="bold", va="top")
fig.text(0.055, 0.952, "SCORING SIGNAL VS. NOISE", color=TEXT,
         fontsize=30, fontweight="bold", va="top")
fig.text(0.055, 0.926,
         "Which 2024-25 stats called scoring in 2025-26, and which held steady",
         color="#C7D3E6", fontsize=12.5, va="top")
lx = 0.055
for cat in ["results", "volume", "profile", "role", "form"]:
    fig.text(lx, 0.906, "●", color=CAT_COLOR[cat], fontsize=12, va="center")
    fig.text(lx + 0.020, 0.906, CAT_LABEL[cat], color=MUTED, fontsize=9.5, va="center")
    lx += 0.020 + 0.0115 * len(CAT_LABEL[cat]) + 0.030

# ---------- scatter ----------
ax = fig.add_axes([0.075, 0.482, 0.885, 0.398])
ax.set_facecolor(PANEL)
ax.set_xlim(-0.22, 1.02)
ax.set_ylim(-0.03, 1.05)
for s in ax.spines.values():
    s.set_color(EDGE)
ax.tick_params(colors=MUTED, labelsize=9)
ax.set_xlabel("Predicts next-season points per minute →", color=MUTED, fontsize=11, labelpad=6)
ax.set_ylabel("Repeats year to year ↑", color=MUTED, fontsize=11)
med_x = sorted(r["predicts"] for r in data)[len(data) // 2]
med_y = sorted(r["repeats"] for r in data)[len(data) // 2]
ax.axvline(med_x, color=MUTED, lw=0.8, ls=(0, (4, 4)), alpha=0.55)
ax.axhline(med_y, color=MUTED, lw=0.8, ls=(0, (4, 4)), alpha=0.55)
ax.text(-0.19, 1.015, "STEADY, WEAKER LINK", color=MUTED, fontsize=8.5, fontweight="bold")
ax.text(0.99, 1.015, "STEADY & PREDICTIVE", color=MUTED, fontsize=8.5,
        fontweight="bold", ha="right")
ax.text(-0.19, 0.79, "BELOW MEDIAN ON BOTH", color=MUTED, fontsize=8.5, fontweight="bold")
ax.text(0.99, 0.015, "PREDICTIVE, LESS STABLE", color=MUTED, fontsize=8.5,
        fontweight="bold", ha="right")

NUDGE = {
    "ppm": (0.865, 0.865),
    "ppg": (0.805, 0.905),
    "poss_used_per_min": (0.925, 0.755),
    "fga_per_min": (0.765, 0.765),
    "fta_per_min": (0.700, 0.885),
    "pts_last5_ppg": (0.770, 0.660),
    "ast_per_min": (0.475, 0.925),
    "fga3_per_min": (0.335, 0.925),
    "fg3a_rate": (-0.105, 0.955),
    "fg_pct": (0.035, 0.865),
}
LABEL_OFF = {
    "ppm": (0, -0.057, "center"),
    "ppg": (0.03, 0.015, "left"),
    "poss_used_per_min": (0, -0.058, "center"),
    "fga_per_min": (-0.03, -0.01, "right"),
    "fta_per_min": (-0.03, 0.01, "right"),
    "pts_last5_ppg": (0.035, 0.0, "left"),
    "mpg": (-0.015, -0.060, "center"),
    "pts_final_game": (0.035, 0.0, "left"),
    "start_rate": (0.035, 0.0, "left"),
    "ast_per_min": (0.03, 0.01, "left"),
    "ft_pct": (0, -0.058, "center"),
    "fga3_per_min": (-0.03, 0.005, "right"),
    "ts_pct": (0.035, 0.0, "left"),
    "fg3_pct": (0.035, 0.0, "left"),
    "fg_pct": (-0.03, 0.01, "right"),
    "home_road_split": (0.035, 0.0, "left"),
    "fg3a_rate": (0.03, 0.005, "left"),
}
for r in data:
    x, y = NUDGE.get(r["key"], (r["predicts"], r["repeats"]))
    c = CAT_COLOR[r["cat"]]
    ax.scatter([x], [y], s=430, facecolor=c, edgecolor="#0A1322", linewidth=1.2, zorder=5)
    num_color = "#0A1322" if r["cat"] in ("results", "profile", "role") else "white"
    ax.text(x, y, str(r["rank"]), color=num_color, fontsize=9.5, fontweight="bold",
            ha="center", va="center", zorder=6)
    dx, dy, ha = LABEL_OFF[r["key"]]
    ax.text(x + dx, y + dy, r["name"], color="#C7D3E6", fontsize=9.3,
            ha=ha, va="center", zorder=4)
ax.set_clip_on(True)

# ---------- sorted table ----------
fig.text(0.055, 0.452, "SORTED BY HOW WELL IT PREDICTS", color=TEXT,
         fontsize=14.5, fontweight="bold", va="top")
fig.text(0.945, 0.452, "gaps under about 0.10 are within noise", color=MUTED,
         fontsize=9, va="top", ha="right")
tax = fig.add_axes([0.045, 0.178, 0.91, 0.252])
tax.set_xlim(0, 1)
tax.set_ylim(0, 1)
tax.axis("off")
tax.add_patch(Rectangle((0, 0), 1, 1, facecolor=PANEL, edgecolor=EDGE, lw=1))
tax.text(0.335, 0.955, "PREDICTS", color=MUTED, fontsize=8, fontweight="bold")
tax.text(0.435, 0.955, "REPEATS", color=MUTED, fontsize=8, fontweight="bold")
tax.text(0.835, 0.955, "PREDICTS", color=MUTED, fontsize=8, fontweight="bold")
tax.text(0.935, 0.955, "REPEATS", color=MUTED, fontsize=8, fontweight="bold")

def draw_row(r, x0, y):
    c = CAT_COLOR[r["cat"]]
    tax.scatter([x0 + 0.014], [y], s=300, facecolor=c, edgecolor="none",
                clip_on=False, zorder=5)
    num_color = "#0A1322" if r["cat"] in ("results", "profile", "role") else "white"
    tax.text(x0 + 0.014, y, str(r["rank"]), color=num_color, fontsize=7.5,
             fontweight="bold", ha="center", va="center", zorder=6)
    tax.text(x0 + 0.034, y, r["name"], color=TEXT, fontsize=9.3, va="center")
    bw = max(r["predicts"], 0) / 1.0 * 0.095
    if bw > 0.001:
        tax.add_patch(Rectangle((x0 + 0.225, y - 0.011), bw, 0.022,
                                facecolor=BAR, edgecolor="none"))
    tax.text(x0 + 0.335, y, f"{r['predicts']:.2f}",
             color=TEXT, fontsize=9.3, fontweight="bold", va="center")
    tax.text(x0 + 0.435, y, f"{r['repeats']:.2f}", color=MUTED, fontsize=9.3, va="center")

for i, r in enumerate(data[:9]):
    draw_row(r, 0.018, 0.885 - i * 0.098)
for i, r in enumerate(data[9:]):
    draw_row(r, 0.518, 0.885 - i * 0.098)

# ---------- extension band ----------
R = vals["targets"]["rebounds_per_minute"]["reb_per_min"]
A = vals["targets"]["assists_per_minute"]["ast_per_min"]
fig.text(0.055, 0.148, "BEYOND SCORING — THE SAME TEST ON OUR PROP TARGETS",
         color=TEXT, fontsize=11.5, fontweight="bold", va="top")
fig.text(0.055, 0.128,
         f"Rebounds per minute is the steadiest stat in the study: predicts {R['predicts']:.2f}, repeats {R['repeats']:.2f}.",
         color="#C7D3E6", fontsize=10.5, va="top")
fig.text(0.055, 0.110,
         f"Assists per minute: predicts {A['predicts']:.2f}, repeats {A['repeats']:.2f}.",
         color="#C7D3E6", fontsize=10.5, va="top")

# ---------- footer ----------
fig.text(0.055, 0.082,
         "Predicts = correlation of a 2024-25 stat with 2025-26 points per minute. Repeats = the stat's correlation with itself,\n"
         "2024-25 to 2025-26 (1.00 perfect, 0 none). 190 players with 1,000+ regular-season minutes in both seasons, computed\n"
         "from beezy's own game logs. Field goal % repeats at 0.84 but predicts 0.01; the home/road split is noise on both axes.",
         color=MUTED, fontsize=8.8, va="top", linespacing=1.5)
fig.text(0.055, 0.030,
         "Five stats from the original study (drives, touches, rim share, open shot share, mid-range share) need tracking data\n"
         "and cannot be computed from box scores. Overlapping dots are nudged apart; the table holds the exact values.",
         color=MUTED, fontsize=8.8, va="top", linespacing=1.5)
fig.text(0.945, 0.030, "beezy.fyi", color=BAR, fontsize=11, fontweight="bold",
         va="top", ha="right")

fig.savefig(f"{HERE}/signal-vs-noise-beezy.png", facecolor=BG)
print("saved v2")
