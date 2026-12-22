"""
STEP 2  -  BUILD THE PLANS
==========================

The question
    The supply and use tables give yearly totals in million pesos. What does ONE
    batch of each industry take and add, in whole numbers of tokens?

The idea, step by step (paper, Sections 5.1 to 5.3)
    1. Batches   Divide every yearly flow by 52. One batch of an industry takes
                 1/52 of its yearly inputs and adds 1/52 of its yearly outputs.
    2. Units     Tokens are whole numbers, but flows go from thousands of pesos
                 to billions. So each product gets its own unit, a power of ten,
                 chosen so that a typical flow of the product is about 100,000 tokens.
    3. Rounding  Each flow per batch, in its unit, is rounded to a whole number.

    Before that, this step checks what the paper says about the tables
    (Section 4): every product balances, and the 80-sector tables are the
    240-sector tables added up.

    Example (80 sectors, the product steam). Its unit is 0.00001 million pesos
    (10 pesos). The Steam industry makes 159,563.4 million pesos of steam in the
    year. One batch is 159,563.4 / 52 = 3,068.5 million pesos, or 306,853 tokens.

The pure net (paper, Section 6.6)
    Many industries use a product that they also make (a "self-loop").
    Example: one batch of Steam takes 22,027 tokens of steam and adds 306,853.
    The pure net replaces this by the net effect: take 0, add 284,826.
    The totals of the year stay the same. Only the need to have the product
    in stock before making more of it is gone.

Reads      data/tables80/*.csv       (80 products and industries)
           data/tables/*.csv         (240 products and industries)
           data/classification.csv   (which of the 240 codes belong to which of the 80 groups)
Writes     results/plans/year_plan_80.npz    the plan, for the Python steps
           results/plans/year_plan_80.txt    the same plan, for the simulator
           ... the same two files for pure_80, year_plan_240 and pure_240
           results/plans/year_plan_80.week_of_use.txt   (and for 240)
           results/plan_summary.json         counts and values that the paper quotes
Run it     python code/step2_build_the_plans.py      (1 second)
Paper      Sections 4, 5 and 6.6
"""
from dataclasses import dataclass
import csv

import numpy as np

from shared import (BATCHES_PER_YEAR, DATA, PLANS, RESULTS, TABLE_FOLDERS, Plan, plan_file, opening_stock,
                    value_in_trillion_pesos, write_json, start_of_step, end_of_step, stop, must_hold)

# A typical flow of a product per batch should be about 10^5 = 100,000 tokens.
DIGITS_OF_A_TYPICAL_FLOW = 5


# ======================================================================
# 1. READ THE TABLES
# ======================================================================

def read_csv(path):
    """A CSV file as its header (a list of column names) and its rows (lists of text)."""
    with open(path, newline="", encoding="utf-8") as file:
        rows = list(csv.reader(file))
    return rows[0], rows[1:]


def read_product_by_industry_table(path):
    """supply.csv or use.csv. Each row is a product: its code, its name, then one
    number per industry. Returns the numbers, the product codes, the product
    names and the industry codes."""
    header, rows = read_csv(path)
    numbers = np.array([[float(cell) for cell in row[2:]] for row in rows])
    product_codes = [row[0] for row in rows]
    product_names = [row[1] for row in rows]
    industry_codes = header[2:]
    return numbers, product_codes, product_names, industry_codes


@dataclass
class Tables:
    """One version of the supply and use tables (80 or 240 sectors), in million pesos.
    Rows are products, columns are industries."""
    supply: np.ndarray           # supply[i, j]       output of product i by industry j        (paper: V)
    use: np.ndarray              # use[i, j]          use of product i by industry j           (paper: U)
    imports: np.ndarray          # imports[i]         imports of product i                     (paper: M)
    final_demand: np.ndarray     # final_demand[i]    PSA's final demand for product i         (paper: f)
    product_codes: list
    product_names: list
    industry_codes: list
    industry_names: list


