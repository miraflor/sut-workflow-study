"""
STEP 1  -  THE SMALL EXAMPLE
============================

If you read only one file of this code, read this one. It holds the whole idea
of the study in a net that is small enough to count by hand.

The question
    Three industries each fire 3 batches. From a given opening stock, does every
    order of the 9 batches complete the year? Do some orders? None?

The example (paper, Section 2, Table 1)
                     takes from the stock          adds to the stock
                   crops   goods   power
    Farming          1       1       2             6 crops
    Factory          2       1       2             6 goods
    Power plant      1       2       1             6 power

    A batch can fire only if everything it takes is in stock ("it is enabled").
    Start with the stock (crops, goods, power) = (4, 4, 5):

        Order A   Power plant, Farming, Factory, and the same again, two more times.
                  All 9 batches fire. The year is completed.

        Order B   Factory, Factory.
                  The stock is now (0, 14, 1). No crops are left, and every batch
                  needs crops, so nothing can fire. This is a deadlock, with
                  7 batches left.

    Same stock, same batches, same totals for the year. Only the order differs.

What this step computes, for each opening stock in the list below
    - how many of the 1,680 orders complete the year, reach a deadlock,
      or are not allowed (the order asks for a batch that is not enabled,
      while another batch is)
    - whether any run can reach a deadlock
    - the share of random runs that complete the year (exact, no sampling)
    - the property of the net: sound, relaxed sound, or not relaxed sound

Reads      nothing
Writes     results/small_example.csv
Run it     python code/step1_small_example.py        (1 second)
Paper      Section 2 (Table 2) and Section 3 (soundness)
"""
from fractions import Fraction
from itertools import permutations
import math

from shared import RESULTS, write_csv, start_of_step, end_of_step, must_hold


# ======================================================================
# 1. THE EXAMPLE
# ======================================================================

INDUSTRIES = ["Farming", "Factory", "Power plant"]
BATCHES_EACH = 3

#          crops goods power
TAKES = [
    (1, 1, 2),       # one batch of Farming takes this
    (2, 1, 2),       # one batch of Factory
    (1, 2, 1),       # one batch of the Power plant
]
ADDS = [
    (6, 0, 0),       # one batch of Farming adds 6 crops
    (0, 6, 0),       # one batch of Factory adds 6 goods
    (0, 0, 6),       # one batch of the Power plant adds 6 power
]
# Each industry takes 1 unit of the product that it adds (Farming takes 1 crop,
# Factory 1 good, the Power plant 1 power). The paper calls this a self-loop:
# the industry needs its own product in stock before it can make more of it.

# One batch of every industry takes 4 crops, 4 goods and 5 power together.
USE_OF_ONE_BATCH_OF_EACH = (4, 4, 5)

# The opening stocks of the paper, as (crops, goods, power). The second entry
# says how many "batches of use" the stock is, when it is such a multiple
# (rounded up to whole units). Example: 0.75 x (4, 4, 5) = (3, 3, 3.75) -> (3, 3, 4).
OPENING_STOCKS = [
    ((3, 3, 4), 0.75),
    ((4, 4, 5), 1),
    ((6, 6, 7), None),
    ((6, 6, 8), 1.5),
    ((9, 9, 12), 2.25),
    ((10, 10, 9), None),
    ((10, 10, 10), None),
    ((10, 10, 13), 2.5),
]

ALL_BATCHES_LEFT = (BATCHES_EACH, BATCHES_EACH, BATCHES_EACH)

# The two orders of the paper's text, as industry numbers (0 = Farming, 1 = Factory, 2 = Power plant).
ORDER_A = (2, 0, 1, 2, 0, 1, 2, 0, 1)         # Power plant, Farming, Factory, three times
ORDER_B = (1, 1, 1, 0, 0, 0, 2, 2, 2)         # it begins with Factory, Factory


# ======================================================================
# 2. THE MOVES OF A PETRI NET: "IS IT ENABLED?" AND "FIRE"
# ======================================================================

def is_enabled(stock, batches_left, industry):
    """An industry can fire if it has a batch left and all its inputs are in stock."""
    if batches_left[industry] == 0:
        return False
    for product in range(3):
        if stock[product] < TAKES[industry][product]:
            return False
    return True


def enabled_industries(stock, batches_left):
    return [industry for industry in range(3) if is_enabled(stock, batches_left, industry)]


def fire(stock, batches_left, industry):
    """Fire one batch: take the inputs, add the outputs, count the batch as done.
    Returns the new stock and the new batches left (the old ones are not changed)."""
    new_stock = tuple(stock[product] - TAKES[industry][product] + ADDS[industry][product]
                      for product in range(3))
    new_batches_left = tuple(batches_left[k] - (1 if k == industry else 0) for k in range(3))
    return new_stock, new_batches_left


# ======================================================================
# 3. ORDERS: FOLLOW EACH OF THE 1,680 ORDERS OF THE 9 BATCHES
# ======================================================================

def all_orders():
    """Every way to put 3 batches of each industry in a row.
    An order is a tuple like (0, 1, 2, 0, 1, 2, 0, 1, 2): 0 = Farming, 1 = Factory, 2 = Power plant."""
    nine_batches = [0] * BATCHES_EACH + [1] * BATCHES_EACH + [2] * BATCHES_EACH
    return sorted(set(permutations(nine_batches)))


