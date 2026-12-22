"""
STEP 8  -  THE TABLES AND THE FIGURE
====================================

The question
    What do the tables of results and the figure of the paper show?

What this step makes
    paper/tables/small_example.tex       Table 2   orders and random runs of the small example
    paper/tables/constructed_runs.tex    Table 4   runs made by simple rules
    paper/tables/completion.tex          Table 6   random runs by opening stock
    paper/tables/steam.tex               Table 7   the steam rule in random runs
    paper/tables/pure_net.tex            Table 8   year-plan net against pure net
    paper/figures/quarter_weeks.pdf      Figure 2  completion at every quarter week of stock

    paper/tables/made_from_the_results.txt         the fingerprint of the results that the tables were made from

    (Tables 1, 3 and 5 and Figure 1 hold no results. They are typed in the text.)

How a table is written
    Each table is a list of lines of LaTeX. A line of the table is its cells
    joined by " & " and ended by "\\\\". Step 10 puts each table into the text
    at the mark %%TABLE:name%%.

Reads      the result files of steps 1 to 6 (see shared.read_the_results)
Writes     the files above
Run it     python code/step8_tables_and_figure.py      (1 second)
Paper      Sections 2, 6.4 and 8
"""
import matplotlib
matplotlib.use("Agg")                     # draw into files, without a window
import matplotlib.pyplot as plt

from shared import (PAPER, read_the_results, fingerprint_of_the_results, run_of, replay_of, groups_of,
                    weeks_as_text, with_commas, percent_with_range, as_latex, start_of_step, end_of_step)
from list_of_experiments import QUARTER_WEEKS_FROM_1_TO_30, QUARTER_WEEKS_FROM_1_TO_51_75

TABLES = PAPER / "tables"
FIGURES = PAPER / "figures"


def number(value):
    """1400 -> '1{,}400' (a whole number, written for LaTeX)."""
    return as_latex(with_commas(value))


def line(cells):
    """One line of a LaTeX table."""
    return " & ".join(cells) + "\\\\"


def write_table(name, lines):
    TABLES.mkdir(parents=True, exist_ok=True)
    path = TABLES / (name + ".tex")
    path.write_text("\n".join(lines) + "\n")
    return path


# ======================================================================
# TABLE 2.  THE SMALL EXAMPLE
# ======================================================================

def table_of_the_small_example(results):
    stocks_in_the_table = [(3, 3, 4), (4, 4, 5), (6, 6, 8), (9, 9, 12), (10, 10, 9), (10, 10, 10), (10, 10, 13)]
    lines = [
        "\\begin{tabular}{@{}ccrrrrl@{}}",
        "\\toprule",
        "Opening stock & Batches & \\multicolumn{3}{c}{Orders that} & Random runs & Property\\\\",
        "\\cmidrule(lr){3-5}",
        "(crops, goods, power) & of use & complete & deadlock & are not allowed & that complete & of the net\\\\",
        "\\midrule",
    ]
    for stock in stocks_in_the_table:
        row = results["small_example"][stock]
        lines.append(line([
            "$(%d,%d,%d)$" % stock,
            row["batches_of_use"] or "--",
            number(row["orders_that_complete"]),
            number(row["orders_that_reach_a_deadlock"]),
            number(row["orders_that_are_not_allowed"]),
            "%.0f\\%%" % float(row["random_runs_that_complete_percent"]),
            row["property_of_the_net"],
        ]))
    lines += ["\\bottomrule", "\\end{tabular}"]
    return write_table("small_example", lines)


# ======================================================================
# TABLE 4.  CONSTRUCTED RUNS
# ======================================================================