def read_the_tables(folder):
    """Read one version of the tables, and stop if the files do not fit together."""
    if not (folder / "supply.csv").exists():
        stop("The tables are missing in " + str(folder) + ". The folder data/ of the repository holds them.")

    supply, product_codes, product_names, industry_codes = read_product_by_industry_table(folder / "supply.csv")
    use, product_codes_of_use, _, industry_codes_of_use = read_product_by_industry_table(folder / "use.csv")
    must_hold(product_codes == product_codes_of_use and industry_codes == industry_codes_of_use,
              "supply.csv and use.csv list the same products and industries in the same order")
    must_hold(product_codes == industry_codes,
              "product j and industry j have the same code (the code relies on this to find an industry's own product)")

    header, rows = read_csv(folder / "product_accounts.csv")
    must_hold([row[0] for row in rows] == product_codes, "product_accounts.csv lists the same products")
    imports = np.array([float(row[header.index("total_imports")]) for row in rows])
    final_demand = np.array([float(row[header.index("final_demand")]) for row in rows])

    header, rows = read_csv(folder / "industries.csv")
    must_hold([row[0] for row in rows] == industry_codes, "industries.csv lists the same industries")
    industry_names = [row[1] for row in rows]

    must_hold((supply >= 0).all() and (use >= 0).all() and (imports >= 0).all(),
              "no output, input or import of the tables is negative")
    return Tables(supply, use, imports, final_demand, product_codes, product_names, industry_codes, industry_names)


# ======================================================================
# 2. CHECK WHAT THE PAPER SAYS ABOUT THE TABLES (Section 4)
# ======================================================================

def largest_imbalance(tables):
    """ "The tables balance": for every product,

        output + imports  =  use by industries + final demand.

    Returns the largest difference between the two sides, in million pesos, and
    the name of its product. PSA publishes rounded cells, so a small difference remains.
    """
    difference = (tables.supply.sum(axis=1) + tables.imports
                  - tables.use.sum(axis=1) - tables.final_demand)
    worst = int(np.abs(difference).argmax())
    return float(abs(difference[worst])), tables.product_names[worst]


def largest_difference_from_240_added_up(tables80, tables240):
    """ "The tables are combined by summing the rows and the columns of each group."
    Add up the 240-sector tables over PSA's 80 groups and compare them, cell by
    cell, with the 80-sector tables in data/tables80/. Returns the largest
    difference in million pesos (it is 0).
    """
    header, rows = read_csv(DATA / "classification.csv")
    code_240 = [row[header.index("code_240")] for row in rows]
    code_80 = [row[header.index("code_80")] for row in rows]
    must_hold(code_240 == tables240.product_codes, "classification.csv lists the 240 codes in the order of the tables")

    # belongs[g, c] = 1 if code c of the 240 belongs to group g of the 80
    belongs = np.zeros((len(tables80.product_codes), len(code_240)))
    for c, code in enumerate(code_80):
        belongs[tables80.product_codes.index(code), c] = 1

    differences = [
        belongs @ tables240.supply @ belongs.T - tables80.supply,
        belongs @ tables240.use @ belongs.T - tables80.use,
        belongs @ tables240.imports - tables80.imports,
        belongs @ tables240.final_demand - tables80.final_demand,
    ]
    return float(max(np.abs(difference).max() for difference in differences))


def facts_about_the_80_groups():
    """Section 4 of the paper: PSA's classification puts each of the 240 codes into one of 80 groups."""
    header, rows = read_csv(DATA / "classification.csv")
    group_of_each_code = [row[header.index("name_80")] for row in rows]
    codes_per_group = {group: group_of_each_code.count(group) for group in set(group_of_each_code)}
    return {
        "codes": len(group_of_each_code),
        "groups": len(codes_per_group),
        "groups_with_a_single_code": sum(1 for count in codes_per_group.values() if count == 1),
        "codes_in_manufacture_of_food_products": codes_per_group["Manufacture of food products"],
    }


# ======================================================================
# 3. FROM YEARLY FLOWS TO WHOLE TOKENS PER BATCH
# ======================================================================

def unit_of_each_product(use_per_batch, supply_per_batch, imports_per_batch):
    """Equation 2 of the paper. The unit of a product is a power of ten (in
    million pesos, like the flows), chosen from the median of its positive flows
    per batch, so that this typical flow is about 100,000 tokens."""
    number_of_products = use_per_batch.shape[0]
    unit = np.empty(number_of_products)
    for product in range(number_of_products):
        positive_flows = np.concatenate([
            use_per_batch[product][use_per_batch[product] > 0],
            supply_per_batch[product][supply_per_batch[product] > 0],
            [imports_per_batch[product]] if imports_per_batch[product] > 0 else [],
        ])
        must_hold(len(positive_flows) > 0, "every product has at least one positive flow")
        typical_flow = np.median(positive_flows)
        unit[product] = 10.0 ** (np.round(np.log10(typical_flow)) - DIGITS_OF_A_TYPICAL_FLOW)
    return unit


