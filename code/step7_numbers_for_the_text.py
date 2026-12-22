"""
STEP 7  -  THE NUMBERS FOR THE TEXT
===================================

The question
    Which numbers does the text of the paper quote, and where does each of them
    come from?

How to read this file
    Every line of the form

        numbers["completed_80_at_9"] = ...

    gives one number a name. The text of the paper (paper/text_part1.tex,
    text_part2.tex, text_part3.tex) has the same name between @@ marks:

        "... and @@completed_80_at_9@@\\% with 9 weeks."

    Step 10 puts the number in that place. So, to find where a number of the
    paper comes from, search this file for its name. Nothing is typed by hand
    from the results into the text.

    The lines are in the order of the sections of the paper.

Reads      the result files of steps 1 to 6 (see shared.read_the_results)
Writes     results/numbers_for_the_text.json      name -> the number, as plain text
                                                  (and the fingerprint of the results it was made from)
Run it     python code/step7_numbers_for_the_text.py      (1 second)
Paper      all sections
"""
from shared import (RESULTS, read_the_results, fingerprint_of_the_results, run_of, replay_of, groups_of,
                    weeks_as_text, with_commas, percent, percent_with_range, z_test_range, ranges_overlap,
                    list_in_words, write_json, start_of_step, end_of_step)
from list_of_experiments import EXPERIMENTS, QUARTER_WEEKS_FROM_1_TO_30

# Completed runs among 1,000 in the second draft of the paper (its tables of
# completion by opening stock, for 80 and for 240 sectors), by stock in weeks.
# Used only by the note on the changes between the drafts.
SECOND_DRAFT_COMPLETED_OF_1000 = {
    "year_plan_80": {2: 95, 4: 458, 9: 919, 13: 850, 17: 1000, 22: 1000, 26: 995, 35: 1000, 52: 1000},
    "year_plan_240": {2: 27, 4: 265, 9: 849, 13: 874, 17: 1000, 22: 1000, 26: 997, 35: 1000, 52: 1000},
}


def quarter_weeks_inside_a_range(results):
    """The quarter weeks from 1 to 30 at which the steam rule allows a deadlock."""
    return [weeks for weeks in QUARTER_WEEKS_FROM_1_TO_30
            if results["steam_by_stock"][weeks_as_text(weeks)]["inside_a_range"] == "yes"]


def falls_outside_the_ranges(results):
    """Go through the quarter weeks outside the steam ranges, from 1 to 30 weeks.
    Each time the share of completed runs is lower than at the quarter week
    before it, that is a "fall". Returns the falls as a list of
    (stock in weeks, True if the ranges of the two shares overlap).
    """
    inside = quarter_weeks_inside_a_range(results)
    outside = [weeks for weeks in QUARTER_WEEKS_FROM_1_TO_30 if weeks not in inside]
    falls = []
    for before, weeks in zip(outside, outside[1:]):
        row_before = run_of(results, "every_quarter_week", "year_plan_80", before)
        row = run_of(results, "every_quarter_week", "year_plan_80", weeks)
        if row["completed"] < row_before["completed"]:           # both have 2,000 runs
            overlap = ranges_overlap(row["completed"], row["runs"], row_before["completed"], row_before["runs"])
            falls.append((weeks, overlap))
    return falls


def second_draft_shares_inside_its_range(results):
    """At how many of its 18 stocks does the second draft's range contain this draft's share?
    Also returns the stocks at which it does not."""
    inside, outside = 0, []
    for net, counts in SECOND_DRAFT_COMPLETED_OF_1000.items():
        for weeks, completed_then in counts.items():
            low, high = z_test_range(completed_then, 1000)
            row = run_of(results, "completion_by_stock", net, weeks)
            share_now = 100 * row["completed"] / row["runs"]
            if low <= share_now <= high:
                inside += 1
            else:
                outside.append((net, weeks))
    return inside, outside


