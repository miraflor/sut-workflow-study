"""
STEP 3  -  THE STEAM RULE AND THE WATER RULE
============================================

The question
    Before any run is made: at which opening stocks does the condition for a
    deadlock at steam hold, and what does the water rule give? Arithmetic on the
    plan of step 2 answers it.

PART A   The steam rule (paper, Section 6.5, Proposition 4)

    Only Steam and Electricity touch the product steam:

        one batch of Steam         takes  22,027   and adds 306,853   (net: + 284,826)
        one batch of Electricity   takes 284,826

    So one batch of Steam adds, net, exactly what one batch of Electricity takes,
    and the stock of steam is always

        opening stock  +  284,826 x (batches of Steam fired - batches of Electricity fired)

    Write the opening stock as   284,826 x k + r   (k whole batches of Electricity,
    r tokens left over). Electricity can get at most k batches ahead of Steam.
    When it is k ahead, r tokens of steam are left. If r is less than 22,027,
    Steam cannot fire either, nothing else adds steam, and the run is in a deadlock.

    Example, 13 weeks:  3,989,089 = 14 x 284,826 +   1,525.     1,525 <  22,027: the condition holds.
    Example,  9 weeks:  2,761,677 =  9 x 284,826 + 198,243.   198,243 >= 22,027: Steam never lacks steam.

    What the rule says, and what it does not say
        It says:      at a stock where the condition holds, EVERY run in which
                      Electricity gets k batches ahead of Steam reaches a deadlock.
        It does not:  say that such a run exists at that stock (Electricity also
                      needs its other inputs). The paper shows such runs at the
                      stocks of Table 7 and at 48.3 weeks (Table 4).
        The chance P_k (below) is exact for the two industries taken alone, and
        an approximation for the whole net, where they sometimes wait for other inputs.

PART B   The water rule (paper, Section 6.4)

    One batch of Water supply takes 39,878 tokens of its own product. No other
    industry adds more water than it takes, and water is not imported. If all the
    others fire all their batches before Water supply fires one, they take a known
    amount out of the stock of water (727,974,624 tokens). With 51.85 weeks of
    stock, 7,621 tokens are left. Water supply needs 39,878, so it can never fire.

Reads      results/plans/year_plan_80.npz, year_plan_240.npz
Writes     results/steam_and_water.json        the numbers of both rules
           results/steam_rule_by_stock.csv     one line per opening stock: k, r, inside a range or not
Run it     python code/step3_steam_and_water.py      (1 second)
Paper      Sections 6.4, 6.5 and 8.2 (Table 7)
"""
from math import ceil, comb

from shared import (BATCHES_PER_YEAR, RESULTS, load_plan, opening_stock_of_one_product, weeks_as_text,
                    with_commas, write_json, write_csv, start_of_step, end_of_step, must_hold)
from list_of_experiments import EXPERIMENTS


# ======================================================================
# PART A.  THE STEAM RULE
# ======================================================================

def facts_about_steam(plan):
    """Read from the plan the numbers of the rule, and check what the rule rests on."""
    steam_industry = plan.industry_number("Steam")
    electricity = plan.industry_number("Electricity")
    steam = steam_industry                 # the product steam has the same number as the industry Steam

    users = [int(j) for j in range(plan.number_of_industries) if plan.takes[steam, j] > 0]
    makers = [int(j) for j in range(plan.number_of_industries) if plan.adds[steam, j] > 0]
    must_hold(sorted(users) == sorted([steam_industry, electricity]), "only Steam and Electricity use steam")
    must_hold(makers == [steam_industry], "only Steam makes steam")
    must_hold(plan.import_delivery[steam] == 0, "steam is not imported")
    must_hold(plan.final_demand[steam] == 0, "final users take no steam")

    facts = {
        "steam_takes": int(plan.takes[steam, steam_industry]),             #  22,027
        "steam_adds": int(plan.adds[steam, steam_industry]),               # 306,853
        "electricity_takes": int(plan.takes[steam, electricity]),          # 284,826
        "week_of_use_of_steam": int(plan.week_of_use[steam]),              # 306,853 = 22,027 + 284,826
    }
    must_hold(facts["steam_adds"] - facts["steam_takes"] == facts["electricity_takes"],
              "a batch of Steam adds, net, what a batch of Electricity takes")
    return facts


def steam_at(weeks, facts):
    """The steam rule at one opening stock (Proposition 4).

    Returns the opening stock of steam, k (whole batches of Electricity in it),
    r (tokens left over), and whether the condition of the rule holds: then
    every run in which Electricity gets k batches ahead reaches a deadlock.
    """
    stock_of_steam = opening_stock_of_one_product(facts["week_of_use_of_steam"], weeks)
    k, r = divmod(stock_of_steam, facts["electricity_takes"])
    condition_holds = (r < facts["steam_takes"]) and (k <= BATCHES_PER_YEAR)
    return stock_of_steam, k, r, condition_holds


