"""
SHARED  -  the few things that several steps need
==================================================

This file does nothing when you run it. The steps import from it.

What is in it
    1. Folders          where the data, the results and the paper are
    2. The model        the numbers and names that never change (52 batches, ...)
    3. The plan         reading a plan that step 2 made; the opening stock
    4. Experiments      reading the results that step 4 made
    5. The z-test       the range of values that the test does not reject
    6. Number formats   "9284 of 10000" written as "92.8", "9,284", "92.8% [92.3, 93.3]"
    7. Small tools      reading and writing JSON files, messages on the screen, stopping with a reason

Words used everywhere in the code (the same words as in the paper)
    product, industry   the rows and the columns of the supply and use tables
    batch               1/52 of an industry's year: what it takes and what it adds
    plan                the batches of all industries, in whole numbers of tokens
    stock               how many tokens of each product there are now (the marking)
    opening stock       the stock at the start, measured in weeks of use
    run                 one way of firing the batches, one after another
    completed           the run fired every batch of the year
    stopped             the run ended early; with random runs this is a deadlock
    net                 one of four: 80 or 240 sectors, with or without self-loops
"""
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
import csv
import hashlib
import json
import math
import re

import numpy as np


# ======================================================================
# 1. FOLDERS
# ======================================================================

CODE = Path(__file__).resolve().parent      # the folder of this file
ROOT = CODE.parent                          # the repository
DATA = ROOT / "data"                        # the supply and use tables (CSV files)
RESULTS = ROOT / "results"                  # everything that the steps compute
PLANS = RESULTS / "plans"                   # step 2 writes here
RUNS = RESULTS / "runs"                     # step 4 writes here
PAPER = ROOT / "paper"                      # the text of the paper, its tables and its figure


# ======================================================================
# 2. THE MODEL
# ======================================================================

BATCHES_PER_YEAR = 52      # N in the paper: every industry fires 52 equal batches.
                           # A year has 52 weeks, so one batch has the size of one week of an industry's year.

# The study uses the tables with 80 sectors and with 240 sectors. Each version has its own folder of CSV files.
TABLE_FOLDERS = {
    "80": DATA / "tables80",       # 80 products and 80 industries (the main version)
    "240": DATA / "tables",        # PSA's 240 products and 240 industries (the check)
}

# Each version gives a net with self-loops and a net without them:
#   the year-plan net             every batch takes all its inputs, then adds all its outputs
#   the pure net                  the same, with the self-loops removed (paper, Section 6.6)
NETS = ["year_plan_80", "pure_80", "year_plan_240", "pure_240"]

# The paper names these industries in its constructed runs. They are found by
# their code in the tables, because their names differ between the versions.
# In both versions, product j and industry j have the same code.
NAMED_INDUSTRIES = {
    "80": {"Electricity": "49", "Steam": "50", "Water supply": "51",
           "Palay": "01", "Manufacture of food products": "27"},        # the last two: Section 8.3
    "240": {"Electricity": "172", "Steam": "173", "Water supply": "174"},
}


def sectors_of(net):
    """'year_plan_80' -> '80',  'pure_240' -> '240'."""
    return net.split("_")[-1]


# ======================================================================
# 3. THE PLAN
# ======================================================================

@dataclass
class Plan:
    """The plan of the year for one net, in whole numbers of tokens.

    Step 2 computes it from the tables. Rows are products, columns are industries.
    Example: takes[3, 7] = 120 means that one batch of industry 7 takes 120 tokens
    of product 3 out of the stock.
    """
    net: str
    takes: np.ndarray             # takes[i, j]: one batch of industry j takes this from product i   (paper: a~ij)
    adds: np.ndarray              # adds[i, j]:  one batch of industry j adds this to product i      (paper: b~ij)
    import_delivery: np.ndarray   # import_delivery[i]: one import delivery of product i             (paper: m~i)
    final_demand: np.ndarray      # final_demand[i]: left for final users, per batch                 (paper: f~i)
    week_of_use: np.ndarray       # week_of_use[i]: what all industries take of product i in one
                                  #                 batch each; this measures the opening stock      (paper: u_i)
    million_pesos_per_token: np.ndarray   # million_pesos_per_token[i]: the value of one token of
                                          # product i, in million pesos (the unit of the product)   (paper: s_i)
    product_names: list
    industry_names: list
    industry_codes: list

    @property
    def number_of_products(self):
        return self.takes.shape[0]

    @property
    def number_of_industries(self):
        return self.takes.shape[1]

    def industry_number(self, label):
        """The column of a named industry: plan.industry_number('Steam')."""
        code = NAMED_INDUSTRIES[sectors_of(self.net)][label]
        return self.industry_codes.index(code)