def table_of_constructed_runs(results):
    rounds = run_of(results, "rounds", "year_plan_80", 1)
    steam_last = replay_of(results, "electricity_first_steam_last", "year_plan_80", 48.3)
    water_last = replay_of(results, "water_supply_last", "year_plan_80", 51.85)
    stocks = QUARTER_WEEKS_FROM_1_TO_51_75          # Water supply last was also run at each of these stocks

    lines = [
        "\\begin{tabularx}{\\textwidth}{@{}>{\\raggedright\\arraybackslash}p{0.36\\textwidth}rL@{}}",
        "\\toprule",
        "Rule & $w$ (weeks) & Result\\\\",
        "\\midrule",
        line(["Rounds: every import delivery once, then every industry once, 52 times",
              "1",
              "Completes the year (%s firings)" % number(rounds["firings_of_a_completed_run"])]),
        line(["Electricity whenever it is enabled; Steam last",
              "48.3",
              "Deadlock after %s firings: Steam has %s batches left and needs %s units of steam; %s are in stock" % (
                  number(steam_last["firings"]), steam_last["batches_left_of_the_last_industry"],
                  number(steam_last["it_needs_of_its_own_product"]), number(steam_last["in_stock_of_its_own_product"]))]),
        line(["Water supply last",
              "51.85",
              "Deadlock after %s firings: every other transition has fired all of its batches; "
              "Water supply has %s batches left and needs %s units of its product; %s are in stock" % (
                  number(water_last["firings"]), water_last["batches_left_of_the_last_industry"],
                  number(water_last["it_needs_of_its_own_product"]), number(water_last["in_stock_of_its_own_product"]))]),
        line(["Water supply last, at every quarter week of stock",
              "%s to %s" % (weeks_as_text(stocks[0]), weeks_as_text(stocks[-1])),
              "Deadlock at each of the %d stocks" % len(stocks)]),
        "\\bottomrule",
        "\\end{tabularx}",
    ]
    return write_table("constructed_runs", lines)


# ======================================================================
# TABLE 6.  COMPLETION BY STOCK
# ======================================================================

def table_of_completion(results):
    one_week_in_trillion_pesos = results["plan_facts"]["80"]["one_week_of_stock_trillion_pesos"]
    lines = [
        "\\begin{tabular}{@{}rrrcrc@{}}",
        "\\toprule",
        "& & \\multicolumn{2}{c}{80 sectors} & \\multicolumn{2}{c}{240 sectors}\\\\",
        "\\cmidrule(lr){3-4}\\cmidrule(l){5-6}",
        "$w$ & Stock & Deadlocks & Completed [range] & Deadlocks & Completed [range]\\\\",
        "\\midrule",
    ]
    for weeks in [1, 2, 4, 9, 13, 17, 22, 26, 35, 52]:
        cells = [weeks_as_text(weeks), "%.2f" % (weeks * one_week_in_trillion_pesos)]
        for net in ("year_plan_80", "year_plan_240"):
            row = run_of(results, "completion_by_stock", net, weeks)
            cells.append(number(row["stopped"]))
            cells.append(as_latex(percent_with_range(row["completed"], row["runs"])))
        lines.append(line(cells))
    lines += ["\\bottomrule", "\\end{tabular}"]
    return write_table("completion", lines)


# ======================================================================
# TABLE 7.  THE STEAM RULE IN RANDOM RUNS
# ======================================================================

# The stocks of the table, each with the group of experiments that its runs come from.
STOCKS_OF_THE_STEAM_TABLE = [
    (13, "completion_by_stock"),
    (16.75, "steam_ranges"),
    (19.5, "steam_ranges"),
    (23.25, "steam_ranges"),
    (26, "rare_deadlocks"),
    (26.95, "steam_ranges"),
    (29.75, "steam_ranges"),
]


def chance_as_text(chance_in_percent):
    """14.18 -> '14.2',  0.487 -> '0.49',  0.0765 -> '0.076' (more decimals for small chances)."""
    if chance_in_percent >= 1:
        return "%.1f" % chance_in_percent
    if chance_in_percent >= 0.1:
        return "%.2f" % chance_in_percent
    return "%.3f" % chance_in_percent


def table_of_the_steam_rule(results):
    lines = [
        "\\begin{tabular}{@{}rrrrrrc@{}}",
        "\\toprule",
        "$w$ & Electricity ahead & Units & Chance $P_k$ & Random & Held by & Share held by steam\\\\",
        "(weeks) & by $k$ batches & left over & (Equation~\\ref{eq:chance}) & runs & steam & [range]\\\\",
        "\\midrule",
    ]
    for weeks, group in STOCKS_OF_THE_STEAM_TABLE:
        rule = results["steam_by_stock"][weeks_as_text(weeks)]
        experiment = run_of(results, group, "year_plan_80", weeks)
        held_by_steam = groups_of(results, group, "year_plan_80", weeks)["runs_held_by_steam"]
        lines.append(line([
            weeks_as_text(weeks),
            rule["whole_batches_of_electricity_k"],
            number(rule["tokens_left_over_r"]),
            chance_as_text(float(rule["chance_of_a_deadlock_at_steam_percent"])) + "\\%",
            number(experiment["runs"]),
            number(held_by_steam),
            as_latex(percent_with_range(held_by_steam, experiment["runs"])),
        ]))
    lines += ["\\bottomrule", "\\end{tabular}"]
    return write_table("steam", lines)


# ======================================================================
# TABLE 8.  YEAR-PLAN NET AGAINST PURE NET
# ======================================================================

