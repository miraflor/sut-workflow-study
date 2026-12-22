"""
STEP 11  -  WRITE THE SLIDES
============================

The question
    What does the web page of the study (the slide deck) say, with the same
    numbers as the paper?

How it works
    The page is one file, slides/slides_text.html. It holds the text of the
    slides, their style, and the programs (JavaScript) that draw the charts and
    make the small simulations in the browser. It has these marks:

        @@name@@             a number from step 7 (a few more are defined below,
                             for the slides only)
        %%DATA:plan80%%      the plan of the 80-sector net (step 2). The page
                             uses it to make runs in the reader's browser.
        %%DATA:results%%     the results that the charts of the page draw
                             (steps 3, 4 and 6)

    This step fills the marks and writes docs/index.html. GitHub Pages shows
    that file at https://miraflor.github.io/sut-workflow-study/
    (The guide at the top of slides_text.html is for the person who edits it.
    The written page gets one line in its place.)

    To change the wording of a slide, edit slides/slides_text.html and run this
    step again. Do not edit docs/index.html: the next run replaces it.

Before it writes, this step runs the checks of step 9 again, because the slides
repeat the typed sentences of the paper. It stops if the numbers of step 7 were
made from other results than those in results/ now (then run step 7 first).

Reads      slides/slides_text.html
           results/numbers_for_the_text.json (step 7) and the result files of steps 1 to 6
           results/plans/year_plan_80.npz (step 2)
Writes     docs/index.html
Run it     python code/step11_write_the_slides.py      (1 second)
"""
import json
import re

from shared import (ROOT, RESULTS, load_plan, read_json, read_the_results, fingerprint_of_the_results,
                    run_of, replay_of, groups_of, weeks_as_text, with_commas, percent, z_test_range,
                    number_as_text, decimals_for, start_of_step, end_of_step, stop)
from list_of_experiments import QUARTER_WEEKS_FROM_1_TO_30
from step8_tables_and_figure import STOCKS_OF_THE_STEAM_TABLE, chance_as_text
from step9_check_the_sentences import all_checks_pass

SLIDES_TEXT = ROOT / "slides" / "slides_text.html"
PAGE = ROOT / "docs" / "index.html"

ONE_INDUSTRY = "one industry that lacks a product it makes itself"
SEVERAL_INDUSTRIES = "several industries that wait for one another"


# ======================================================================
# 1. A FEW MORE NUMBERS, FOR THE SLIDES ONLY
# ======================================================================

def numbers_for_the_slides(results, plan):
    """The paper shows these numbers inside its tables and formulas; the slides quote them in sentences."""
    numbers = {}
    facts80, facts240 = results["plan_facts"]["80"], results["plan_facts"]["240"]

    # Slide "The 2018 table gives yearly totals" (paper, Section 4): supply and use, in trillion pesos
    made, imported = facts80["output_trillion_pesos"], facts80["imports_trillion_pesos"]
    numbers["made_trillion_pesos"] = "%.2f" % made
    numbers["imported_trillion_pesos"] = "%.2f" % imported
    numbers["supply_trillion_pesos"] = "%.2f" % (made + imported)
    numbers["input_use_trillion_pesos"] = "%.2f" % facts80["intermediate_use_trillion_pesos"]
    numbers["final_use_trillion_pesos"] = "%.2f" % facts80["final_demand_trillion_pesos"]

    # Slides about the net (paper, Section 5)
    numbers["imported_products_80"] = facts80["imported_products"]
    numbers["firings_of_a_completed_run_80"] = with_commas(facts80["firings_of_a_completed_run"])
    numbers["firings_of_a_completed_run_240"] = with_commas(facts240["firings_of_a_completed_run"])
    # two decimals, like the other values of the slides (the paper gives this one with three)
    numbers["year_of_stock_trillion_pesos"] = "%.2f" % facts80["52_weeks_of_stock_trillion_pesos"]
    # the plan stores the value of one token in million pesos; the slide gives it in pesos
    numbers["smallest_unit_pesos"] = "%g" % (1_000_000 * min(plan.million_pesos_per_token))
    numbers["largest_unit_pesos"] = with_commas(round(1_000_000 * max(plan.million_pesos_per_token)))

    # Slides about the constructed runs (paper, Table 4)
    steam_last = replay_of(results, "electricity_first_steam_last", "year_plan_80", 48.3)
    steam_last_240 = replay_of(results, "electricity_first_steam_last", "year_plan_240", 48.3)
    water_last = replay_of(results, "water_supply_last", "year_plan_80", 51.85)
    water_last_240 = replay_of(results, "water_supply_last", "year_plan_240", 51.85)
    numbers["steam_last_firings"] = with_commas(steam_last["firings"])
    numbers["steam_last_in_stock"] = with_commas(steam_last["in_stock_of_its_own_product"])
    numbers["steam_last_firings_240"] = with_commas(steam_last_240["firings"])
    numbers["water_last_firings"] = with_commas(water_last["firings"])
    numbers["water_left_with_51_85_weeks_240"] = with_commas(water_last_240["in_stock_of_its_own_product"])
    numbers["water_supply_takes_240"] = with_commas(water_last_240["it_needs_of_its_own_product"])

    # Slides about steam (paper, Section 6.5)
    steam = results["steam"]
    at_9_weeks, at_13_weeks = results["steam_by_stock"]["9"], results["steam_by_stock"]["13"]
    numbers["steam_takes"] = with_commas(steam["steam_takes"])
    numbers["steam_adds"] = with_commas(steam["steam_adds"])
    numbers["electricity_takes"] = with_commas(steam["electricity_takes"])
    numbers["steam_left_at_9_weeks"] = with_commas(at_9_weeks["tokens_left_over_r"])
    numbers["steam_left_at_13_weeks"] = with_commas(at_13_weeks["tokens_left_over_r"])
    numbers["electricity_batches_ahead_at_13_weeks"] = at_13_weeks["whole_batches_of_electricity_k"]

    # Slides about the random runs (paper, Sections 7 and 8.1)
    at_13 = run_of(results, "completion_by_stock", "year_plan_80", 13)
    numbers["completed_80_at_13"] = percent(at_13["completed"], at_13["runs"])
    # the upper end of the z-test range for the share of deadlocks, when no run reaches one: '0.04' and '0.004'
    numbers["range_end_if_none_of_10000_stops"] = "%.1g" % z_test_range(0, 10_000)[1]
    numbers["range_end_if_none_of_100000_stops"] = "%.1g" % z_test_range(0, 100_000)[1]
    return numbers