def plan_file(net, ending):
    """The path of a plan file: plan_file('pure_80', '.txt')."""
    return PLANS / (net + ending)


def load_plan(net):
    """Read the plan of one net (written by step 2)."""
    path = plan_file(net, ".npz")
    if not path.exists():
        stop("The plan " + path.name + " is missing. Run step 2 first:  python code/step2_build_the_plans.py")
    saved = np.load(path, allow_pickle=False)
    return Plan(
        net=net,
        takes=saved["takes"],
        adds=saved["adds"],
        import_delivery=saved["import_delivery"],
        final_demand=saved["final_demand"],
        week_of_use=saved["week_of_use"],
        million_pesos_per_token=saved["million_pesos_per_token"],
        product_names=[str(name) for name in saved["product_names"]],
        industry_names=[str(name) for name in saved["industry_names"]],
        industry_codes=[str(code) for code in saved["industry_codes"]],
    )


def opening_stock_of_one_product(week_of_use, weeks):
    """Equation 6 of the paper: a product starts with `weeks` weeks of its use,
    rounded up to a whole token.

    Example: steam has a week of use of 306,853 tokens. With 13 weeks of stock
    it starts with 13 x 306,853 = 3,989,089 tokens.

    The number is computed exactly, with fractions. Reason: a computer cannot
    hold 51.85 exactly as a floating-point number. It holds 51.85000000000000142,
    and "rounded up" would then give one token too many for some products.
    So the weeks are read as the decimal number that is written (51.85 = 5185/100).
    simulator.c reads the same text in the same way.
    """
    exact_weeks = Fraction(weeks_as_text(weeks))            # '51.85' -> 1037/20
    return math.ceil(exact_weeks * int(week_of_use))


def opening_stock(week_of_use, weeks):
    """The opening stock of every product, as a list of whole numbers."""
    return [opening_stock_of_one_product(use, weeks) for use in week_of_use]


def value_in_trillion_pesos(tokens, plan):
    """The value of some tokens of each product, in trillion pesos (1 trillion = 1,000,000 million)."""
    return float(np.asarray(tokens, dtype=float) @ plan.million_pesos_per_token) / 1e6


# ======================================================================
# 4. EXPERIMENTS
# ======================================================================
# One experiment = one call of the simulator = many runs of ONE net from ONE
# opening stock. list_of_experiments.py lists them. Step 4 writes one small file
# per experiment in results/runs/, and one table of all of them, all_runs.csv.

def weeks_as_text(weeks):
    """9.0 -> '9',  12.75 -> '12.75',  26.140625 -> '26.140625'."""
    return "%.10g" % weeks


def experiment_name(group, net, weeks):
    """The name of an experiment, used for its files:
    experiment_name('completion_by_stock', 'year_plan_80', 9)
        -> 'completion_by_stock__year_plan_80__9_weeks'."""
    return group + "__" + net + "__" + weeks_as_text(weeks) + "_weeks"


def read_csv(path):
    """A CSV table as a list of dictionaries, one per line. Every value is text."""
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def read_all_runs():
    """The table results/all_runs.csv as a dictionary: experiment name -> its row.

    The counts become whole numbers (runs, completed, stopped, ...).
    """
    path = RESULTS / "all_runs.csv"
    if not path.exists():
        stop("results/all_runs.csv is missing. Run step 4 first:  python code/step4_run_the_experiments.py")
    table = {}
    for row in read_csv(path):
        for column in ("runs", "seed", "completed", "stopped", "firings_of_a_completed_run"):
            row[column] = int(row[column])
        fewest = row["fewest_firings_in_a_stopped_run"]            # empty when no run stopped
        row["fewest_firings_in_a_stopped_run"] = int(fewest) if fewest else None
        row["weeks"] = float(row["weeks"])
        table[row["experiment"]] = row
    return table


