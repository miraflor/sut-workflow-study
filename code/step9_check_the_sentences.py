"""
STEP 9  -  CHECK THE SENTENCES
==============================

The question
    Some sentences of the paper are typed by hand, with no number to fill in:
    "the ranges of the two nets do not overlap", "Steam takes 22,027 units",
    "every run of the pure net was held by a group". Do the results still
    support each of them?

How to read this file
    Each check is one call:

        check("what the paper says, in a few words",  a condition that must be true)

    The checks are in the order of the sections of the paper. If a check fails,
    this step prints the sentence and stops, and step 10 does not write the
    paper. Then either the results changed (look at them), or the sentence must
    be changed in paper/text_part*.tex, together with its check here.

    What these checks are, and what they are not
        They compare typed sentences with the result files. If all pass, the
        code gives the results that the paper reports.
        They do not prove the propositions, and they do not read the paper:
        a typed sentence without a check here is not tested. Step 2 tests the
        tables themselves (balance, and 80 sectors against 240 added up).

Reads      the result files of steps 1 to 6 (see shared.read_the_results)
Writes     nothing
Run it     python code/step9_check_the_sentences.py      (1 second)
Paper      all sections
"""
from fractions import Fraction

from shared import (read_the_results, run_of, replay_of, groups_of, z_test_range, ranges_overlap,
                    weeks_as_text, start_of_step, stop)
from list_of_experiments import EXPERIMENTS, QUARTER_WEEKS_FROM_1_TO_30, QUARTER_WEEKS_FROM_1_TO_51_75
from step7_numbers_for_the_text import (quarter_weeks_inside_a_range, falls_outside_the_ranges,
                                        second_draft_shares_inside_its_range)
from step8_tables_and_figure import STOCKS_OF_THE_STEAM_TABLE

# The kinds of groups, with the names that step 6 gives them.
ONE_INDUSTRY = "one industry that lacks a product it makes itself"
SEVERAL_INDUSTRIES = "several industries that wait for one another"
NO_MAKER = "one industry that lacks a product no stuck industry makes"

passed = []
failed = []


def check(sentence, condition):
    """Remember whether one sentence of the paper is supported."""
    (passed if condition else failed).append(sentence)


