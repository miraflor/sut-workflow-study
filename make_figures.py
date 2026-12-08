# -*- coding: utf-8 -*-
"""
Figures of the second draft, made from the saved results (needs matplotlib).

Usage:  python make_figures.py

  figures/waits_9w.pdf       Figure 4: the graph of waits at 9 weeks (Part 3, 80 sectors): the
                             links "industry j waited for industry k" found in at least
                             WAIT_LINK_YEARS of the years, with the industries placed by level
  figures/completion_240.pdf Figure 5: completion and waiting by stock, 80 and 240 sectors (Part 1a)

Each figure is made only if its results exist (results80 and results, see settings.py).
"""
import csv

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt                     # noqa: E402

import settings                                     # noqa: E402

FIGURES = settings.FOLDER / "figures"
BLUE, ORANGE, GREY = "#1f6fd1", "#ef7d3c", "#9a9a9a"

# Shorter names for the figure (the full names are in data/tables80/industries.csv).
SHORT = {
    "Manufacture of food products": "Food products",
    "Manufacture of coke and refined petroleum products": "Coke and refined petroleum",
    "Manufacture of wood, bamboo, cane, rattan articles and related products": "Wood, bamboo, cane, rattan",
    "Manufacture of other non-metallic mineral products": "Other non-metallic minerals",
    "Manufacture of chemical and chemical products": "Chemical products",
    "Manufacture of paper and paper products": "Paper products",
    "Manufacture of basic metals": "Basic metals",
    "Manufacture of textiles": "Textiles",
    "Printing and reproduction of recorded media": "Printing",
    "Public Administration and Defense; Compulsory social security": "Public administration",
    "Sugarcane including muscovado sugar-making in the farm": "Sugarcane",
    "Coconut including copra": "Coconut",
    "Extraction of crude petroleum and natural gas": "Crude petroleum and natural gas",
    "Other agricultural crops, n.e.c.": "Other crops",
    "Support activities to agriculture, forestry and fishing": "Support to agriculture",
}


def read(file):
    with open(file, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def short(name):
    return SHORT.get(name, name)


def waits_graph(folder, file):
    """The kept links of one stock, with the industries placed by level (left: level 0)."""
    order = [r for r in read(folder / "order.csv") if r["in_graph"] == "True"]
    links = [r for r in read(folder / "links_waited_for.csv") if r["kept"] == "True"]
    level = {r["industry"]: int(r["level"]) for r in order}
    name = {r["industry"]: r["name"] for r in order}
    columns = {}
    for r in order:
        columns.setdefault(level[r["industry"]], []).append(r["industry"])
    # Order the industries in each column by the average height of their neighbours in the
    # column before (and then after), so that the arrows cross less.
    y = {}
    for lv in sorted(columns):
        y.update({c: i for i, c in enumerate(columns[lv])})
    for _ in range(6):
        for lv in sorted(columns):
            def height(c):
                nb = [y[l["waited_for"]] for l in links if l["industry"] == c and level[l["waited_for"]] < lv]
                nb += [y[l["industry"]] for l in links if l["waited_for"] == c and level[l["industry"]] > lv]
                return np.mean(nb) if nb else y[c]
            columns[lv].sort(key=height)
            top = max(len(v) for v in columns.values())
            for i, c in enumerate(columns[lv]):
                y[c] = (top - len(columns[lv])) / 2 + i
    gap = 3.0                                                       # distance between the columns
    fig, ax = plt.subplots(figsize=(7.0, 5.6))
    ax.set_xlim(-1.4, gap * max(columns) + 1.4)
    ax.set_ylim(max(y.values()) + 0.8, -1.6)                        # level 0 at the top left
    ax.axis("off")
    boxes = {}
    for c in level:
        label = short(name[c])
        if len(label) > 18:                                         # long names on two lines
            cut = label.rfind(" ", 0, len(label) // 2 + 6)
            label = label[:cut] + "\n" + label[cut + 1:]
        boxes[c] = ax.text(gap * level[c], y[c], label, ha="center", va="center", fontsize=7.2, zorder=4,
                           linespacing=0.95,
                           bbox=dict(boxstyle="round,pad=0.25", fc="#eef4fc", ec=BLUE, lw=0.6))
    most = max(int(l["years"]) for l in links)
    for l in links:                                                 # arrow: from the industry waited for
        a, b = boxes[l["waited_for"]], boxes[l["industry"]]
        ax.annotate("", xy=(0, 0.5), xycoords=b, xytext=(1, 0.5), textcoords=a,
                    arrowprops=dict(arrowstyle="-|>", color=GREY, lw=0.3 + 2.0 * int(l["years"]) / most,
                                    shrinkA=1, shrinkB=1, mutation_scale=6, alpha=0.85))
    for lv in sorted(columns):
        ax.text(gap * lv, -1.1, f"level {lv}", ha="center", fontsize=8, color="#444444")
    fig.tight_layout()
    fig.savefig(file)
    plt.close(fig)
    print(f"Saved {file}")


def completion(results80, results240, file):
    """Completion and waiting by stock, 80 and 240 sectors."""
    t80, t240 = read(results80 / "table2.csv"), read(results240 / "table2.csv")
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(6.2, 4.3), sharex=True,
                                      gridspec_kw=dict(height_ratios=[2.2, 1]))
    for rows, color, label, dx in [(t80, BLUE, "80 sectors", -0.35), (t240, ORANGE, "240 sectors", 0.35)]:
        w = np.array([float(r["weeks"]) for r in rows])
        share = np.array([float(r["share"]) for r in rows])
        low = np.array([float(r["low"]) for r in rows])
        high = np.array([float(r["high"]) for r in rows])
        top.errorbar(w + dx, 100 * share, yerr=[100 * (share - low), 100 * (high - share)], fmt="o", ms=4,
                     color=color, label=label, capsize=0, lw=1)
        bottom.plot(w, 100 * np.array([float(r["share_of_steps_blocked"]) for r in rows]), "o-", ms=3,
                    color=color, lw=1)
    top.set_ylabel("years completed")
    top.set_yticks([0, 25, 50, 75, 100])
    top.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    top.legend(frameon=False, fontsize=8, loc="lower right")
    bottom.set_ylabel("steps with a\nwaiting industry")
    bottom.set_yticks([0, 50, 100])
    bottom.set_yticklabels(["0%", "50%", "100%"])
    bottom.set_xlabel("opening stock, in weeks of intermediate use")
    bottom.set_xticks([0, 2, 4, 9, 13, 17, 22, 26, 35, 52])
    for ax in (top, bottom):
        ax.grid(axis="y", color="#e5e5e5", lw=0.6)
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(file)
    plt.close(fig)
    print(f"Saved {file}")


if __name__ == "__main__":
    results80 = settings.FOLDER / "results80"
    results240 = settings.FOLDER / "results"
    folder9 = results80 / "waits" / "batches52_grid9"
    if (folder9 / "order.csv").exists():
        waits_graph(folder9, FIGURES / "waits_9w.pdf")
    if (results80 / "table2.csv").exists() and (results240 / "table2.csv").exists():
        completion(results80, results240, FIGURES / "completion_240.pdf")
