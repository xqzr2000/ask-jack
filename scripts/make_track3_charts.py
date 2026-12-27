"""Draw the CS336 Track 3 visuals in info/cs336/assets/ from recorded results.

Every number below is copied from Stanford-CS336-Llama-Adaptation
(docs/Learning-Progress.md and docs/cloud-walker-Modal.md, December 20, 2026).
Matplotlib is not a project dependency, so run it like this:

    uv run --with matplotlib python scripts/make_track3_charts.py

Pass --font-dir with Plus Jakarta Sans .ttf files to match the site's typeface.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

OUT_DIR = Path(__file__).resolve().parents[1] / "info" / "cs336" / "assets"

INK, MUTED, GRID = "#241b15", "#66564a", "#e9e1d7"
ACCENT, BLUE, TRACK = "#b85828", "#1f7fb0", "#efe5d8"

CORE_RUN, CORE_GPT2_XL = 0.2584, 0.256525
CORE_SPREAD, CORE_MEAN = (0.251, 0.268), 0.257

COST_PRETRAIN, COST_CHAT, COST_CAP = 126.64, 29.46, 300.0

CHAT_TASKS = ["ARC-Easy", "ARC-Challenge", "MMLU", "HumanEval", "GSM8K"]
CHAT_SFT = [60.8, 47.2, 34.2, 11.0, 4.2]
CHAT_DPO = [60.6, 45.8, 35.4, 11.0, 1.4]


def new_figure(title: str, subtitle: str):
    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=240)
    fig.subplots_adjust(left=0.055, right=0.945, top=0.76, bottom=0.2)
    fig.text(0.055, 0.915, title, fontsize=15, fontweight="bold", color=INK)
    fig.text(0.055, 0.845, subtitle, fontsize=11, color=MUTED)
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0, labelsize=11, labelcolor=MUTED)
    return fig, ax


def save(fig, name: str) -> None:
    fig.savefig(OUT_DIR / name, facecolor="white")
    plt.close(fig)
    print(f"wrote {name}")


def draw_core() -> None:
    fig, ax = new_figure("Level with GPT-2 XL on DCLM CORE", "One run, scored on all 22 tasks. Higher is better.")
    ax.set_xlim(0.2485, 0.2705)
    ax.set_ylim(-0.6, 2.75)
    ax.set_yticks([])
    ax.set_xticks([0.250, 0.255, 0.260, 0.265, 0.270])
    ax.grid(axis="x", color=GRID, linewidth=1)
    ax.set_axisbelow(True)

    ax.plot([CORE_GPT2_XL] * 2, [0.12, 2.3], color=INK, linewidth=1.6, linestyle=(0, (4, 3)))
    ax.text(CORE_GPT2_XL, 2.42, "GPT-2 XL  0.2565", fontsize=11.5, color=INK, ha="center", fontweight="semibold")

    ax.plot([CORE_RUN], [1.55], "o", markersize=15, color=ACCENT, markeredgecolor="white", markeredgewidth=2)
    ax.text(CORE_RUN + 0.0007, 1.55, "Track 3 model  0.2584", fontsize=13, color=INK, va="center", fontweight="bold")

    ax.plot(CORE_SPREAD, [0.45] * 2, color="#cdbba6", linewidth=11, solid_capstyle="butt")
    ax.plot([CORE_MEAN], [0.45], "o", markersize=8, color="white", markeredgecolor=MUTED, markeredgewidth=1.6)
    ax.text(CORE_SPREAD[0], -0.13, "nanochat, 7 runs of the same recipe: 0.251 to 0.268, mean 0.257",
            fontsize=10.5, color=MUTED, va="center", bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})
    save(fig, "track3_core.png")


def draw_cost() -> None:
    total = COST_PRETRAIN + COST_CHAT
    fig, ax = new_figure(f"USD {total:.2f} of a USD {COST_CAP:.0f} cap", "All Track 3 charges on Modal, before a USD 30 credit.")
    ax.set_xlim(0, COST_CAP)
    ax.set_ylim(-1.15, 1.35)
    ax.set_yticks([])
    ax.set_xticks([0, 100, 200, 300])
    ax.set_xticklabels(["USD 0", "100", "200", "300 cap"])
    ax.get_xticklabels()[0].set_ha("left")
    ax.get_xticklabels()[-1].set_ha("right")

    ax.barh(0, COST_CAP, height=0.62, color=TRACK)
    ax.barh(0, COST_PRETRAIN, height=0.62, color=ACCENT)
    ax.barh(0, COST_CHAT, left=COST_PRETRAIN, height=0.62, color=BLUE, edgecolor="white", linewidth=2)

    ax.text(0, 0.78, "Data, tests and pretraining", fontsize=11, color=MUTED)
    ax.text(0, 0.47, f"USD {COST_PRETRAIN:.2f}", fontsize=13, color=INK, fontweight="bold")
    ax.text(COST_PRETRAIN, -0.55, "Chat models (SFT, DPO)", fontsize=11, color=MUTED)
    ax.text(COST_PRETRAIN, -0.86, f"USD {COST_CHAT:.2f}", fontsize=13, color=INK, fontweight="bold")
    ax.text((total + COST_CAP) / 2, 0, f"USD {COST_CAP - total:.2f} under the cap", fontsize=11, color=MUTED,
            ha="center", va="center")
    save(fig, "track3_cost.png")


def draw_chat() -> None:
    fig, ax = new_figure("SFT scored higher than DPO overall", "ChatCORE tasks, % correct. Gaps of about 3 points are noise.")
    fig.subplots_adjust(left=0.235, top=0.74, bottom=0.05)
    height = 0.36
    for i, (sft, dpo) in enumerate(zip(CHAT_SFT, CHAT_DPO, strict=True)):
        ax.barh(i - 0.2, sft, height=height, color=ACCENT, label="SFT (ChatCORE 0.2096)" if i == 0 else None)
        ax.barh(i + 0.2, dpo, height=height, color=BLUE, label="DPO (ChatCORE 0.2029)" if i == 0 else None)
        ax.text(sft + 0.8, i - 0.2, f"{sft:.1f}", fontsize=10.5, color=INK, va="center")
        ax.text(dpo + 0.8, i + 0.2, f"{dpo:.1f}", fontsize=10.5, color=INK, va="center")
    ax.set_yticks(range(len(CHAT_TASKS)), CHAT_TASKS)
    ax.set_xticks([])
    ax.set_xlim(0, 68)
    ax.invert_yaxis()
    ax.legend(loc="lower right", frameon=False, fontsize=11, labelcolor=INK, handlelength=1, handleheight=1)
    save(fig, "track3_chat.png")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--font-dir", type=Path, help="Folder with Plus Jakarta Sans .ttf files")
    args = parser.parse_args()
    if args.font_dir:
        for path in sorted(args.font_dir.glob("*.ttf")):
            font_manager.fontManager.addfont(path)
        plt.rcParams["font.family"] = ["Plus Jakarta Sans", "DejaVu Sans"]
    draw_core()
    draw_cost()
    draw_chat()


if __name__ == "__main__":
    main()