def round_half_up(numbers):
    """Round to whole numbers; a half is rounded up (2.5 -> 3)."""
    return np.floor(numbers + 0.5).astype(np.int64)


def build_year_plan(net, tables):
    """Equations 2 to 5 of the paper: the plan of the year-plan net."""
    # Move 1: batches. One batch is 1/52 of the year.
    use_per_batch = tables.use / BATCHES_PER_YEAR
    supply_per_batch = tables.supply / BATCHES_PER_YEAR
    imports_per_batch = tables.imports / BATCHES_PER_YEAR

    # Move 2: units. One unit per product (a column vector, so that each row is divided by its unit).
    unit = unit_of_each_product(use_per_batch, supply_per_batch, imports_per_batch)

    # Move 3: rounding.
    takes = round_half_up(use_per_batch / unit[:, None])               # Equation 3
    adds = round_half_up(supply_per_batch / unit[:, None])
    import_delivery = round_half_up(imports_per_batch / unit)

    # What is left for final users per batch: the remainder of the rounded table.   Equation 4
    # (PSA's own column of final demand is not rounded separately: the remainder
    #  makes the rounded table balance exactly, which Proposition 1 needs.)
    final_demand = adds.sum(axis=1) + import_delivery - takes.sum(axis=1)
    must_hold((final_demand >= 0).all(), "after rounding, no product has less supply than use")

    return Plan(net=net, takes=takes, adds=adds, import_delivery=import_delivery,
                final_demand=final_demand,
                week_of_use=takes.sum(axis=1),                         # Equation 5
                million_pesos_per_token=unit,
                product_names=tables.product_names, industry_names=tables.industry_names,
                industry_codes=tables.industry_codes)


def build_pure_plan(net, year_plan):
    """Section 6.6 of the paper: the same plan without self-loops.

    returned[i, j] is what a batch of industry j both takes from product i and
    adds to it: the smaller of the two numbers. It is deducted from both.

        Steam and steam:   takes 22,027, adds 306,853   ->   takes 0, adds 284,826
        a batch that takes 500 of a product and adds 200 of it   ->   takes 300, adds 0
    """
    returned = np.minimum(year_plan.takes, year_plan.adds)
    takes = year_plan.takes - returned
    adds = year_plan.adds - returned

    # Proposition 5: every firing changes the stock exactly as before.
    must_hold(((adds - takes) == (year_plan.adds - year_plan.takes)).all(),
              "the pure net has the same incidence matrix as the year-plan net")

    return Plan(net=net, takes=takes, adds=adds, import_delivery=year_plan.import_delivery,
                final_demand=year_plan.final_demand,
                week_of_use=takes.sum(axis=1),          # smaller than before: `returned` is deducted
                million_pesos_per_token=year_plan.million_pesos_per_token,
                product_names=year_plan.product_names, industry_names=year_plan.industry_names,
                industry_codes=year_plan.industry_codes)


# ======================================================================
# 4. WRITE THE PLANS
# ======================================================================

def write_plan(plan):
    """Write one plan twice: as .npz for the Python steps, as .txt for the simulator."""
    PLANS.mkdir(parents=True, exist_ok=True)

    np.savez(plan_file(plan.net, ".npz"),
             takes=plan.takes, adds=plan.adds, import_delivery=plan.import_delivery,
             final_demand=plan.final_demand, week_of_use=plan.week_of_use,
             million_pesos_per_token=plan.million_pesos_per_token,
             product_names=np.array(plan.product_names), industry_names=np.array(plan.industry_names),
             industry_codes=np.array(plan.industry_codes))

    # The text file that simulator.c reads:
    #   line 1                  number of products, number of industries
    #   one line per product    what each industry takes of it
    #   one line per product    what each industry adds to it
    #   last line               one import delivery of each product
    with open(plan_file(plan.net, ".txt"), "w") as file:
        file.write("%d %d\n" % (plan.number_of_products, plan.number_of_industries))
        for table in (plan.takes, plan.adds):
            for row in table:
                file.write(" ".join(str(int(number)) for number in row) + "\n")
        file.write(" ".join(str(int(number)) for number in plan.import_delivery) + "\n")

    return [plan_file(plan.net, ".npz"), plan_file(plan.net, ".txt")]


def write_week_of_use(plan):
    """One number per line: the week of use of each product. The simulator reads
    this file when the pure net starts from the opening stock of the year-plan net."""
    path = plan_file(plan.net, ".week_of_use.txt")
    np.savetxt(path, plan.week_of_use, fmt="%d")
    return path