def chance_that_electricity_gets_ahead(k):
    """Equation 8 of the paper: the chance P_k that Electricity gets k batches
    ahead of Steam, for the two industries taken alone.

    While both industries can fire, the next of the two to fire is Electricity
    with chance one half. "Batches of Electricity minus batches of Steam" then
    moves one step up or one step down with equal chances. It must reach +k
    within 2 x 52 - k steps. The reflection principle gives

        P_k = Pr[X >= 52] + Pr[X >= 53],     X = number of heads in (104 - k) coin tosses.

    In the whole net the two industries sometimes wait for another input, so
    for a random run of the net P_k is an approximation. Table 7 of the paper
    compares it with the runs.
    """
    tosses = 2 * BATCHES_PER_YEAR - k
    if tosses < 0:
        return 0.0

    def chance_of_at_least(heads):
        if heads > tosses:
            return 0.0
        return sum(comb(tosses, x) for x in range(heads, tosses + 1)) / 2 ** tosses

    return chance_of_at_least(BATCHES_PER_YEAR) + chance_of_at_least(BATCHES_PER_YEAR + 1)


def ranges_of_the_steam_rule(facts):
    """The stocks at which the condition of the steam rule holds come in narrow ranges.

    The opening stock of steam is the stock in weeks times 306,853, rounded up
    to a whole token. The condition r < 22,027 holds when this number is

        from   k x 284,826      up to   k x 284,826 + 22,026      (both ends included).

    In weeks (divide by 306,853): the stocks above (k x 284,826 - 1) / 306,853,
    up to and including (k x 284,826 + 22,026) / 306,853. The "- 1" is there
    because of the rounding up: a stock just below k x 284,826 tokens already
    counts as k x 284,826. Each range is 0.072 weeks wide, and a new range
    begins every 0.928 weeks, for k = 1, 2, ..., 52.
    """
    week = facts["week_of_use_of_steam"]
    weeks_between_ranges = facts["electricity_takes"] / week             # 0.928
    width_of_a_range = facts["steam_takes"] / week                       # 0.072
    ranges = []
    for k in range(1, BATCHES_PER_YEAR + 1):
        first_tokens = k * facts["electricity_takes"]
        last_tokens = first_tokens + facts["steam_takes"] - 1
        ranges.append({"k": k,
                       "above_weeks": (first_tokens - 1) / week,         # this stock itself is not in the range
                       "up_to_weeks": last_tokens / week})               # this stock is the last one in the range
    return weeks_between_ranges, width_of_a_range, ranges


# ======================================================================
# PART B.  THE WATER RULE
# ======================================================================

def facts_about_water(plan):
    """What the other industries take from the stock of water in a year, and
    what Water supply needs to fire."""
    water_supply = plan.industry_number("Water supply")
    water = water_supply                   # the product has the same number as the industry

    others = [j for j in range(plan.number_of_industries) if j != water_supply]
    must_hold(plan.import_delivery[water] == 0, "water is not imported")
    must_hold(all(plan.adds[water, j] <= plan.takes[water, j] for j in others),
              "no other industry adds more water than it takes")

    taken_by_others_per_batch = int(sum(plan.takes[water, j] - plan.adds[water, j] for j in others))
    return {
        "water_supply_takes": int(plan.takes[water, water_supply]),          # 39,878
        "water_supply_adds": int(plan.adds[water, water_supply]),            # 21,262,884
        "week_of_use_of_water": int(plan.week_of_use[water]),                # 14,040,159
        # By the state equation, this is what the place of water has lost when every
        # other transition has fired all its batches and Water supply none, in any order.
        "taken_by_the_others_in_a_year": BATCHES_PER_YEAR * taken_by_others_per_batch,
    }


def water_left_for_water_supply(weeks, facts):
    """Tokens of water in stock when all the others have finished and Water supply has not started."""
    stock_of_water = opening_stock_of_one_product(facts["week_of_use_of_water"], weeks)
    return stock_of_water - facts["taken_by_the_others_in_a_year"]


def stocks_that_always_leave_one_batch(facts):
    """With enough stock, the others always leave at least the tokens of one batch of Water supply.

    The opening stock of water must be at least  727,974,624 + 39,878  tokens.
    Because the stock is rounded up to a whole token, this holds exactly for
    the stocks of MORE THAN

        (727,974,624 + 39,878 - 1) / 14,040,159  =  728,014,501 / 14,040,159  weeks,

    which is 51.85229747... weeks. The paper gives this fraction, and names the
    stock 51.853, the bound rounded up to 3 decimals.

    Returns the tokens above the fraction bar, the bound in weeks, and 51.853.
    """
    needed = facts["taken_by_the_others_in_a_year"] + facts["water_supply_takes"]
    bound_in_tokens = needed - 1                                           # 728,014,501
    bound = bound_in_tokens / facts["week_of_use_of_water"]                # 51.85229747...
    return bound_in_tokens, bound, ceil(1000 * bound) / 1000              # ..., 51.853