# The small result files of steps 1 to 6. Steps 7 to 11 are made from them.
RESULT_FILES_OF_STEPS_1_TO_6 = ["small_example.csv", "plan_summary.json", "steam_and_water.json",
                                "steam_rule_by_stock.csv", "all_runs.csv", "replays.csv",
                                "groups_that_hold_a_run.json"]


def fingerprint_of_the_results():
    """A short code made from the content of the result files of steps 1 to 6.

    Step 7 stores it with its numbers, and step 8 with its tables. Steps 10 and
    11 compute it again. If it is not the same, the results have changed since
    the numbers and the tables were made, and the paper would quote old numbers.
    """
    digest = hashlib.sha256()
    for name in RESULT_FILES_OF_STEPS_1_TO_6:
        digest.update((RESULTS / name).read_bytes())
    return digest.hexdigest()[:16]


def read_the_results():
    """Everything that steps 1 to 6 computed, as one dictionary. Steps 7, 8 and 9 use it.

        plan_facts      counts and values of the plans                       (step 2)
        small_example   opening stock (crops, goods, power) -> its line      (step 1)
        steam, water    the numbers of the steam rule and the water rule     (step 3)
        steam_by_stock  opening stock in weeks, as text -> its line          (step 3)
        runs            experiment name -> its counts                        (step 4)
        replays         experiment name -> its replay                        (step 5)
        groups          experiment name -> the groups that hold its runs     (step 6)
    """
    missing = [name for name in RESULT_FILES_OF_STEPS_1_TO_6 if not (RESULTS / name).exists()]
    if missing:
        stop("These result files are missing: " + ", ".join(missing) + ".\n"
             "Run the earlier steps first:  python code/run_everything.py")

    rules = read_json(RESULTS / "steam_and_water.json")
    small_example = {}
    for row in read_csv(RESULTS / "small_example.csv"):
        small_example[(int(row["crops"]), int(row["goods"]), int(row["power"]))] = row
    return {
        "plan_facts": read_json(RESULTS / "plan_summary.json"),
        "small_example": small_example,
        "steam": rules["steam"],
        "water": rules["water"],
        "steam_by_stock": {row["weeks"]: row for row in read_csv(RESULTS / "steam_rule_by_stock.csv")},
        "runs": read_all_runs(),
        "replays": {row["experiment"]: row for row in read_csv(RESULTS / "replays.csv")},
        "groups": read_json(RESULTS / "groups_that_hold_a_run.json"),
    }


# Short ways to say "the experiment of this group, with this net and this stock".
# `results` is the dictionary that read_the_results() returns.

def run_of(results, group, net, weeks):
    """Its counts: run_of(results, 'completion_by_stock', 'year_plan_80', 9)['completed'] -> 9284."""
    return results["runs"][experiment_name(group, net, weeks)]


def replay_of(results, group, net, weeks):
    """The replay of its first stopped run (step 5)."""
    return results["replays"][experiment_name(group, net, weeks)]


def groups_of(results, group, net, weeks):
    """The groups that hold its stopped runs (step 6)."""
    return results["groups"][experiment_name(group, net, weeks)]


# ======================================================================
# 5. THE Z-TEST FOR A SHARE
# ======================================================================
# The question (paper, Section 7): "We saw 9,284 completed runs among 10,000.
# Which true shares are compatible with that?"  A z-test at the 5% level does
# not reject the shares p with
#
#       |observed - p|  <=  1.96 x sqrt( p (1 - p) / runs )        (Equation 9)
#
# Solving this for p gives a lowest and a highest value: the range (Wilson, 1927).
# Example: 9,284 of 10,000  ->  92.8%, range 92.3% to 93.3%.

Z_FOR_THE_5_PERCENT_LEVEL = 1.959964


def z_test_range(count, runs):
    """The lowest and the highest share (in percent) that the z-test does not reject."""
    z = Z_FOR_THE_5_PERCENT_LEVEL
    observed = count / runs
    denominator = 1 + z * z / runs
    centre = (observed + z * z / (2 * runs)) / denominator
    half_width = z * math.sqrt(observed * (1 - observed) / runs + z * z / (4 * runs * runs)) / denominator
    return 100 * max(0.0, centre - half_width), 100 * min(1.0, centre + half_width)