def check_everything(results):
    plan80 = results["plan_facts"]["80"]
    plan240 = results["plan_facts"]["240"]
    steam = results["steam"]
    water = results["water"]
    steam_by_stock = results["steam_by_stock"]

    def completed(group, net, weeks):
        return run_of(results, group, net, weeks)["completed"]

    def stopped(group, net, weeks):
        return run_of(results, group, net, weeks)["stopped"]

    def share(group, net, weeks):
        row = run_of(results, group, net, weeks)
        return row["completed"] / row["runs"]

    def different(group_a, net_a, group_b, net_b, weeks_a, weeks_b):
        """True if the two shares of completed runs have ranges that do not overlap."""
        a, b = run_of(results, group_a, net_a, weeks_a), run_of(results, group_b, net_b, weeks_b)
        return not ranges_overlap(a["completed"], a["runs"], b["completed"], b["runs"])

    # ------------------------------------------------------------------
    # Section 2.  A small example
    # ------------------------------------------------------------------
    example = results["small_example"]
    check("Small example: from (3,3,4) no order runs to the end",
          int(example[(3, 3, 4)]["orders_that_complete"]) == 0)
    check("Small example: from (4,4,5) some orders complete and others reach a deadlock",
          int(example[(4, 4, 5)]["orders_that_complete"]) > 0
          and int(example[(4, 4, 5)]["orders_that_reach_a_deadlock"]) > 0)
    check("Small example: from (10,10,13) every one of the 1,680 orders runs to the end",
          int(example[(10, 10, 13)]["orders_that_complete"]) == 1680)
    check("Small example: from (10,10,9) no deadlock can be reached",
          example[(10, 10, 9)]["a_deadlock_can_be_reached"] == "no")
    check("Small example: from (10,10,10), which is more stock, 80 orders reach a deadlock",
          int(example[(10, 10, 10)]["orders_that_reach_a_deadlock"]) == 80)
    check("Small example: fewer random runs complete from (6,6,8) than from (6,6,7)",
          float(example[(6, 6, 8)]["random_runs_that_complete_percent"])
          < float(example[(6, 6, 7)]["random_runs_that_complete_percent"]))

    # ------------------------------------------------------------------
    # Section 4.  Data
    # ------------------------------------------------------------------
    groups_80 = results["plan_facts"]["from_240_to_80_sectors"]
    check("Data: 240 codes are put into 80 groups", groups_80["codes"] == 240 and groups_80["groups"] == 80)
    check("Data: the 23 food-manufacturing industries become one industry",
          groups_80["codes_in_manufacture_of_food_products"] == 23)
    check("Data: 47 of the 80 groups have a single code", groups_80["groups_with_a_single_code"] == 47)
    check("Data: for every product the two sides of the balance differ by less than 1 million pesos (80 and 240 sectors)",
          plan80["largest_imbalance_of_a_product_million_pesos"] < 1
          and plan240["largest_imbalance_of_a_product_million_pesos"] < 1)
    check("Data: value added plus imports equals final demand, also as the paper prints them (3 decimals)",
          round(plan80["value_added_trillion_pesos"], 3) + round(plan80["imports_trillion_pesos"], 3)
          == round(plan80["final_demand_trillion_pesos"], 3))
    check("Data: the 80-sector tables are the 240-sector tables added up, cell by cell",
          results["plan_facts"]["80_sector_tables_minus_240_added_up_largest_difference_million_pesos"] < 0.001)
    check("Data: combining into 80 sectors keeps every total",
          all(abs(plan80[total] - plan240[total]) < 1e-9 for total in
              ("output_trillion_pesos", "imports_trillion_pesos", "intermediate_use_trillion_pesos")))
    check("Data: 79 of the 80 industries supply more than one product",
          plan80["industries_with_more_than_one_product"] == 79)
    check("Data: 67 of the 80 products are imported", plan80["imported_products"] == 67)

    # ------------------------------------------------------------------
    # Section 5.  The year-plan workflow net
    # ------------------------------------------------------------------
    check("Net: the plan has 52 x (80 + 67) = 7,644 firings", plan80["firings_of_a_completed_run"] == 7644)
    check("Net: every product place lies on a path from start to end (80 and 240 sectors, with and without self-loops)",
          plan80["every_product_place_is_on_a_path_from_start_to_end"] is True
          and plan240["every_product_place_is_on_a_path_from_start_to_end"] is True)
    check("Slides: the input links that round to zero hold 3.6e-8 % of the value of inputs",
          "%.1e" % plan80["percent_of_input_value_on_those_links"] == "3.6e-08")
    check("Net: in total, rounding changes the inputs by less than 0.0001% of their value (80 and 240 sectors)",
          plan80["rounding_changes_percent_of_input_value"] < 0.0001
          and plan240["rounding_changes_percent_of_input_value"] < 0.0001)
    check("Net: no output link, import delivery or whole set of inputs of an industry is lost by rounding",
          plan80["output_links_rounded_to_zero"] == 0 and plan80["import_deliveries_rounded_to_zero"] == 0
          and plan80["industries_whose_inputs_all_round_to_zero"] == 0)
    loops = plan80["examples_of_self_loops"]
    check("Net: a batch of Steam takes 22,027 units of steam and adds 306,853",
          loops["Steam"] == {"takes": 22027, "adds": 306853})
    check("Net: a batch of Water supply takes 39,878 units of its own product and adds 21,262,884",
          loops["Water supply"] == {"takes": 39878, "adds": 21262884})
    check("Net: a batch of Palay takes 38.9 million units of palay and adds 840.9 million",
          "%.1f" % (loops["Palay"]["takes"] / 1e6) == "38.9" and "%.1f" % (loops["Palay"]["adds"] / 1e6) == "840.9")
    for facts in (plan80, plan240):
        check("Net: what a batch gets back through its self-loops is a part of what it takes through them (%d sectors)"
              % facts["products"],
              0 < facts["removed_by_the_pure_net_percent_of_input_use"] < facts["use_through_self_loops_percent_of_input_use"]
              and 0 < facts["self_loops_in_which_the_batch_takes_more_than_it_adds"] < facts["self_loops"])

    # ------------------------------------------------------------------
    # Section 6.2  Relaxed soundness with one week of stock
    # ------------------------------------------------------------------
    check("Rounds: with 1 week of stock the run in rounds completes the year (80 sectors)",
          completed("rounds", "year_plan_80", 1) == 1)
    check("Rounds: with 0.9 weeks the rounds cannot continue",
          replay_of(results, "rounds", "year_plan_80", 0.9)["outcome"] == "stopped, but not a deadlock")

    # ------------------------------------------------------------------
    # Section 6.4  Constructed runs that reach a deadlock (Table 4)
    # ------------------------------------------------------------------
    steam_last = replay_of(results, "electricity_first_steam_last", "year_plan_80", 48.3)
    check("Table 4: Electricity first and Steam last, 48.3 weeks: a deadlock, replayed firing by firing",
          steam_last["outcome"] == "deadlock" and steam_last["every_firing_was_enabled"] == "yes")
    check("Table 4: in that run Steam lacks steam",
          int(steam_last["in_stock_of_its_own_product"]) < int(steam_last["it_needs_of_its_own_product"]))

    water_last = replay_of(results, "water_supply_last", "year_plan_80", 51.85)
    check("Table 4: Water supply last, 51.85 weeks: a deadlock, replayed firing by firing",
          water_last["outcome"] == "deadlock" and water_last["every_firing_was_enabled"] == "yes")
    check("Table 4: in that run every other transition has fired all of its batches",
          int(water_last["industries_with_batches_left"]) == 1
          and int(water_last["batches_left_of_the_last_industry"]) == 52
          and int(water_last["firings"]) == int(water_last["firings_of_a_completed_run"]) - 52)
    check("Water: the stock that the replay finds is the stock that the water rule gives (7,621 units)",
          int(water_last["in_stock_of_its_own_product"]) == water["left_for_water_supply_with_51_85_weeks"])
    check("Water: no other industry adds more water than it takes, so 7,621 < 39,878 means a deadlock",
          water["left_for_water_supply_with_51_85_weeks"] < water["water_supply_takes"])
    bound_in_tokens = water["one_batch_is_always_left_above_this_many_tokens_of_stock"]
    week_of_water = water["week_of_use_of_water"]
    check("Water: the exact bound is 728,014,501 / 14,040,159 weeks; 51.853 weeks is above it and 51.852 weeks is below it",
          (bound_in_tokens, week_of_water) == (728014501, 14040159)
          and bound_in_tokens == water["taken_by_the_others_in_a_year"] + water["water_supply_takes"] - 1
          and Fraction("51.852") * week_of_water < bound_in_tokens < Fraction("51.853") * week_of_water)

    quarter_week_replays = [replay_of(results, "water_supply_last", "year_plan_80", weeks)
                            for weeks in QUARTER_WEEKS_FROM_1_TO_51_75]
    check("Table 4: Water supply last reaches a deadlock at each of the 204 quarter weeks from 1 to 51.75",
          len(quarter_week_replays) == 204
          and all(replay["outcome"] == "deadlock" and replay["every_firing_was_enabled"] == "yes"
                  for replay in quarter_week_replays))

    check("240 sectors: the run in rounds completes the year with one week of stock",
          completed("rounds", "year_plan_240", 1) == 1)
    check("240 sectors: Electricity first and Steam last reaches a deadlock with 48.3 weeks",
          replay_of(results, "electricity_first_steam_last", "year_plan_240", 48.3)["outcome"] == "deadlock")
    water_last_240 = replay_of(results, "water_supply_last", "year_plan_240", 51.85)
    check("240 sectors: Water supply last reaches a deadlock with 51.85 weeks, with every other transition done",
          water_last_240["outcome"] == "deadlock" and int(water_last_240["industries_with_batches_left"]) == 1)

    # ------------------------------------------------------------------
    # Section 6.5  The steam rule
    # ------------------------------------------------------------------
    check("Steam: a batch of Electricity takes 284,826 units of steam", steam["electricity_takes"] == 284826)
    at_13, at_9, at_48_3, at_26 = (steam_by_stock[weeks] for weeks in ("13", "9", "48.3", "26"))
    check("Steam: with 13 weeks the stock is 3,989,089 = 14 x 284,826 + 1,525",
          (at_13["opening_stock_of_steam"], at_13["whole_batches_of_electricity_k"], at_13["tokens_left_over_r"])
          == ("3989089", "14", "1525"))
    check("Steam: with 9 weeks 198,243 units are left over, and Steam never lacks steam",
          at_9["tokens_left_over_r"] == "198243" and at_9["inside_a_range"] == "no")
    check("Steam: with 48.3 weeks k = 52 and 10,048 units are left over",
          (at_48_3["whole_batches_of_electricity_k"], at_48_3["tokens_left_over_r"]) == ("52", "10048"))
    check("Steam: at 26 weeks k = 28",
          at_26["whole_batches_of_electricity_k"] == "28" and at_26["inside_a_range"] == "yes")
    whole_weeks_in_a_range = [weeks for weeks in range(1, 53) if steam_by_stock[str(weeks)]["inside_a_range"] == "yes"]
    check("Steam: among whole weeks, the stocks in a range are 13, 26 and 39", whole_weeks_in_a_range == [13, 26, 39])
    check("Steam: 13 x 22,027 = 286,351 is just above 284,826",
          13 * steam["steam_takes"] == 286351 and 286351 > steam["electricity_takes"])

    # ------------------------------------------------------------------
    # Section 7.  Random runs and the z-test (Table 5)
    # ------------------------------------------------------------------
    def experiments_of(group, net):
        return [experiment for experiment in EXPERIMENTS if experiment["group"] == group and experiment["net"] == net]

    for net in ("year_plan_80", "year_plan_240", "pure_80", "pure_240"):
        group = "pure_net" if net.startswith("pure") else "completion_by_stock"
        check("Table 5: 10,000 runs at 1, 2, 4, 9, 13, 17, 22, 26, 35 and 52 weeks (" + net + ")",
              [(e["weeks"], e["runs"]) for e in experiments_of(group, net)]
              == [(weeks, 10000) for weeks in (1, 2, 4, 9, 13, 17, 22, 26, 35, 52)])
        if net.startswith("pure"):
            check("Table 5: 10,000 runs at 1, 2, 4, 9 and 13 weeks with the opening stock of the year-plan net (" + net + ")",
                  [(e["weeks"], e["runs"]) for e in experiments_of("pure_net_same_opening_stock", net)]
                  == [(weeks, 10000) for weeks in (1, 2, 4, 9, 13)])
    check("Table 5: 10,000 runs at 13.5, 14.25, 14.5, 14.75 and 15.5 weeks (Section 8.3)",
          [(e["weeks"], e["runs"]) for e in experiments_of("palay", "year_plan_80")]
          == [(weeks, 10000) for weeks in (13.5, 14.25, 14.5, 14.75, 15.5)])
    check("Table 5: 100,000 runs at 17, 22, 26 and 35 weeks (and at 26.140625 weeks, for the note)",
          [(e["weeks"], e["runs"]) for e in experiments_of("rare_deadlocks", "year_plan_80")]
          == [(weeks, 100000) for weeks in (17, 22, 26, 26.140625, 35)])
    check("Table 5: 2,000 runs at every quarter week from 1 to 30",
          [(e["weeks"], e["runs"]) for e in experiments_of("every_quarter_week", "year_plan_80")]
          == [(weeks, 2000) for weeks in QUARTER_WEEKS_FROM_1_TO_30])
    random_replays = [replay_of(results, "rare_deadlocks", "year_plan_80", 26.140625),
                      replay_of(results, "steam_ranges", "year_plan_80", 26.95)]
    check("Programs: two random runs that reach a deadlock were replayed",
          all(replay["outcome"] == "deadlock" for replay in random_replays))

    # ------------------------------------------------------------------
    # Section 8.1  Completion by stock (Table 6)
    # ------------------------------------------------------------------
    stocks_with_a_deadlock = [weeks for weeks in (1, 2, 4, 9, 13, 17, 22, 26, 35, 52)
                              if stopped("completion_by_stock", "year_plan_80", weeks) > 0]
    check("Table 6: some random run reaches a deadlock at 1, 2, 4, 9, 13, 17 and 26 weeks",
          stocks_with_a_deadlock == [1, 2, 4, 9, 13, 17, 26])
    check("Among 100,000 runs, none reaches a deadlock at 35 weeks",
          stopped("rare_deadlocks", "year_plan_80", 35) == 0)
    for weeks in (2, 4, 9):
        check("With 240 sectors fewer runs complete at %d weeks, and the two ranges do not overlap" % weeks,
              share("completion_by_stock", "year_plan_240", weeks) < share("completion_by_stock", "year_plan_80", weeks)
              and different("completion_by_stock", "year_plan_240", "completion_by_stock", "year_plan_80", weeks, weeks))
    for net in ("year_plan_80", "year_plan_240"):
        check("The share is lower with 13 weeks than with 9 weeks, and the ranges do not overlap (" + net + ")",
              share("completion_by_stock", net, 13) < share("completion_by_stock", net, 9)
              and different("completion_by_stock", net, "completion_by_stock", net, 13, 9))
        held_by_steam = groups_of(results, "completion_by_stock", net, 13)["runs_held_by_steam"]
        check("At 13 weeks, the deadlocks that are not held by steam are fewer than the deadlocks at 9 weeks (" + net + ")",
              stopped("completion_by_stock", net, 13) - held_by_steam < stopped("completion_by_stock", net, 9))

    # ------------------------------------------------------------------
    # Section 8.2  Stocks at which the steam rule applies (Figure 2, Table 7)
    # ------------------------------------------------------------------
    def quarter(weeks):
        return share("every_quarter_week", "year_plan_80", weeks)

    check("Figure 2: outside the ranges the share rises in general: 3.5, 6.25, 10 and 12.75 weeks",
          quarter(3.5) < quarter(6.25) < quarter(10) < quarter(12.75))
    falls = falls_outside_the_ranges(results)
    check("Figure 2: the rise is not regular; the one fall whose two ranges do not overlap is at 14.5 weeks",
          len(falls) > 0 and [weeks for weeks, overlap in falls if not overlap] == [14.5])
    check("Figure 2: the stocks 3.5, 6.25, 10, 12.75 and 13.25 are outside the ranges, and 3.75, 6.5, 10.25 and 13 inside",
          all(steam_by_stock[weeks]["inside_a_range"] == "no" for weeks in ("3.5", "6.25", "10", "12.75", "13.25"))
          and all(steam_by_stock[weeks]["inside_a_range"] == "yes" for weeks in ("3.75", "6.5", "10.25", "13")))
    check("Figure 2: inside a range the share is lower than at the stock beside it",
          quarter(3.75) < quarter(3.5) and quarter(6.5) < quarter(6.25) and quarter(10.25) < quarter(10)
          and quarter(13) < quarter(12.75) and quarter(13) < quarter(13.25))

    for weeks, group in STOCKS_OF_THE_STEAM_TABLE:
        rule = steam_by_stock[weeks_as_text(weeks)]
        record = groups_of(results, group, "year_plan_80", weeks)
        k = rule["whole_batches_of_electricity_k"]
        leads = record["in_those_runs__batches_of_electricity_ahead_of_steam"]        # for example {'14': 1402}
        check("Table 7, %s weeks: in every run held by steam, Electricity is exactly k = %s batches ahead" % (
              weeks_as_text(weeks), k),
              set(leads) <= {k} and sum(leads.values()) == record["runs_held_by_steam"])
        check("Table 7, %s weeks: the runs held by steam are exactly the runs that end with too little steam for a batch of Steam"
              % weeks_as_text(weeks),
              record["runs_held_by_steam"] == record["runs_that_end_with_too_little_steam_for_a_batch_of_steam"]
              == record["of_those_runs__held_by_steam"])
        low, high = z_test_range(record["runs_held_by_steam"], record["runs"])
        check("Table 7, %s weeks: the chance P_k lies inside the range of the observed share" % weeks_as_text(weeks),
              low <= float(rule["chance_of_a_deadlock_at_steam_percent"]) <= high)
        check("Table 7, %s weeks: the groups were found for every stopped run" % weeks_as_text(weeks),
              record["stopped_runs"] == stopped(group, "year_plan_80", weeks))
        if weeks <= 26.95:
            check("Section 6.5: at %s weeks some run brings Electricity k batches ahead" % weeks_as_text(weeks),
                  record["runs_held_by_steam"] > 0)

    check("240 sectors: the same batches of Electricity and Steam are in the 240-sector net",
          steam["same_numbers_in_the_240_sector_net"] is True)
    steam_240 = groups_of(results, "completion_by_stock", "year_plan_240", 13)
    too_little_steam = steam_240["runs_that_end_with_too_little_steam_for_a_batch_of_steam"]
    check("240 sectors, 13 weeks: every run that ends with too little steam has Electricity 14 batches ahead",
          set(steam_240["in_those_runs_too__batches_of_electricity_ahead_of_steam"]) == {"14"}
          and sum(steam_240["in_those_runs_too__batches_of_electricity_ahead_of_steam"].values()) == too_little_steam)
    check("240 sectors, 13 weeks: every run held by steam is one of them",
          steam_240["of_those_runs__held_by_steam"] == steam_240["runs_held_by_steam"])
    check("240 sectors, 13 weeks: in the others, Steam lacks a second product too",
          steam_240["of_those_runs__not_held_by_steam_and_steam_lacks_another_product_too"]
          == too_little_steam - steam_240["runs_held_by_steam"] > 0)
    low, high = z_test_range(too_little_steam, steam_240["runs"])
    check("240 sectors, 13 weeks: the chance P_14 lies inside the range of the share of these runs",
          low <= float(steam_by_stock["13"]["chance_of_a_deadlock_at_steam_percent"]) <= high)

    # ------------------------------------------------------------------
    # Section 8.3  Groups that hold a run
    # ------------------------------------------------------------------
    at_13 = groups_of(results, "completion_by_stock", "year_plan_80", 13)
    at_17 = groups_of(results, "rare_deadlocks", "year_plan_80", 17)
    at_26 = groups_of(results, "rare_deadlocks", "year_plan_80", 26)
    for weeks, record in ((13, at_13), (17, at_17), (26, at_26)):
        check("Groups: at %d weeks more than 90%% of the deadlocked runs are held by one industry" % weeks,
              record["runs_by_kind_of_group"].get(ONE_INDUSTRY, 0) > 0.9 * record["stopped_runs"])
    check("Groups: at 26 weeks all deadlocked runs are held by one industry, and it is Steam",
          at_26["runs_by_kind_of_group"].get(ONE_INDUSTRY, 0) == at_26["stopped_runs"]
          and at_26["groups_of_one_industry__which_industry"] == {"Steam": at_26["stopped_runs"]})
    check("Groups: in no run of the paper does a stuck industry wait for no stuck industry (the third kind of group)",
          all(NO_MAKER not in record["groups_by_kind"] for record in results["groups"].values()))
    check("Groups: at 13 weeks no run has groups of two kinds, so 'Steam in 1,317 of these runs' counts runs",
          set(at_13["runs_by_kind_of_group"]) <= {ONE_INDUSTRY, SEVERAL_INDUSTRIES})
    industries_at_17 = at_17["groups_of_one_industry__which_industry"]
    check("Groups: at 17 weeks the industry is most often Support activities to agriculture, forestry and fishing",
          max(industries_at_17, key=industries_at_17.get) == "Support activities to agriculture, forestry and fishing")

    def held_by_several(weeks):
        record = groups_of(results, "completion_by_stock", "year_plan_80", weeks)
        return record["runs_by_kind_of_group"].get(SEVERAL_INDUSTRIES, 0) / record["stopped_runs"]

    check("Groups: with less stock (9, 4 and 2 weeks), groups of several industries hold a larger part than at 13 weeks",
          all(held_by_several(weeks) > held_by_several(13) for weeks in (9, 4, 2)))
    for weeks in (2, 4, 9, 13):
        record = groups_of(results, "completion_by_stock", "year_plan_80", weeks)
        check("Groups: at %d weeks every deadlocked run is held by one industry or by several, so the two counts add up" % weeks,
              set(record["runs_by_kind_of_group"]) <= {ONE_INDUSTRY, SEVERAL_INDUSTRIES}
              and sum(record["runs_by_kind_of_group"].values()) == stopped("completion_by_stock", "year_plan_80", weeks))

    # Palay
    palay_stocks = (13.5, 14.25, 14.5, 14.75, 15.5)
    check("Palay: the stocks 13.5, 14.25, 14.5, 14.75 and 15.5 weeks are outside the ranges of the steam rule",
          all(steam_by_stock[weeks_as_text(weeks)]["inside_a_range"] == "no" for weeks in palay_stocks))
    check("Palay: more runs reach a deadlock at 14.5 weeks than at 14.25 and at 14.75 weeks, and the ranges do not overlap",
          all(stopped("palay", "year_plan_80", 14.5) > stopped("palay", "year_plan_80", beside)
              and different("palay", "year_plan_80", "palay", "year_plan_80", 14.5, beside) for beside in (14.25, 14.75)))
    for weeks, lead in ((13.5, "15"), (14.5, "16"), (15.5, "17")):
        record = groups_of(results, "palay", "year_plan_80", weeks)
        leads = record["in_those_runs__batches_of_food_manufacture_ahead_of_palay"]
        check("Palay, %s weeks: in every run held by Palay, Manufacture of food products is exactly %s batches ahead" % (
              weeks_as_text(weeks), lead),
              set(leads) == {lead} and sum(leads.values()) == record["runs_held_by_palay"])
        check("Palay, %s weeks: the groups were found for every stopped run" % weeks_as_text(weeks),
              record["stopped_runs"] == stopped("palay", "year_plan_80", weeks))
    at_14_5 = groups_of(results, "palay", "year_plan_80", 14.5)
    check("Palay: at 14.5 weeks Palay holds more than half of the runs that reach a deadlock",
          at_14_5["runs_held_by_palay"] > 0.5 * at_14_5["stopped_runs"])
    palay = plan80["palay"]
    check("Palay: Manufacture of food products takes most of the palay, and other industries and imports also add palay",
          palay["taken_by_manufacture_of_food_products"] > 0.9 * palay["week_of_use"]
          and palay["other_industries_that_add_it"] > 0 and palay["import_delivery"] > 0)

    # ------------------------------------------------------------------
    # Section 8.4  Random runs of the pure net (Table 8)
    # ------------------------------------------------------------------
    check("Pure net: at 13, 17, 22, 26, 35 and 52 weeks no run of either pure net reached a deadlock among 10,000",
          all(stopped("pure_net", net, weeks) == 0 for net in ("pure_80", "pure_240") for weeks in (13, 17, 22, 26, 35, 52)))
    for net, year_plan in (("pure_80", "year_plan_80"), ("pure_240", "year_plan_240")):
        check("Pure net: more runs complete than in the year-plan net at 2 and 4 weeks (" + net + ")",
              all(share("pure_net", net, weeks) > share("completion_by_stock", year_plan, weeks) for weeks in (2, 4)))
        check("Pure net: from the opening stock of the year-plan net, its share at 2 weeks is higher (" + net + ")",
              share("pure_net_same_opening_stock", net, 2) > share("pure_net", net, 2))
    check("Pure net: every deadlocked run of the 80-sector pure net was held by a group of several industries",
          all(set(groups_of(results, "pure_net", "pure_80", weeks)["runs_by_kind_of_group"]) <= {SEVERAL_INDUSTRIES}
              for weeks in (1, 2, 4, 9)))

    # ------------------------------------------------------------------
    # Section 9.  Discussion
    # ------------------------------------------------------------------
    at_12_5 = run_of(results, "every_quarter_week", "year_plan_80", 12.5)
    at_14_5_runs = run_of(results, "palay", "year_plan_80", 14.5)
    check("Discussion: about 99% of random runs complete at 12.5 weeks, and the share at 14.5 weeks is below 99%, with its whole range",
          at_12_5["completed"] >= 0.99 * at_12_5["runs"]
          and z_test_range(at_14_5_runs["completed"], at_14_5_runs["runs"])[1] < 99)

    # ------------------------------------------------------------------
    # Section 10.  Conclusion
    # ------------------------------------------------------------------
    check("Conclusion: random runs complete the year in most cases from 9 weeks (more than 90% at 9 weeks)",
          share("completion_by_stock", "year_plan_80", 9) > 0.9)
    inside = quarter_weeks_inside_a_range(results)
    outside_from_17 = [run_of(results, "every_quarter_week", "year_plan_80", weeks)
                       for weeks in QUARTER_WEEKS_FROM_1_TO_30 if weeks >= 17 and weeks not in inside]
    check("Conclusion: and in almost all cases from 17 weeks, outside the ranges (more than 99.9%)",
          sum(row["stopped"] for row in outside_from_17) < 0.001 * sum(row["runs"] for row in outside_from_17))

    # ------------------------------------------------------------------
    # The note "changes from the second draft"
    # ------------------------------------------------------------------
    check("Note: with 100,000 runs at 26.140625 weeks (printed as 26.14 in the second draft), 1 run reaches a deadlock",
          stopped("rare_deadlocks", "year_plan_80", 26.140625) == 1)
    _, outside = second_draft_shares_inside_its_range(results)
    check("Note: the exceptions are 26 weeks with 80 sectors, and 9 and 13 weeks with 240 sectors",
          outside == [("year_plan_80", 26), ("year_plan_240", 9), ("year_plan_240", 13)])


def all_checks_pass(results, quiet=False):
    """Run the checks. Returns True if every sentence is supported."""
    passed.clear()
    failed.clear()
    check_everything(results)
    if not quiet:
        for sentence in passed:
            print("   ok      " + sentence)
    for sentence in failed:
        print("   FAILED  " + sentence)
    return not failed


def main():
    start_of_step(9, "Check the sentences",
                  "do the results still support the sentences that are typed in the paper?")
    if not all_checks_pass(read_the_results()):
        stop("%d of %d checks failed (marked FAILED above). The paper is not written.\n"
             "Either the results changed, or these sentences must be changed in paper/text_part*.tex."
             % (len(failed), len(passed) + len(failed)))
    print()
    print("All %d checks passed: the results support the typed sentences of the paper." % len(passed))


if __name__ == "__main__":
    main()