def make_the_numbers(results):
    numbers = {}
    plan80 = results["plan_facts"]["80"]
    plan240 = results["plan_facts"]["240"]
    steam = results["steam"]
    water = results["water"]

    # Short ways to write the numbers that come from the runs.
    def completed(group, net, weeks, decimals=None):
        """The share of runs that complete the year, in percent: '92.8'."""
        row = run_of(results, group, net, weeks)
        return percent(row["completed"], row["runs"], decimals)

    def completed_with_range(group, net, weeks):
        """The same with its z-test range: '92.8% [92.3, 93.3]'."""
        row = run_of(results, group, net, weeks)
        return percent_with_range(row["completed"], row["runs"])

    def deadlocks(group, net, weeks):
        """The number of runs that stopped: '716'."""
        return with_commas(run_of(results, group, net, weeks)["stopped"])

    def held_by_several_industries_percent(weeks):
        record = groups_of(results, "completion_by_stock", "year_plan_80", weeks)
        several = record["runs_by_kind_of_group"].get("several industries that wait for one another", 0)
        return "%.0f" % (100 * several / record["stopped_runs"])

    # ------------------------------------------------------------------
    # Section 2.  A small example
    # ------------------------------------------------------------------
    example = results["small_example"]
    numbers["small_example_completed_from_6_6_7"] = "%.0f" % float(example[(6, 6, 7)]["random_runs_that_complete_percent"])
    numbers["small_example_completed_from_6_6_8"] = "%.0f" % float(example[(6, 6, 8)]["random_runs_that_complete_percent"])

    # ------------------------------------------------------------------
    # Section 4.  Data
    # Three decimals: value added (18.265) and the year's input use (18.274,
    # Section 5.4) are different numbers that both round to 18.27.
    # ------------------------------------------------------------------
    numbers["value_added_trillion_pesos"] = "%.3f" % plan80["value_added_trillion_pesos"]
    numbers["imports_trillion_pesos"] = "%.3f" % plan80["imports_trillion_pesos"]
    numbers["final_demand_trillion_pesos"] = "%.3f" % plan80["final_demand_trillion_pesos"]
    numbers["largest_imbalance_million_pesos"] = "%.1f" % plan80["largest_imbalance_of_a_product_million_pesos"]

    # ------------------------------------------------------------------
    # Section 5.  The year-plan workflow net
    # ------------------------------------------------------------------
    numbers["input_links"] = with_commas(plan80["input_links"])
    numbers["input_links_that_round_to_zero"] = str(plan80["input_links_rounded_to_zero"])
    numbers["rounding_changes_percent_of_input_value"] = "%.5f" % plan80["rounding_changes_percent_of_input_value"]
    numbers["one_week_of_stock_trillion_pesos"] = "%.2f" % plan80["one_week_of_stock_trillion_pesos"]
    numbers["one_year_of_stock_trillion_pesos"] = "%.3f" % plan80["52_weeks_of_stock_trillion_pesos"]
    numbers["self_loops_80"] = with_commas(plan80["self_loops"])
    numbers["industries_with_a_self_loop_80"] = str(plan80["industries_with_a_self_loop"])
    numbers["use_through_self_loops_percent_80"] = "%.1f" % plan80["use_through_self_loops_percent_of_input_use"]
    numbers["removed_by_the_pure_net_percent_80"] = "%.1f" % plan80["removed_by_the_pure_net_percent_of_input_use"]
    numbers["self_loops_240"] = with_commas(plan240["self_loops"])
    numbers["industries_with_a_self_loop_240"] = str(plan240["industries_with_a_self_loop"])
    numbers["use_through_self_loops_percent_240"] = "%.1f" % plan240["use_through_self_loops_percent_of_input_use"]
    numbers["removed_by_the_pure_net_percent_240"] = "%.1f" % plan240["removed_by_the_pure_net_percent_of_input_use"]

    # ------------------------------------------------------------------
    # Section 6.  Properties of every run, and constructed runs
    # ------------------------------------------------------------------
    rounds_with_too_little = replay_of(results, "rounds", "year_plan_80", 0.9)
    numbers["rounds_with_0_9_weeks_stop_after_firings"] = rounds_with_too_little["firings"]

    # 6.4  The water rule
    water_last = replay_of(results, "water_supply_last", "year_plan_80", 51.85)
    numbers["water_supply_takes"] = with_commas(water["water_supply_takes"])
    numbers["water_taken_by_the_others_in_a_year"] = with_commas(water["taken_by_the_others_in_a_year"])
    numbers["water_left_with_51_85_weeks"] = with_commas(water_last["in_stock_of_its_own_product"])
    numbers["water_enough_from_weeks"] = "%.3f" % water["one_batch_is_always_left_from_weeks_rounded_up"]
    numbers["water_enough_above_weeks"] = "%.4f" % water["one_batch_is_always_left_above_weeks"]
    # the same bound as an exact fraction of whole numbers: 728,014,501 / 14,040,159 weeks
    numbers["water_bound_tokens"] = with_commas(water["one_batch_is_always_left_above_this_many_tokens_of_stock"])
    numbers["water_week_of_use"] = with_commas(water["week_of_use_of_water"])
    numbers["stocks_with_water_supply_last"] = str(sum(
        1 for experiment in EXPERIMENTS
        if experiment["group"] == "water_supply_last" and experiment["net"] == "year_plan_80"
        and experiment["weeks"] != 51.85))

    # 6.5  The steam rule
    numbers["steam_range_width_weeks"] = "%.3f" % steam["width_of_a_range_in_weeks"]
    numbers["steam_weeks_between_ranges"] = "%.3f" % steam["weeks_between_ranges"]
    numbers["steam_last_range_ends_at_weeks"] = "%.2f" % steam["last_range_ends_at_weeks"]
    numbers["steam_chance_at_13_weeks"] = "%.1f" % float(results["steam_by_stock"]["13"]["chance_of_a_deadlock_at_steam_percent"])
    numbers["steam_chance_at_26_weeks"] = "%.2f" % float(results["steam_by_stock"]["26"]["chance_of_a_deadlock_at_steam_percent"])

    # ------------------------------------------------------------------
    # Section 7.  Random runs and the z-test (Table 5)
    # ------------------------------------------------------------------
    stocks = sorted(experiment["weeks"] for experiment in EXPERIMENTS if experiment["group"] == "steam_ranges")
    numbers["stocks_of_the_steam_runs"] = list_in_words([weeks_as_text(weeks) for weeks in stocks])

    # ------------------------------------------------------------------
    # Section 8.1  Completion by stock
    # ------------------------------------------------------------------
    numbers["completed_80_at_1"] = completed("completion_by_stock", "year_plan_80", 1)
    numbers["completed_80_at_2"] = completed("completion_by_stock", "year_plan_80", 2)
    numbers["completed_80_at_4"] = completed("completion_by_stock", "year_plan_80", 4)
    numbers["completed_80_at_9"] = completed("completion_by_stock", "year_plan_80", 9)
    numbers["completed_80_at_26"] = completed("completion_by_stock", "year_plan_80", 26)
    numbers["completed_240_at_2"] = completed("completion_by_stock", "year_plan_240", 2)
    numbers["completed_240_at_4"] = completed("completion_by_stock", "year_plan_240", 4)
    numbers["completed_240_at_9"] = completed("completion_by_stock", "year_plan_240", 9)
    numbers["completed_240_at_13"] = completed("completion_by_stock", "year_plan_240", 13)
    numbers["completed_80_at_9_with_range"] = completed_with_range("completion_by_stock", "year_plan_80", 9)
    numbers["completed_80_at_13_with_range"] = completed_with_range("completion_by_stock", "year_plan_80", 13)
    numbers["completed_240_at_9_with_range"] = completed_with_range("completion_by_stock", "year_plan_240", 9)
    numbers["completed_240_at_13_with_range"] = completed_with_range("completion_by_stock", "year_plan_240", 13)
    numbers["deadlocks_80_at_2"] = deadlocks("completion_by_stock", "year_plan_80", 2)
    numbers["deadlocks_80_at_13"] = deadlocks("completion_by_stock", "year_plan_80", 13)
    numbers["deadlocks_240_at_13"] = deadlocks("completion_by_stock", "year_plan_240", 13)
    numbers["deadlocks_in_100000_runs_at_17"] = deadlocks("rare_deadlocks", "year_plan_80", 17)
    numbers["deadlocks_in_100000_runs_at_22"] = deadlocks("rare_deadlocks", "year_plan_80", 22)
    numbers["deadlocks_in_100000_runs_at_26"] = deadlocks("rare_deadlocks", "year_plan_80", 26)
    numbers["deadlocks_in_100000_runs_at_26_14"] = deadlocks("rare_deadlocks", "year_plan_80", 26.140625)

    # ------------------------------------------------------------------
    # Section 8.2  Stocks at which the steam rule applies (Figure 2, Table 7)
    # The quarter-week runs have 2,000 runs per stock: one decimal is enough.
    # ------------------------------------------------------------------
    numbers["quarter_week_completed_at_3_5"] = completed("every_quarter_week", "year_plan_80", 3.5, decimals=1)
    numbers["quarter_week_completed_at_3_75"] = completed("every_quarter_week", "year_plan_80", 3.75, decimals=1)
    numbers["quarter_week_completed_at_6_25"] = completed("every_quarter_week", "year_plan_80", 6.25, decimals=1)
    numbers["quarter_week_completed_at_6_5"] = completed("every_quarter_week", "year_plan_80", 6.5, decimals=1)
    numbers["quarter_week_completed_at_10"] = completed("every_quarter_week", "year_plan_80", 10, decimals=1)
    numbers["quarter_week_completed_at_10_25"] = completed("every_quarter_week", "year_plan_80", 10.25, decimals=1)
    numbers["quarter_week_completed_at_12_5"] = completed("every_quarter_week", "year_plan_80", 12.5, decimals=1)
    numbers["quarter_week_completed_at_12_75"] = completed("every_quarter_week", "year_plan_80", 12.75, decimals=1)
    numbers["quarter_week_completed_at_13"] = completed("every_quarter_week", "year_plan_80", 13, decimals=1)
    numbers["quarter_week_completed_at_13_25"] = completed("every_quarter_week", "year_plan_80", 13.25, decimals=1)

    inside = quarter_weeks_inside_a_range(results)
    numbers["quarter_weeks_inside_a_range"] = list_in_words([weeks_as_text(weeks) for weeks in inside])

    falls = falls_outside_the_ranges(results)
    numbers["falls_outside_the_ranges"] = str(len(falls))
    numbers["falls_whose_ranges_overlap"] = str(sum(1 for weeks, overlap in falls if overlap))

    outside_from_17 = [run_of(results, "every_quarter_week", "year_plan_80", weeks)
                       for weeks in QUARTER_WEEKS_FROM_1_TO_30 if weeks >= 17 and weeks not in inside]
    numbers["quarter_weeks_outside_ranges_from_17"] = str(len(outside_from_17))
    numbers["deadlocks_outside_ranges_from_17"] = str(sum(row["stopped"] for row in outside_from_17))
    numbers["runs_outside_ranges_from_17"] = with_commas(sum(row["runs"] for row in outside_from_17))

    steam_80 = groups_of(results, "completion_by_stock", "year_plan_80", 13)
    steam_240 = groups_of(results, "completion_by_stock", "year_plan_240", 13)
    numbers["held_by_steam_80_at_13"] = with_commas(steam_80["runs_held_by_steam"])
    numbers["held_by_steam_240_at_13"] = with_commas(steam_240["runs_held_by_steam"])
    # 240 sectors: the runs that end with too little steam for a batch of Steam, held by steam or not
    too_little_steam = steam_240["runs_that_end_with_too_little_steam_for_a_batch_of_steam"]
    numbers["too_little_steam_240_at_13"] = with_commas(too_little_steam)
    numbers["too_little_steam_240_at_13_with_range"] = percent_with_range(too_little_steam, steam_240["runs"])
    numbers["too_little_steam_but_not_held_by_steam_240_at_13"] = str(too_little_steam - steam_240["runs_held_by_steam"])

    # ------------------------------------------------------------------
    # Section 8.3  Groups that hold a run
    # ------------------------------------------------------------------
    one_industry = "one industry that lacks a product it makes itself"
    at_13 = groups_of(results, "completion_by_stock", "year_plan_80", 13)
    at_17 = groups_of(results, "rare_deadlocks", "year_plan_80", 17)
    numbers["held_by_one_industry_at_13"] = with_commas(at_13["runs_by_kind_of_group"].get(one_industry, 0))
    numbers["held_by_one_industry_at_17"] = with_commas(at_17["runs_by_kind_of_group"].get(one_industry, 0))
    numbers["held_by_steam_alone_at_13"] = with_commas(at_13["groups_of_one_industry__which_industry"].get("Steam", 0))
    numbers["percent_held_by_several_industries_at_2"] = held_by_several_industries_percent(2)
    numbers["percent_held_by_several_industries_at_4"] = held_by_several_industries_percent(4)
    numbers["percent_held_by_several_industries_at_9"] = held_by_several_industries_percent(9)

    # Palay: 10,000 runs at 13.5, 14.5 and 15.5 weeks, and at 14.25 and 14.75 weeks for comparison
    for weeks, name in ((13.5, "13_5"), (14.25, "14_25"), (14.5, "14_5"), (14.75, "14_75"), (15.5, "15_5")):
        numbers["deadlocks_at_" + name] = deadlocks("palay", "year_plan_80", weeks)
    numbers["completed_at_14_5_with_range"] = completed_with_range("palay", "year_plan_80", 14.5)
    for weeks, name in ((13.5, "13_5"), (14.5, "14_5"), (15.5, "15_5")):
        record = groups_of(results, "palay", "year_plan_80", weeks)
        numbers["held_by_palay_at_" + name] = with_commas(record["runs_held_by_palay"])
        # in the runs held by Palay: how many batches Manufacture of food products is ahead (one value per stock)
        ahead = list(record["in_those_runs__batches_of_food_manufacture_ahead_of_palay"])       # for example ['16']
        numbers["food_manufacture_ahead_at_" + name] = ahead[0] if len(ahead) == 1 else list_in_words(ahead)

    # ------------------------------------------------------------------
    # Section 8.4  Random runs of the pure net (Table 8)
    # ------------------------------------------------------------------
    numbers["one_week_of_stock_pure_net_trillion_pesos"] = "%.2f" % plan80["one_week_of_stock_pure_net_trillion_pesos"]
    numbers["completed_pure_80_at_2"] = completed("pure_net", "pure_80", 2)
    numbers["completed_pure_80_at_4"] = completed("pure_net", "pure_80", 4)
    numbers["completed_pure_240_at_2"] = completed("pure_net", "pure_240", 2)
    numbers["completed_pure_240_at_4"] = completed("pure_net", "pure_240", 4)
    numbers["completed_pure_80_same_stock_at_2"] = completed("pure_net_same_opening_stock", "pure_80", 2)
    numbers["completed_pure_240_same_stock_at_2"] = completed("pure_net_same_opening_stock", "pure_240", 2)
    numbers["deadlocks_pure_80_same_stock_at_2"] = deadlocks("pure_net_same_opening_stock", "pure_80", 2)

    # ------------------------------------------------------------------
    # The note "changes from the second draft"
    # ------------------------------------------------------------------
    inside_count, _ = second_draft_shares_inside_its_range(results)
    numbers["second_draft_shares_inside_its_range"] = str(inside_count)

    return numbers


def main():
    start_of_step(7, "The numbers for the text",
                  "which numbers does the paper quote, and where does each come from?")
    numbers = make_the_numbers(read_the_results())

    for name, value in numbers.items():
        print("   %-46s %s" % (name, value))

    # Not a number of the paper: it lets steps 10 and 11 see whether the results have changed since.
    numbers["fingerprint_of_the_results"] = fingerprint_of_the_results()

    path = RESULTS / "numbers_for_the_text.json"
    write_json(path, numbers)
    end_of_step([path])


if __name__ == "__main__":
    main()