def table_of_the_pure_net(results):
    lines = [
        "\\begin{tabular}{@{}rcccc@{}}",
        "\\toprule",
        "& \\multicolumn{2}{c}{80 sectors} & \\multicolumn{2}{c}{240 sectors}\\\\",
        "\\cmidrule(lr){2-3}\\cmidrule(l){4-5}",
        "$w$ (weeks) & Year-plan net & Pure net & Year-plan net & Pure net\\\\",
        "\\midrule",
    ]
    columns = [("completion_by_stock", "year_plan_80"), ("pure_net", "pure_80"),
               ("completion_by_stock", "year_plan_240"), ("pure_net", "pure_240")]
    for weeks in [1, 2, 4, 9, 13, 17, 26]:
        cells = [weeks_as_text(weeks)]
        for group, net in columns:
            row = run_of(results, group, net, weeks)
            cells.append(as_latex(percent_with_range(row["completed"], row["runs"])))
        lines.append(line(cells))
    lines += ["\\bottomrule", "\\end{tabular}"]
    return write_table("pure_net", lines)


# ======================================================================
# FIGURE 2.  COMPLETION AT EVERY QUARTER WEEK OF STOCK
# ======================================================================

# Colors: blue for the line, orange for the stocks inside a range, greys for text and grid.
BLUE, ORANGE = "#257de0", "#f47230"
INK, LIGHT_INK, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


# In Figure 2, a diamond gets a label with its stock if its share is below this number of percent.
# The caption of the figure in paper/text_part3.tex says the same number.
LABEL_THE_DIAMONDS_BELOW = 99


def figure_of_quarter_weeks(results):
    points_outside, points_inside = [], []             # (weeks, share completed in percent)
    for weeks in QUARTER_WEEKS_FROM_1_TO_30:
        row = run_of(results, "every_quarter_week", "year_plan_80", weeks)
        point = (weeks, 100 * row["completed"] / row["runs"])
        if results["steam_by_stock"][weeks_as_text(weeks)]["inside_a_range"] == "yes":
            points_inside.append(point)
        else:
            points_outside.append(point)

    plt.rcParams.update({
        "font.size": 9, "axes.edgecolor": AXIS, "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": LIGHT_INK, "ytick.color": LIGHT_INK, "axes.linewidth": 0.8, "pdf.fonttype": 42,
        "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    })
    figure, axes = plt.subplots(figsize=(6.2, 3.3))

    axes.plot([weeks for weeks, share in points_outside], [share for weeks, share in points_outside],
              color=BLUE, linewidth=1.6, marker="o", markersize=2.6,
              label="Stocks outside the ranges of the steam rule")
    axes.plot([weeks for weeks, share in points_inside], [share for weeks, share in points_inside],
              color=ORANGE, linestyle="none", marker="D", markersize=6,
              markeredgecolor="white", markeredgewidth=0.8, label="Stocks inside a range")
    for weeks, share in points_inside:
        if share < LABEL_THE_DIAMONDS_BELOW:           # label the diamonds that stand clear of the line
            axes.annotate(weeks_as_text(weeks), (weeks, share), textcoords="offset points",
                          xytext=(6, -3), fontsize=8, color=LIGHT_INK)

    axes.set_xlabel("Opening stock (weeks of intermediate use)")
    axes.set_ylabel("Random runs that complete the year (%)")
    axes.set_xlim(0, 30.5)
    axes.set_xticks(range(0, 31, 5))
    axes.set_ylim(0, 103)
    axes.set_yticks([0, 20, 40, 60, 80, 100])
    axes.grid(axis="y", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    axes.legend(loc="lower right")
    figure.tight_layout()

    FIGURES.mkdir(parents=True, exist_ok=True)
    path = FIGURES / "quarter_weeks.pdf"
    figure.savefig(path, metadata={"CreationDate": None})        # no date in the file: same run, same file
    plt.close(figure)
    return path


# ======================================================================
# MAIN
# ======================================================================

def main():
    start_of_step(8, "The tables and the figure",
                  "what do the tables of results and the figure show?")
    results = read_the_results()
    files = [
        table_of_the_small_example(results),
        table_of_constructed_runs(results),
        table_of_completion(results),
        table_of_the_steam_rule(results),
        table_of_the_pure_net(results),
        figure_of_quarter_weeks(results),
    ]
    # Not a table: it lets step 10 see whether the results have changed since the tables were made.
    made_from = TABLES / "made_from_the_results.txt"
    made_from.write_text(fingerprint_of_the_results() + "\n")
    end_of_step(files + [made_from])


if __name__ == "__main__":
    main()
