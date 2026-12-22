"""
STEP 6  -  THE GROUPS THAT HOLD A RUN
=====================================

The question
    When a run stops in a deadlock, WHICH industries keep it from going on?

The idea (paper, Section 7, "Groups that hold a run")
    At a deadlock, every industry with batches left is "stuck": it lacks an input.

        waits for    stuck industry A waits for stuck industry B if A lacks a
                     product of which a batch of B adds more than it takes.
        holds        a group of stuck industries holds the run if its members
                     wait only for one another: whatever they lack, no stuck
                     industry outside the group adds it.

    This describes the stock at the deadlock. It does not replay the run to
    find what would have happened otherwise.

    Example 1: Steam lacks steam, and only Steam adds steam.
               Steam waits for itself. The group {Steam} holds the run.
    Example 2: A lacks the product of B, and B lacks the product of A.
               The group {A, B} holds the run.
    Example 3: C lacks the product of A, but A does not wait for C.
               C is stuck, but C does not hold the run: it only waits.

How the groups are found
    1. waits_for[A, B]   read from the final stock and the plan
    2. reaches[A, B]     A waits for B directly, or through a chain of others
    3. A is in a group that holds the run if everyone that A reaches also
       reaches A (the chain always comes back). The group of A is A together
       with everyone that A reaches.

What is counted, and in which unit
    runs      each stopped run once, by the kind of its groups
    groups    each group once, by its kind
    groups    for the groups of one industry: how often each industry is one
              (a run with two such groups adds one to each of the two industries)
    runs      the runs that end with too little steam for a batch of Steam; and
              the runs held by Palay, with the lead of its largest customer

Reads      results/runs/NAME.stops.bin     the stopped runs of the experiments with
                                           find_groups = True (step 4)
           results/all_runs.csv            how many runs of each experiment stopped (step 4)
           results/plans/                  the plans (step 2)
Writes     results/groups_that_hold_a_run.json
Run it     python code/step6_groups_that_hold_a_run.py      (8 seconds)
Paper      Sections 8.2 (Table 7), 8.3 and 8.4
"""
from collections import Counter

import numpy as np

from shared import (BATCHES_PER_YEAR, NAMED_INDUSTRIES, RESULTS, RUNS, load_plan, read_all_runs, sectors_of,
                    weeks_as_text, write_json, start_of_step, end_of_step, stop)
from list_of_experiments import EXPERIMENTS

# The ways in which a group can hold a run.
ONE_INDUSTRY = "one industry that lacks a product it makes itself"
SEVERAL_INDUSTRIES = "several industries that wait for one another"
NO_MAKER = "one industry that lacks a product no stuck industry makes"


# ======================================================================
# 1. READ THE STOPPED RUNS OF ONE EXPERIMENT
# ======================================================================

def read_the_stopped_runs(path, plan):
    """The file that the simulator wrote with save_stops=. One record per stopped run:
    the number of the run, its number of firings, the batches left of every
    industry, and the final stock of every product."""
    record = np.dtype([
        ("run", "<i4"),
        ("firings", "<i4"),
        ("batches_left", "<i4", (plan.number_of_industries,)),
        ("stock", "<i8", (plan.number_of_products,)),
    ])
    if path.stat().st_size % record.itemsize != 0:
        stop(path.name + " does not hold a whole number of records. Run step 4 again.")
    stopped_runs = np.fromfile(path, dtype=record)
    if len(stopped_runs) and (stopped_runs["batches_left"].min() < 0 or stopped_runs["batches_left"].max() > BATCHES_PER_YEAR
                              or stopped_runs["stock"].min() < 0):
        stop(path.name + " holds numbers that no run can have. Run step 4 again.")
    return stopped_runs


# ======================================================================
# 2. THE GROUPS THAT HOLD ONE STOPPED RUN
# ======================================================================