def follow(order, opening_stock):
    """Fire the batches in the given order. Returns one of these words:

    'completes'    every batch of the order could fire
    'deadlock'     the next batch of the order is not enabled, and no other batch is either
    'not allowed'  the next batch of the order is not enabled, but another batch is:
                   this order is not a run of the net, and it shows no deadlock
    """
    stock, batches_left = opening_stock, ALL_BATCHES_LEFT
    for industry in order:
        if not is_enabled(stock, batches_left, industry):
            if enabled_industries(stock, batches_left):
                return "not allowed"
            return "deadlock"
        stock, batches_left = fire(stock, batches_left, industry)
    return "completes"


# ======================================================================
# 4. RUNS: WHAT CAN HAPPEN WHEN ANY ENABLED BATCH MAY FIRE
# ======================================================================

def a_deadlock_can_be_reached(opening_stock):
    """Visit every marking that some run can reach. A deadlock is a marking
    with batches left in which nothing is enabled."""
    to_visit = [(opening_stock, ALL_BATCHES_LEFT)]
    visited = set()
    while to_visit:
        marking = to_visit.pop()
        if marking in visited:
            continue
        visited.add(marking)
        stock, batches_left = marking
        can_fire = enabled_industries(stock, batches_left)
        if sum(batches_left) > 0 and not can_fire:
            return True
        for industry in can_fire:
            to_visit.append(fire(stock, batches_left, industry))
    return False


def chance_that_a_random_run_completes(opening_stock):
    """In a random run, one enabled batch is chosen with equal chances at every
    step. This returns the exact chance that such a run completes the year.

    The chance from a marking is the average of the chances from the markings
    that one firing leads to. `known` remembers markings already computed."""
    known = {}

    def chance_from(stock, batches_left):
        marking = (stock, batches_left)
        if marking in known:
            return known[marking]
        can_fire = enabled_industries(stock, batches_left)
        if sum(batches_left) == 0:
            answer = Fraction(1)                    # the year is completed
        elif not can_fire:
            answer = Fraction(0)                    # a deadlock
        else:
            total = sum(chance_from(*fire(stock, batches_left, industry)) for industry in can_fire)
            answer = total / len(can_fire)
        known[marking] = answer
        return answer

    return chance_from(opening_stock, ALL_BATCHES_LEFT)


def property_of_the_net(orders_that_complete, deadlock_reachable):
    """The soundness property (paper, Section 3).

    sound               no run can reach a deadlock
    relaxed sound       some run completes the year (it contains every batch,
                        so every transition lies on a run that reaches the end)
    not relaxed sound   no run completes the year
    """
    if not deadlock_reachable:
        return "sound"
    if orders_that_complete > 0:
        return "relaxed sound"
    return "not relaxed sound"


# ======================================================================
# 5. MAIN
# ======================================================================

def describe(opening_stock, batches_of_use, orders):
    """Everything this step computes for one opening stock, as one row of the table."""
    outcomes = [follow(order, opening_stock) for order in orders]
    deadlock_reachable = a_deadlock_can_be_reached(opening_stock)
    chance = chance_that_a_random_run_completes(opening_stock)
    return {
        "crops": opening_stock[0],
        "goods": opening_stock[1],
        "power": opening_stock[2],
        "batches_of_use": "" if batches_of_use is None else batches_of_use,
        "orders_that_complete": outcomes.count("completes"),
        "orders_that_reach_a_deadlock": outcomes.count("deadlock"),
        "orders_that_are_not_allowed": outcomes.count("not allowed"),
        "a_deadlock_can_be_reached": "yes" if deadlock_reachable else "no",
        "random_runs_that_complete_percent": 100 * float(chance),
        "property_of_the_net": property_of_the_net(outcomes.count("completes"), deadlock_reachable),
    }


def main():
    start_of_step(1, "The small example",
                  "from each opening stock, which orders of the 9 batches complete the year?")

    orders = all_orders()
    must_hold(len(orders) == 1680, "9 batches, 3 of each kind, can be put in 1,680 orders")
    # Section 3 of the paper says this about the example:
    must_hold(all(TAKES[j][j] > 0 and ADDS[j][j] > 0 for j in range(3)),
              "each industry of the small example uses the product that it makes (a self-loop)")

    # The two orders that the paper describes in words, from the stock (4, 4, 5).
    print("Order A from (4, 4, 5):", follow(ORDER_A, (4, 4, 5)))
    print("Order B from (4, 4, 5):", follow(ORDER_B, (4, 4, 5)))
    must_hold(follow(ORDER_A, (4, 4, 5)) == "completes" and follow(ORDER_B, (4, 4, 5)) == "deadlock",
              "from (4, 4, 5) order A completes the year and order B reaches a deadlock")
    print()

    rows = []
    for opening_stock, batches_of_use in OPENING_STOCKS:
        if batches_of_use is not None:
            expected = tuple(math.ceil(batches_of_use * use) for use in USE_OF_ONE_BATCH_OF_EACH)
            must_hold(expected == opening_stock, "the batches of use give the opening stock of the table")
        row = describe(opening_stock, batches_of_use, orders)
        rows.append(row)
        print("stock %-13s complete %5d   deadlock %5d   not allowed %4d   random runs that complete %5.1f%%   %s" % (
            str(opening_stock), row["orders_that_complete"], row["orders_that_reach_a_deadlock"],
            row["orders_that_are_not_allowed"], row["random_runs_that_complete_percent"],
            row["property_of_the_net"]))

    path = RESULTS / "small_example.csv"
    write_csv(path, rows)
    end_of_step([path])


if __name__ == "__main__":
    main()