# ======================================================================
# 2. THE PLAN, FOR THE SIMULATIONS IN THE BROWSER
# ======================================================================

def plan_for_the_browser(plan):
    """The 80-sector plan in the form that the page reads.

    A and B list only the links that are not zero, as [product, industry, tokens].
    """
    def links(table):
        return [[i, j, int(table[i, j])]
                for i in range(plan.number_of_products) for j in range(plan.number_of_industries) if table[i, j] > 0]

    return {
        "N": 52,
        "names": plan.industry_names,
        "A": links(plan.takes),
        "B": links(plan.adds),
        "m": [int(tokens) for tokens in plan.import_delivery],
        "imported": [i for i in range(plan.number_of_products) if plan.import_delivery[i] > 0],
        "weekUse": [int(tokens) for tokens in plan.week_of_use],
        "s": [float(value) for value in plan.million_pesos_per_token],
        "fTilde": [int(tokens) for tokens in plan.final_demand],
    }


# ======================================================================
# 3. THE RESULTS THAT THE CHARTS DRAW
# ======================================================================

def share_as_the_paper_writes_it(count, runs):
    """The share and its z-test range as two texts: ('92.8', '92.3 to 93.3')."""
    decimals = decimals_for(count, runs)
    low, high = z_test_range(count, runs)
    return percent(count, runs), number_as_text(low, decimals) + " to " + number_as_text(high, decimals)


def points_by_stock(results, group, net, one_week_in_trillion_pesos):
    """One point per stock of Table 6: the runs that complete, with the z-test range."""
    points = []
    for weeks in [1, 2, 4, 9, 13, 17, 22, 26, 35, 52]:
        row = run_of(results, group, net, weeks)
        low, high = z_test_range(row["completed"], row["runs"])
        share, range_as_text = share_as_the_paper_writes_it(row["completed"], row["runs"])
        points.append({"w": weeks, "runs": row["runs"], "fin": row["completed"],
                       "low": low / 100, "high": high / 100, "share": share, "range": range_as_text,
                       "pesos": weeks * one_week_in_trillion_pesos})
    return points