# ======================================================================
# MAIN
# ======================================================================

def stocks_to_list():
    """Every quarter week from 1 to 52, and every other stock of an experiment
    with the 80-sector year-plan net."""
    stocks = {quarters / 4 for quarters in range(4, 52 * 4 + 1)}
    stocks |= {experiment["weeks"] for experiment in EXPERIMENTS if experiment["net"] == "year_plan_80"}
    return sorted(stocks)


def main():
    start_of_step(3, "The steam rule and the water rule",
                  "at which opening stocks can the year stop because of steam, or of water?")
    plan = load_plan("year_plan_80")

    # ---- Part A: steam ----
    steam = facts_about_steam(plan)
    weeks_between_ranges, width_of_a_range, ranges = ranges_of_the_steam_rule(steam)

    # The 240-sector net has the same two industries with the same batches,
    # so the rule and its chances are the same for both nets (paper, Section 8.2).
    same_in_the_240_sector_net = (facts_about_steam(load_plan("year_plan_240")) == steam)

    rows = []
    for weeks in stocks_to_list():
        stock_of_steam, k, r, condition_holds = steam_at(weeks, steam)
        chance = 100 * chance_that_electricity_gets_ahead(k) if condition_holds else 0.0
        rows.append({
            "weeks": weeks_as_text(weeks),
            "opening_stock_of_steam": stock_of_steam,
            "whole_batches_of_electricity_k": k,
            "tokens_left_over_r": r,
            "inside_a_range": "yes" if condition_holds else "no",
            "chance_of_a_deadlock_at_steam_percent": chance,       # P_k of Equation 8
        })

    print("STEAM   One batch of Steam takes %s and adds %s. One batch of Electricity takes %s." % (
        with_commas(steam["steam_takes"]), with_commas(steam["steam_adds"]), with_commas(steam["electricity_takes"])))
    print("        A range is %.3f weeks wide and begins every %.3f weeks:" % (width_of_a_range, weeks_between_ranges))
    print("        it covers %.1f%% of the stocks from its beginning to the beginning of the next." % (
        100 * width_of_a_range / weeks_between_ranges))
    print("        The last range ends at %.2f weeks." % ranges[-1]["up_to_weeks"])
    print("        The 240-sector net has the same numbers: %s." % ("yes" if same_in_the_240_sector_net else "NO"))
    for weeks in (9, 13, 26, 48.3):
        stock_of_steam, k, r, condition_holds = steam_at(weeks, steam)
        if condition_holds:
            verdict = "the condition holds, P_k = %.4f%%" % (100 * chance_that_electricity_gets_ahead(k))
        else:
            verdict = "Steam never lacks steam"
        print("        %5s weeks: %10s = %2d x %s + %7s   ->  %s" % (
            weeks_as_text(weeks), with_commas(stock_of_steam), k, with_commas(steam["electricity_takes"]),
            with_commas(r), verdict))

    # ---- Part B: water ----
    water = facts_about_water(plan)
    left_at_51_85 = water_left_for_water_supply(51.85, water)
    bound_in_tokens, bound, bound_rounded_up = stocks_that_always_leave_one_batch(water)
    print()
    print("WATER   One batch of Water supply takes %s of its own product." % with_commas(water["water_supply_takes"]))
    print("        The others take %s from the stock of water in a year." % with_commas(water["taken_by_the_others_in_a_year"]))
    print("        With 51.85 weeks of stock they leave %s: not enough for one batch." % with_commas(left_at_51_85))
    print("        With more than %s / %s = %.6f weeks they always leave enough for one batch; so from %.3f weeks." % (
        with_commas(bound_in_tokens), with_commas(water["week_of_use_of_water"]), bound, bound_rounded_up))

    summary = {
        "steam": dict(steam,
                      weeks_between_ranges=weeks_between_ranges,
                      width_of_a_range_in_weeks=width_of_a_range,
                      width_of_a_range_as_percent_of_the_weeks_between_ranges=100 * width_of_a_range / weeks_between_ranges,
                      last_range_ends_at_weeks=ranges[-1]["up_to_weeks"],
                      same_numbers_in_the_240_sector_net=same_in_the_240_sector_net,
                      ranges=ranges),
        "water": dict(water,
                      left_for_water_supply_with_51_85_weeks=left_at_51_85,
                      one_batch_is_always_left_above_this_many_tokens_of_stock=bound_in_tokens,
                      one_batch_is_always_left_above_weeks=bound,
                      one_batch_is_always_left_from_weeks_rounded_up=bound_rounded_up),
    }
    summary_path = RESULTS / "steam_and_water.json"
    table_path = RESULTS / "steam_rule_by_stock.csv"
    write_json(summary_path, summary)
    write_csv(table_path, rows)
    end_of_step([summary_path, table_path])


if __name__ == "__main__":
    main()
