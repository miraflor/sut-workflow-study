"""
THE LIST OF EXPERIMENTS  -  every set of runs that the paper reports
====================================================================

This file does nothing when you run it. Step 4 reads the list and makes the runs.

One experiment = many runs of ONE net, from ONE opening stock, with ONE rule.
Example: "10,000 random runs of the 80-sector net with 9 weeks of stock".

Each experiment in the list is a dictionary:

    name          made from the three parts below; used for the result files
    group         which table, figure or section of the paper it belongs to
    net           year_plan_80, pure_80, year_plan_240 or pure_240
    weeks         the opening stock, in weeks of use
    runs          how many runs
    seed          the starting point of the random numbers (same seed, same runs)
    rule          "random"  one enabled transition is chosen with equal chances
                  "rounds"  every import delivery once, then every industry once, 52 times
    last          an industry that fires only when no other transition can fire, or None
    first         an industry that fires whenever it is enabled, or None
    week_of_use_from   None, or the net whose opening stock is used in place of the net's own
    find_groups   True if step 6 looks for the groups that hold the stopped runs
    replay        True if step 5 replays the first stopped run with exact whole numbers

The list has 400 experiments. Together they are about 1.4 million runs and take
60 to 90 minutes on one processor core.
"""
from shared import experiment_name

EXPERIMENTS = []


def add(group, net, weeks, runs, seed, rule="random", last=None, first=None,
        week_of_use_from=None, find_groups=False, replay=False):
    """Put one experiment on the list."""
    EXPERIMENTS.append({
        "name": experiment_name(group, net, weeks),
        "group": group,
        "net": net,
        "weeks": weeks,
        "runs": runs,
        "seed": seed,
        "rule": rule,
        "last": last,
        "first": first,
        "week_of_use_from": week_of_use_from,
        "find_groups": find_groups,
        "replay": replay,
    })


# The opening stocks of Table 6, in weeks of use.
STOCKS_OF_TABLE_6 = [1, 2, 4, 9, 13, 17, 22, 26, 35, 52]

# Every quarter week: 1, 1.25, 1.5, ...
QUARTER_WEEKS_FROM_1_TO_30 = [quarters / 4 for quarters in range(4, 121)]
QUARTER_WEEKS_FROM_1_TO_51_75 = [quarters / 4 for quarters in range(4, 208)]


# ----------------------------------------------------------------------
# GROUP "completion_by_stock"                          Paper: Table 6
# 10,000 random runs at each stock, for the 80-sector and the 240-sector net.
# Step 6 looks for the groups that hold the stopped runs at the stocks that
# Section 8.3 and Table 7 report.
# ----------------------------------------------------------------------
for weeks in STOCKS_OF_TABLE_6:
    add("completion_by_stock", "year_plan_80", weeks, runs=10_000, seed=12345,
        find_groups=weeks in (2, 4, 9, 13))
    add("completion_by_stock", "year_plan_240", weeks, runs=10_000, seed=2401,
        find_groups=weeks == 13)


# ----------------------------------------------------------------------
# GROUP "pure_net"                                     Paper: Table 8
# The same stocks for the net without self-loops. Its stock is measured in
# weeks of its own use, which is smaller because own use is deducted.
# ----------------------------------------------------------------------
for weeks in STOCKS_OF_TABLE_6:
    add("pure_net", "pure_80", weeks, runs=10_000, seed=12345,
        find_groups=weeks in (1, 2, 4, 9))
    add("pure_net", "pure_240", weeks, runs=10_000, seed=2401)


# ----------------------------------------------------------------------
# GROUP "pure_net_same_opening_stock"                  Paper: Section 8.4
# The net without self-loops, started from the opening stock of the year-plan net.
# ----------------------------------------------------------------------
for weeks in [1, 2, 4, 9, 13]:
    add("pure_net_same_opening_stock", "pure_80", weeks, runs=10_000, seed=12345,
        week_of_use_from="year_plan_80")
    add("pure_net_same_opening_stock", "pure_240", weeks, runs=10_000, seed=2401,
        week_of_use_from="year_plan_240")