def groups_that_hold(plan, batches_left, stock):
    """Returns a list of groups. Each group is a dictionary:
        members    the industries of the group (their numbers)
        kind       one of the kinds above
        products   the products that a member lacks and a member adds
    """
    stuck = np.flatnonzero(batches_left > 0)            # the industries with batches left
    takes = plan.takes[:, stuck]                        # one column per stuck industry
    adds_net = (plan.adds[:, stuck] - takes) > 0        # adds_net[i, B]: a batch of B adds more of i than it takes
    lacks = takes > stock[:, None]                      # lacks[i, A]:    A needs more of product i than is in stock

    # ---- Move 1: who waits for whom ----
    # A waits for B if some product is lacked by A and added by B.
    waits_for = (lacks.T.astype(np.int32) @ adds_net.astype(np.int32)) > 0

    # ---- Move 2: who reaches whom, through chains ----
    # Allow chains through one more industry at a time (Warshall's method):
    # if A reaches C and C reaches B, then A reaches B.
    reaches = waits_for.copy()
    for through in range(len(stuck)):
        reaches |= np.outer(reaches[:, through], reaches[through, :])

    # ---- Move 3: the groups whose chains always come back ----
    # For every pair (A, B): A does not reach B, or B reaches A.
    comes_back = ~reaches | reaches.T
    in_a_group_that_holds = comes_back.all(axis=1)

    groups = []
    already_in_a_group = set()
    for position in np.flatnonzero(in_a_group_that_holds):
        if position in already_in_a_group:
            continue
        members = sorted(set([int(position)]) | set(int(b) for b in np.flatnonzero(reaches[position])))
        already_in_a_group.update(members)

        if len(members) > 1:
            kind = SEVERAL_INDUSTRIES
        elif reaches[position, position]:
            kind = ONE_INDUSTRY
        else:
            kind = NO_MAKER
        lacked_by_a_member = lacks[:, members].any(axis=1)
        added_by_a_member = adds_net[:, members].any(axis=1)
        groups.append({
            "members": [int(stuck[m]) for m in members],
            "kind": kind,
            "products": [int(i) for i in np.flatnonzero(lacked_by_a_member & added_by_a_member)],
        })
    return groups


# ======================================================================
# 3. COUNT OVER ALL STOPPED RUNS OF ONE EXPERIMENT
# ======================================================================

def batches_ahead(run, industry_ahead, industry_behind):
    """How many more batches `industry_ahead` has fired than `industry_behind` when the run stops."""
    return int(run["batches_left"][industry_behind]) - int(run["batches_left"][industry_ahead])