def results_for_the_charts(results):
    facts80, facts240 = results["plan_facts"]["80"], results["plan_facts"]["240"]
    week80, week240 = facts80["one_week_of_stock_trillion_pesos"], facts240["one_week_of_stock_trillion_pesos"]

    # Figure 2 of the paper: every quarter week of stock
    quarter_weeks = []
    for weeks in QUARTER_WEEKS_FROM_1_TO_30:
        row = run_of(results, "every_quarter_week", "year_plan_80", weeks)
        inside = results["steam_by_stock"][weeks_as_text(weeks)]["inside_a_range"] == "yes"
        quarter_weeks.append({"w": weeks, "runs": row["runs"], "fin": row["completed"], "inside": inside})

    # Section 8.1: deadlocks among 100,000 runs
    rare = []
    for weeks in [17, 22, 26, 35]:
        row = run_of(results, "rare_deadlocks", "year_plan_80", weeks)
        rare.append({"w": weeks, "runs": row["runs"], "stopped": row["stopped"]})

    # Table 7 of the paper: the steam rule in random runs
    steam = []
    for weeks, group in STOCKS_OF_THE_STEAM_TABLE:
        rule = results["steam_by_stock"][weeks_as_text(weeks)]
        runs = run_of(results, group, "year_plan_80", weeks)["runs"]
        held = groups_of(results, group, "year_plan_80", weeks)["runs_held_by_steam"]
        share, range_as_text = share_as_the_paper_writes_it(held, runs)
        steam.append({"w": weeks, "k": int(rule["whole_batches_of_electricity_k"]),
                      "chance": chance_as_text(float(rule["chance_of_a_deadlock_at_steam_percent"])),
                      "runs": runs, "held": held, "share": share, "range": range_as_text})

    # Section 8.3: the groups that hold the runs that reach a deadlock
    groups = []
    for weeks, group in [(2, "completion_by_stock"), (4, "completion_by_stock"), (9, "completion_by_stock"),
                         (13, "completion_by_stock"), (17, "rare_deadlocks"), (26, "rare_deadlocks")]:
        record = groups_of(results, group, "year_plan_80", weeks)
        which_industry = list(record["groups_of_one_industry__which_industry"].items())
        groups.append({"w": weeks, "runs": record["runs"], "stopped": record["stopped_runs"],
                       "one": record["runs_by_kind_of_group"].get(ONE_INDUSTRY, 0),
                       "several": record["runs_by_kind_of_group"].get(SEVERAL_INDUSTRIES, 0),
                       "top": which_industry[:3]})

    return {
        "grid80": points_by_stock(results, "completion_by_stock", "year_plan_80", week80),
        "grid240": points_by_stock(results, "completion_by_stock", "year_plan_240", week240),
        "pure80": points_by_stock(results, "pure_net", "pure_80", facts80["one_week_of_stock_pure_net_trillion_pesos"]),
        "pure240": points_by_stock(results, "pure_net", "pure_240", facts240["one_week_of_stock_pure_net_trillion_pesos"]),
        "quarter": quarter_weeks,
        "rare": rare,
        "steam": steam,
        "groups": groups,
        "steamUnits": {"steamTakes": results["steam"]["steam_takes"],
                       "electricityTakes": results["steam"]["electricity_takes"]},
    }


# ======================================================================
# 4. FILL THE MARKS
# ======================================================================

def fill_the_marks(text, numbers, data):
    unknown = set()

    def number_for(mark):
        if mark.group(1) not in numbers:
            unknown.add(mark.group(0))
            return mark.group(0)
        return str(numbers[mark.group(1)])

    def data_for(mark):
        if mark.group(1) not in data:
            unknown.add(mark.group(0))
            return mark.group(0)
        # "</" must not appear inside a <script> block of a web page
        return json.dumps(data[mark.group(1)], separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")

    text = re.sub(r"@@([A-Za-z0-9_]+)@@", number_for, text)
    text = re.sub(r"%%DATA:([a-z0-9_]+)%%", data_for, text)
    if unknown:
        stop("The slides have marks without a number or data: " + ", ".join(sorted(unknown)))
    return text


# ======================================================================
# 5. A NOTE AT THE TOP OF THE WRITTEN PAGE
# ======================================================================

# slides/slides_text.html begins with a guide for the person who edits it.
# The written page gets one line in its place.
GUIDE_FOR_THE_EDITOR = re.compile(r"<!--\s*THE TEXT OF THE SLIDES.*?-->\n", re.DOTALL)
NOTE_IN_THE_PAGE = ("<!-- This page was written by code/step11_write_the_slides.py from slides/slides_text.html. "
                    "To change it, change that file and run the step again. -->\n")


def replace_the_guide(page):
    page, found = GUIDE_FOR_THE_EDITOR.subn(NOTE_IN_THE_PAGE, page, count=1)
    if found != 1:
        stop("slides/slides_text.html must begin with its guide (a comment that starts with THE TEXT OF THE SLIDES).")
    return page


def main():
    start_of_step(11, "Write the slides",
                  "what does the web page say, with the same numbers as the paper?")
    results = read_the_results()
    if not all_checks_pass(results, quiet=True):
        stop("Some typed sentences are not supported by the results (marked FAILED above).\n"
             "Run step 9 to see all checks:  python code/step9_check_the_sentences.py")

    plan = load_plan("year_plan_80")
    numbers = read_json(RESULTS / "numbers_for_the_text.json")
    if numbers.get("fingerprint_of_the_results") != fingerprint_of_the_results():
        stop("results/numbers_for_the_text.json was made from other results than those in results/ now.\n"
             "Run step 7 first:  python code/step7_numbers_for_the_text.py")
    numbers.update(numbers_for_the_slides(results, plan))
    data = {
        "plan80": plan_for_the_browser(plan),
        "results": results_for_the_charts(results),
    }

    page = fill_the_marks(SLIDES_TEXT.read_text(encoding="utf-8"), numbers, data)
    page = replace_the_guide(page)
    PAGE.parent.mkdir(parents=True, exist_ok=True)
    PAGE.write_text(page, encoding="utf-8")
    end_of_step([PAGE])


if __name__ == "__main__":
    main()