def ranges_overlap(count_a, runs_a, count_b, runs_b):
    """The paper calls two shares different when their z-test ranges do not overlap."""
    low_a, high_a = z_test_range(count_a, runs_a)
    low_b, high_b = z_test_range(count_b, runs_b)
    return low_a <= high_b and low_b <= high_a


# ======================================================================
# 6. NUMBER FORMATS
# ======================================================================
# The paper writes a share with one decimal (92.8). It uses two decimals when
# the share, or an end of its z-test range, is above 99% or below 1% (99.45,
# 0.88), so that small differences near the ends stay visible. Exactly 0% and
# 100% are written without decimals.
#
# These functions return plain text: '9,284' and '92.8% [92.3, 93.3]'.
# as_latex() turns such text into what LaTeX needs: '9{,}284' and '92.8\% [...]'.

def with_commas(number):
    """9284 -> '9,284'."""
    return "{:,}".format(int(number))


def decimals_for(count, runs):
    """How many decimals the paper uses for the share count / runs: 1 or 2."""
    share = 100 * count / runs
    low, high = z_test_range(count, runs)
    near_an_end = share > 99 or share < 1 or high > 99 or low < 1
    return 2 if near_an_end else 1


def number_as_text(value, decimals):
    """92.8449 -> '92.8'.  A value that rounds to 0 or to 100 is written '0' or '100'."""
    written = "%.*f" % (decimals, value)
    if written in ("%.*f" % (decimals, 0), "%.*f" % (decimals, 100)):
        return "%d" % round(value)
    return written


def percent(count, runs, decimals=None):
    """The share count / runs in percent, as text without the % sign: '92.8'."""
    if decimals is None:
        decimals = decimals_for(count, runs)
    return number_as_text(100 * count / runs, decimals)


def percent_with_range(count, runs):
    """The share with its z-test range: '92.8% [92.3, 93.3]'."""
    decimals = decimals_for(count, runs)
    low, high = z_test_range(count, runs)
    return "%s%% [%s, %s]" % (percent(count, runs), number_as_text(low, decimals), number_as_text(high, decimals))


def as_latex(text):
    """Plain text -> LaTeX:  '9,284' -> '9{,}284'   and   '92.8%' -> '92.8\\%'.

    A comma between two digits gets braces, so that LaTeX does not put a space
    after it. A comma that is followed by a space ('12.75, 13.25') stays.
    """
    text = re.sub(r"(?<=\d),(?=\d)", "{,}", text)
    return text.replace("%", "\\%")


def list_in_words(items):
    """['3.75', '6.5', '13'] -> '3.75, 6.5 and 13'."""
    return ", ".join(items[:-1]) + " and " + items[-1]


# ======================================================================
# 7. SMALL TOOLS
# ======================================================================

def read_json(path):
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def write_json(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        json.dump(content, file, indent=1)
        file.write("\n")


def write_csv(path, rows):
    """Write a list of dictionaries (all with the same keys) as a CSV table."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


NUMBER_OF_STEPS = 11


def start_of_step(number, title, question):
    """Print the heading of a step, so that the screen shows where the work is."""
    print()
    print("=" * 72)
    print("STEP %d of %d  -  %s" % (number, NUMBER_OF_STEPS, title.upper()))
    print("=" * 72)
    print("Question: " + question)
    print()


def end_of_step(files_written):
    """Print what a step wrote."""
    print()
    print("Done. This step wrote:")
    for path in files_written:
        print("   " + str(Path(path).relative_to(ROOT)))


def stop(message):
    """Stop the program with a message that says what to do."""
    raise SystemExit("\nSTOPPED: " + message + "\n")


def must_hold(condition, what):
    """Stop if something that the study relies on is not true.

    Example: must_hold(steam_is_not_imported, "steam is not imported")
    (Python's own `assert` does the same, but Python skips it when it is
    started with the option -O. This check is never skipped.)
    """
    if not condition:
        stop("Something that the study relies on is not true: " + what)
