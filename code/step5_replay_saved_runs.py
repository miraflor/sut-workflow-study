"""
STEP 5  -  REPLAY THE SAVED RUNS
================================

The question
    The simulator says that a run ended in a deadlock. Is that true?

Why this step exists
    simulator.c is written to be fast, with lists that are easy to get wrong.
    This step is a second program that is written to be plainly right. It fires
    a saved run again, one firing at a time, and looks at every input directly.
    It uses Python whole numbers, which have no size limit, and it computes the
    opening stock itself (Equation 6, with exact fractions). So a run passes the
    replay only if it is a run of the net from exactly that opening stock.

What it checks for each saved run
    1. Every firing was enabled at the moment it was made.
    2. At the end: can anything still fire?
           every batch has fired                     ->  "completed"
           batches are left and nothing can fire     ->  "deadlock"
           batches are left and something can fire   ->  "stopped, but not a deadlock"
                                                         (the rule "rounds" stops when the next
                                                          transition of the round cannot fire)

    Example of a result (Water supply fires last, 51.85 weeks of stock):
        7,592 of 7,644 firings; deadlock; only Water supply has batches left (52);
        it needs 39,878 tokens of its own product and 7,621 are in stock.

Reads      results/runs/NAME.order.txt     the firings of the first stopped run (step 4)
           results/plans/                  the plans (step 2)
Writes     results/replays.csv             one line per replayed run
Run it     python code/step5_replay_saved_runs.py      (6 seconds)
Paper      Section 6.4 (Table 4) and Section 7 ("Programs")
"""
from shared import (BATCHES_PER_YEAR, RESULTS, RUNS, load_plan, opening_stock, weeks_as_text,
                    write_csv, start_of_step, end_of_step, stop)
from list_of_experiments import EXPERIMENTS


# ======================================================================
# 1. REPLAY ONE RUN
# ======================================================================

def replay(plan, weeks, order):
    """Fire the transitions of `order` one by one from the opening stock.

    `order` is a list of transition numbers, as the simulator saves them:
    0, 1, 2, ... are the industries; after them come the import deliveries,
    one for each imported product.

    Returns the stock and the batches left at the end, and whether any industry
    or import delivery can still fire.
    """
    number_of_products = plan.number_of_products
    number_of_industries = plan.number_of_industries

    # Plain Python whole numbers (no size limit).
    takes = plan.takes.tolist()                       # takes[product][industry]
    adds = plan.adds.tolist()
    import_delivery = plan.import_delivery.tolist()
    imported_products = [product for product in range(number_of_products) if import_delivery[product] > 0]

    stock = opening_stock(plan.week_of_use, weeks)
    batches_left = [BATCHES_PER_YEAR] * number_of_industries
    deliveries_left = [BATCHES_PER_YEAR] * len(imported_products)

    def is_enabled(industry):
        if batches_left[industry] == 0:
            return False
        return all(stock[product] >= takes[product][industry] for product in range(number_of_products))

    number_of_transitions = number_of_industries + len(imported_products)
    for position, transition in enumerate(order, start=1):
        if not 0 <= transition < number_of_transitions:
            stop("Replay: firing %d names transition %d, which this net does not have." % (position, transition))
        if transition < number_of_industries:
            industry = transition
            if not is_enabled(industry):
                stop("Replay: firing %d (%s) was not enabled." % (position, plan.industry_names[industry]))
            for product in range(number_of_products):
                stock[product] += adds[product][industry] - takes[product][industry]
            batches_left[industry] -= 1
        else:
            delivery = transition - number_of_industries
            if deliveries_left[delivery] == 0:
                stop("Replay: firing %d is an import delivery, but none is left." % position)
            product = imported_products[delivery]
            stock[product] += import_delivery[product]
            deliveries_left[delivery] -= 1

    something_can_fire = (any(is_enabled(industry) for industry in range(number_of_industries))
                          or any(left > 0 for left in deliveries_left))
    return stock, batches_left, something_can_fire


def outcome_of(batches_left, something_can_fire, firings, firings_of_a_completed_run):
    if firings == firings_of_a_completed_run:
        return "completed"
    if sum(batches_left) > 0 and not something_can_fire:
        return "deadlock"
    return "stopped, but not a deadlock"


# ======================================================================
# 2. MAIN
# ======================================================================

def main():
    start_of_step(5, "Replay the saved runs",
                  "is each saved run a deadlock, when it is fired again with exact whole numbers?")

    plans = {}
    rows = []
    for experiment in EXPERIMENTS:
        if not experiment["replay"]:
            continue
        net = experiment["net"]
        if net not in plans:
            plans[net] = load_plan(net)
        plan = plans[net]
        imported = int((plan.import_delivery > 0).sum())
        firings_of_a_completed_run = BATCHES_PER_YEAR * (plan.number_of_industries + imported)

        if not (RUNS / (experiment["name"] + ".result.txt")).exists():
            stop("The runs of step 4 are missing. Run it first:  python code/step4_run_the_experiments.py")

        row = {
            "experiment": experiment["name"],
            "net": net,
            "weeks": weeks_as_text(experiment["weeks"]),
            "rule": experiment["rule"],
            "first": experiment["first"] or "",
            "last": experiment["last"] or "",
        }

        # The simulator saves an order only if a run of the experiment stopped.
        order_file = RUNS / (experiment["name"] + ".order.txt")
        if not order_file.exists():
            row.update({"outcome": "no run of this experiment stopped"})
            rows.append(row)
            continue
        order = [int(line) for line in order_file.read_text().split()]

        stock, batches_left, something_can_fire = replay(plan, experiment["weeks"], order)
        industries_with_batches_left = [j for j in range(plan.number_of_industries) if batches_left[j] > 0]
        row.update({
            "outcome": outcome_of(batches_left, something_can_fire, len(order), firings_of_a_completed_run),
            "every_firing_was_enabled": "yes",            # otherwise replay() has stopped the program
            "firings": len(order),
            "firings_of_a_completed_run": firings_of_a_completed_run,
            "industries_with_batches_left": len(industries_with_batches_left),
        })

        # For the industry that fires last (Steam or Water supply): how much of
        # its own product does it need, and how much is in stock?
        if experiment["last"] is not None:
            industry = plan.industry_number(experiment["last"])
            own_product = industry                     # the product has the same number as the industry
            row.update({
                "batches_left_of_the_last_industry": batches_left[industry],
                "it_needs_of_its_own_product": int(plan.takes[own_product, industry]),
                "in_stock_of_its_own_product": stock[own_product],
            })
        rows.append(row)

    # Every line of a CSV table needs the same columns: fill the missing ones with nothing.
    columns = ["experiment", "net", "weeks", "rule", "first", "last", "outcome", "every_firing_was_enabled",
               "firings", "firings_of_a_completed_run", "industries_with_batches_left",
               "batches_left_of_the_last_industry", "it_needs_of_its_own_product", "in_stock_of_its_own_product"]
    rows = [{column: row.get(column, "") for column in columns} for row in rows]

    outcomes = [row["outcome"] for row in rows]
    print("%d saved runs were replayed. Every firing of every run was enabled when it was made." % len(rows))
    for outcome in sorted(set(outcomes)):
        print("   %4d  %s" % (outcomes.count(outcome), outcome))

    path = RESULTS / "replays.csv"
    write_csv(path, rows)
    end_of_step([path])


if __name__ == "__main__":
    main()