# ======================================================================
# 5. COUNTS AND VALUES THAT THE PAPER QUOTES
# ======================================================================

def own_product(plan, industry_name):
    """What one batch of an industry takes from, and adds to, the product with its own number."""
    j = plan.industry_names.index(industry_name)
    return {"takes": int(plan.takes[j, j]), "adds": int(plan.adds[j, j])}


def facts_about_palay(plan):
    """Section 8.3 of the paper: who takes palay and who adds it (80 sectors)."""
    palay_industry = plan.industry_names.index("Palay")
    food_manufacture = plan.industry_names.index("Manufacture of food products")
    palay = palay_industry                    # the product has the same number as the industry
    others_that_add_it = [j for j in range(plan.number_of_industries) if j != palay_industry and plan.adds[palay, j] > 0]
    return {
        "week_of_use": int(plan.week_of_use[palay]),
        "taken_by_manufacture_of_food_products": int(plan.takes[palay, food_manufacture]),
        "other_industries_that_add_it": len(others_that_add_it),
        "import_delivery": int(plan.import_delivery[palay]),
    }


def every_product_place_is_on_a_path(plan):
    """A workflow net needs every place and transition on a path from the start
    to the end (paper, Table 3 and Section 5.2).

    The bookkeeping places put every industry and every import delivery on such
    a path. A product place is on one if
        some transition adds tokens to it       (a batch, or an import delivery), and
        some transition takes tokens from it    (a batch, or the closing, which takes final demand).
    """
    something_adds = (plan.adds.sum(axis=1) > 0) | (plan.import_delivery > 0)
    something_takes = (plan.takes.sum(axis=1) > 0) | (plan.final_demand > 0)
    return bool((something_adds & something_takes).all())


def percent_of_input_use(tokens, plan):
    """The value of `tokens` (one number per cell of the plan) as a percentage of the value of all input use."""
    return float(100 * value_in_trillion_pesos(tokens.sum(axis=1), plan)
                 / value_in_trillion_pesos(plan.week_of_use, plan))


def summary_of(year_plan, pure_plan, tables):
    """Numbers about one version of the tables (80 or 240 sectors)."""
    supply, use, imports = tables.supply, tables.use, tables.imports
    is_a_self_loop = (year_plan.takes > 0) & (year_plan.adds > 0)     # the industry uses the product and makes it
    returned = np.minimum(year_plan.takes, year_plan.adds)            # what the pure net deducts
    has_input = use > 0                                      # an "input link": industry j uses product i
    lost_by_rounding = has_input & (year_plan.takes == 0)    # the link is there, but rounds to 0 tokens
    imported = year_plan.import_delivery > 0

    # The yearly inputs that the rounded plan stands for, in million pesos, to compare with the table.
    rounded_use = BATCHES_PER_YEAR * year_plan.takes * year_plan.million_pesos_per_token[:, None]
    imbalance, product_with_that_imbalance = largest_imbalance(tables)

    return {
        "products": year_plan.number_of_products,
        "industries": year_plan.number_of_industries,
        "imported_products": int(imported.sum()),
        "firings_of_a_completed_run": int(BATCHES_PER_YEAR * (year_plan.number_of_industries + imported.sum())),

        # Section 4: totals of the tables, in trillion pesos
        "output_trillion_pesos": supply.sum() / 1e6,
        "imports_trillion_pesos": imports.sum() / 1e6,
        "intermediate_use_trillion_pesos": use.sum() / 1e6,
        "value_added_trillion_pesos": (supply.sum() - use.sum()) / 1e6,
        "final_demand_trillion_pesos": (supply.sum() + imports.sum() - use.sum()) / 1e6,
        "industries_with_more_than_one_product": int(((supply > 0).sum(axis=0) > 1).sum()),
        # Section 4: "the tables balance"
        "largest_imbalance_of_a_product_million_pesos": imbalance,
        "product_with_the_largest_imbalance": product_with_that_imbalance,

        # Section 5.2: the net is a workflow net
        "every_product_place_is_on_a_path_from_start_to_end":
            every_product_place_is_on_a_path(year_plan) and every_product_place_is_on_a_path(pure_plan),

        # Section 5.3: the effect of rounding
        "input_links": int(has_input.sum()),
        "input_links_rounded_to_zero": int(lost_by_rounding.sum()),
        "percent_of_input_value_on_those_links": float(100 * use[lost_by_rounding].sum() / use.sum()),
        "rounding_changes_percent_of_input_value": float(100 * np.abs(rounded_use - use).sum() / use.sum()),
        "output_links_rounded_to_zero": int(((supply > 0) & (year_plan.adds == 0)).sum()),
        "import_deliveries_rounded_to_zero": int(((imports > 0) & (year_plan.import_delivery == 0)).sum()),
        "industries_whose_inputs_all_round_to_zero": int((year_plan.takes.sum(axis=0) == 0).sum()),
        "smallest_unit_pesos": float(1e6 * year_plan.million_pesos_per_token.min()),
        "largest_unit_pesos": float(1e6 * year_plan.million_pesos_per_token.max()),

        # Section 5.4: the value of the opening stock
        "one_week_of_stock_trillion_pesos":
            value_in_trillion_pesos(opening_stock(year_plan.week_of_use, 1), year_plan),
        "52_weeks_of_stock_trillion_pesos":
            value_in_trillion_pesos(opening_stock(year_plan.week_of_use, 52), year_plan),

        # Sections 5.5 and 6.6: self-loops
        "self_loops": int(is_a_self_loop.sum()),
        "industries_with_a_self_loop": int(is_a_self_loop.any(axis=0).sum()),
        # ... in which the batch takes more of the product than it adds. The pure net keeps the difference as an input.
        "self_loops_in_which_the_batch_takes_more_than_it_adds":
            int((is_a_self_loop & (year_plan.takes > year_plan.adds)).sum()),
        # ... all that the batches take through self-loops, as a share of the value of all input use
        "use_through_self_loops_percent_of_input_use":
            percent_of_input_use(np.where(is_a_self_loop, year_plan.takes, 0), year_plan),
        # ... the part of it that the batch gets back from its own output; the pure net removes this part
        "removed_by_the_pure_net_percent_of_input_use": percent_of_input_use(returned, year_plan),
        "one_week_of_stock_pure_net_trillion_pesos":
            value_in_trillion_pesos(opening_stock(pure_plan.week_of_use, 1), pure_plan),
    }