# ----------------------------------------------------------------------
# GROUP "rare_deadlocks"                               Paper: Sections 8.1, 8.3
# 100,000 random runs at stocks where deadlocks are rare.
# The stock 26.140625 weeks is used only by the note on the second draft:
# that draft found it as a stock at which every run completes, and printed it as 26.14.
# ----------------------------------------------------------------------
for weeks in [17, 22, 26, 26.140625, 35]:
    add("rare_deadlocks", "year_plan_80", weeks, runs=100_000, seed=4242,
        find_groups=weeks in (17, 26),
        replay=weeks == 26.140625)


# ----------------------------------------------------------------------
# GROUP "every_quarter_week"                           Paper: Figure 2
# 2,000 random runs at every quarter week of stock from 1 to 30 weeks.
# ----------------------------------------------------------------------
for weeks in QUARTER_WEEKS_FROM_1_TO_30:
    add("every_quarter_week", "year_plan_80", weeks, runs=2_000, seed=31337)


# ----------------------------------------------------------------------
# GROUP "steam_ranges"                                 Paper: Table 7
# 10,000 random runs at stocks inside the ranges of the steam condition
# (16.75, 19.5, 23.25, 26.95, 29.75) and at stocks beside them.
# ----------------------------------------------------------------------
for weeks in [12.75, 13.25, 16.5, 16.75, 19.25, 19.5, 19.75, 23, 23.25, 23.5, 26.95, 29.75]:
    add("steam_ranges", "year_plan_80", weeks, runs=10_000, seed=777,
        find_groups=weeks in (16.75, 19.5, 23.25, 26.95, 29.75),
        replay=weeks == 26.95)


# ----------------------------------------------------------------------
# GROUP "palay"                                        Paper: Section 8.3
# 10,000 random runs at 13.5, 14.5 and 15.5 weeks, where Palay holds most of the
# runs that reach a deadlock, and at 14.25 and 14.75 weeks for comparison.
# All five stocks are outside the ranges of the steam rule.
# ----------------------------------------------------------------------
for weeks in [13.5, 14.25, 14.5, 14.75, 15.5]:
    add("palay", "year_plan_80", weeks, runs=10_000, seed=2026, find_groups=True)


# ----------------------------------------------------------------------
# GROUP "rounds"                                       Paper: Table 4, Proposition 2
# Every import delivery once, then every industry once, 52 times. No chance.
# With 1 week of stock the run completes. With 0.9 weeks it cannot continue.
# ----------------------------------------------------------------------
add("rounds", "year_plan_80", 1, runs=1, seed=1, rule="rounds")
add("rounds", "year_plan_80", 0.9, runs=1, seed=1, rule="rounds", replay=True)
add("rounds", "year_plan_240", 1, runs=1, seed=1, rule="rounds")


# ----------------------------------------------------------------------
# GROUP "electricity_first_steam_last"                 Paper: Table 4, Section 6.5
# Electricity fires whenever it is enabled; Steam fires only when nothing
# else can fire. The other choices are random.
# ----------------------------------------------------------------------
for net in ["year_plan_80", "year_plan_240"]:
    add("electricity_first_steam_last", net, 48.3, runs=1, seed=99,
        first="Electricity", last="Steam", replay=True)


# ----------------------------------------------------------------------
# GROUP "water_supply_last"                            Paper: Table 4, Section 6.4
# Water supply fires only when nothing else can fire. The other choices are random.
# With 51.85 weeks of stock, for both nets; and for the 80-sector net at
# every quarter week of stock from 1 to 51.75 weeks.
# ----------------------------------------------------------------------
for net in ["year_plan_80", "year_plan_240"]:
    add("water_supply_last", net, 51.85, runs=5, seed=7, last="Water supply", replay=True)

for weeks in QUARTER_WEEKS_FROM_1_TO_51_75:
    add("water_supply_last", "year_plan_80", weeks, runs=5, seed=7, last="Water supply", replay=True)