def count_the_groups(plan, stopped_runs):
    """What the paper reports about the stopped runs of one experiment."""
    steam_industry = plan.industry_number("Steam")
    electricity = plan.industry_number("Electricity")
    steam = steam_industry                    # the product steam has the same number as the industry
    # Palay and its largest customer are named only in the 80-sector tables (Section 8.3).
    palay_is_named = "Palay" in NAMED_INDUSTRIES[sectors_of(plan.net)]
    if palay_is_named:
        palay = plan.industry_number("Palay")
        food_manufacture = plan.industry_number("Manufacture of food products")

    runs_by_kind = Counter()                  # each run is counted once, by the kind of its groups
    groups_by_kind = Counter()                # each group is counted once (a run can have more than one)
    the_one_industry = Counter()              # for the groups of one industry: which industry
    groups_per_run = Counter()
    runs_held_by_steam = 0                    # runs with a group that lacks steam
    electricity_ahead = Counter()             # in those runs: batches of Electricity minus batches of Steam
    # The condition of Proposition 4, read directly from the final stock:
    runs_with_too_little_steam = 0            # Steam has batches left, and less steam is in stock than one of them takes
    electricity_ahead_then = Counter()        # in those runs: batches of Electricity minus batches of Steam
    too_little_steam_and_held_by_steam = 0    # how many of those runs are also held by steam
    too_little_steam_and_another_product = 0  # how many are not, and Steam lacks a second product too
    runs_held_by_palay = 0                    # runs with the group {Palay}
    food_manufacture_ahead = Counter()        # in those runs: batches of Manufacture of food products minus batches of Palay

    for run in stopped_runs:
        groups = groups_that_hold(plan, run["batches_left"], run["stock"])
        groups_per_run[len(groups)] += 1

        kinds = sorted(set(group["kind"] for group in groups))
        runs_by_kind[kinds[0] if len(kinds) == 1 else "groups of more than one kind"] += 1

        for group in groups:
            groups_by_kind[group["kind"]] += 1
            if group["kind"] == ONE_INDUSTRY:
                the_one_industry[plan.industry_names[group["members"][0]]] += 1

        # ---- Steam (Section 8.2) ----
        held_by_steam = any(steam in group["products"] for group in groups)
        if held_by_steam:
            runs_held_by_steam += 1
            electricity_ahead[batches_ahead(run, electricity, steam_industry)] += 1

        if run["batches_left"][steam_industry] > 0 and run["stock"][steam] < plan.takes[steam, steam_industry]:
            runs_with_too_little_steam += 1
            electricity_ahead_then[batches_ahead(run, electricity, steam_industry)] += 1
            products_that_steam_lacks = int((plan.takes[:, steam_industry] > run["stock"]).sum())
            if held_by_steam:
                too_little_steam_and_held_by_steam += 1
            elif products_that_steam_lacks > 1:
                too_little_steam_and_another_product += 1

        # ---- Palay (Section 8.3) ----
        if palay_is_named and any(group["members"] == [palay] for group in groups):
            runs_held_by_palay += 1
            food_manufacture_ahead[batches_ahead(run, food_manufacture, palay)] += 1

    counts = {
        "stopped_runs": int(len(stopped_runs)),
        "runs_by_kind_of_group": dict(runs_by_kind),
        "groups_by_kind": dict(groups_by_kind),
        "groups_of_one_industry__which_industry": dict(the_one_industry.most_common()),
        "number_of_groups_per_run": {str(k): n for k, n in sorted(groups_per_run.items())},
        "runs_held_by_steam": runs_held_by_steam,
        "in_those_runs__batches_of_electricity_ahead_of_steam": {str(k): n for k, n in sorted(electricity_ahead.items())},
        "runs_that_end_with_too_little_steam_for_a_batch_of_steam": runs_with_too_little_steam,
        "in_those_runs_too__batches_of_electricity_ahead_of_steam": {str(k): n for k, n in sorted(electricity_ahead_then.items())},
        "of_those_runs__held_by_steam": too_little_steam_and_held_by_steam,
        "of_those_runs__not_held_by_steam_and_steam_lacks_another_product_too": too_little_steam_and_another_product,
    }
    if palay_is_named:
        counts["runs_held_by_palay"] = runs_held_by_palay
        counts["in_those_runs__batches_of_food_manufacture_ahead_of_palay"] = {
            str(k): n for k, n in sorted(food_manufacture_ahead.items())}
    return counts


# ======================================================================
# 4. MAIN
# ======================================================================

def main():
    start_of_step(6, "The groups that hold a run",
                  "when a run stops in a deadlock, which industries keep it from going on?")

    all_runs = read_all_runs()
    plans = {}
    results = {}
    for experiment in EXPERIMENTS:
        if not experiment["find_groups"]:
            continue
        net = experiment["net"]
        if net not in plans:
            plans[net] = load_plan(net)

        path = RUNS / (experiment["name"] + ".stops.bin")
        if not path.exists():
            stop("The runs of step 4 are missing. Run it first:  python code/step4_run_the_experiments.py")
        stopped_runs = read_the_stopped_runs(path, plans[net])
        if len(stopped_runs) != all_runs[experiment["name"]]["stopped"]:
            stop(path.name + " holds %d stopped runs, but results/all_runs.csv counts %d. Run step 4 again." % (
                len(stopped_runs), all_runs[experiment["name"]]["stopped"]))

        counts = count_the_groups(plans[net], stopped_runs)
        counts = dict(net=net, weeks=weeks_as_text(experiment["weeks"]), runs=experiment["runs"], **counts)
        results[experiment["name"]] = counts

        by_kind = counts["runs_by_kind_of_group"]
        print("%-58s %5d stopped:  %5d one industry, %5d several, %5d held by steam" % (
            experiment["name"], counts["stopped_runs"], by_kind.get(ONE_INDUSTRY, 0),
            by_kind.get(SEVERAL_INDUSTRIES, 0), counts["runs_held_by_steam"]), flush=True)

    path = RESULTS / "groups_that_hold_a_run.json"
    write_json(path, results)
    end_of_step([path])


if __name__ == "__main__":
    main()