# ======================================================================
# 6. MAIN
# ======================================================================

def main():
    start_of_step(2, "Build the plans",
                  "what does one batch of each industry take and add, in whole tokens?")

    all_tables = {sectors: read_the_tables(folder) for sectors, folder in TABLE_FOLDERS.items()}

    # ---- What the paper says about the tables ----
    for sectors, tables in all_tables.items():
        imbalance, product = largest_imbalance(tables)
        must_hold(imbalance < 1, "every product of the %s-sector tables balances within 1 million pesos" % sectors)
        print("%3s sectors: every product balances. Largest difference: %.3f million pesos (%s)." % (
            sectors, imbalance, product))
    difference = largest_difference_from_240_added_up(all_tables["80"], all_tables["240"])
    must_hold(difference < 0.001, "the 80-sector tables are the 240-sector tables added up over the 80 groups")
    print("The 80-sector tables are the 240-sector tables added up: largest difference %.6f million pesos." % difference)
    print()

    # ---- The plans ----
    files_written = []
    summary = {}
    for sectors, tables in all_tables.items():
        year_plan = build_year_plan("year_plan_" + sectors, tables)
        pure_plan = build_pure_plan("pure_" + sectors, year_plan)

        files_written += write_plan(year_plan)
        files_written += write_plan(pure_plan)
        files_written.append(write_week_of_use(year_plan))

        summary[sectors] = summary_of(year_plan, pure_plan, tables)
        facts = summary[sectors]
        if sectors == "80":
            # The three self-loops that Section 5.5 of the paper gives as examples.
            facts["examples_of_self_loops"] = {name: own_product(year_plan, name)
                                               for name in ("Steam", "Water supply", "Palay")}
            facts["palay"] = facts_about_palay(year_plan)
        print("%3s sectors: %d input links, %d of them round to zero; %d self-loops in %d industries;" % (
            sectors, facts["input_links"], facts["input_links_rounded_to_zero"],
            facts["self_loops"], facts["industries_with_a_self_loop"]))
        print("             one week of stock is worth %.2f trillion pesos, 52 weeks %.2f; a completed run has %d firings." % (
            facts["one_week_of_stock_trillion_pesos"], facts["52_weeks_of_stock_trillion_pesos"],
            facts["firings_of_a_completed_run"]))

    summary["80_sector_tables_minus_240_added_up_largest_difference_million_pesos"] = difference
    summary["from_240_to_80_sectors"] = facts_about_the_80_groups()

    path = RESULTS / "plan_summary.json"
    write_json(path, summary)
    end_of_step(files_written + [path])


if __name__ == "__main__":
    main()
