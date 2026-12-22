# Can a year of production always be completed?

Code, results, paper and slides of the CS 292 paper **"Can a year of production always be completed? Soundness of a workflow net built from the 2018 Philippine Supply and Use Tables"** (third draft, December 2026) by James Matthew Miraflor.

| | |
|---|---|
| The paper | `paper/cs292_sut_workflow_final_draft.pdf` |
| The slides | https://miraflor.github.io/sut-workflow-study/ (the file `docs/index.html`) |
| What changed since the second draft | `paper/changes_from_second_draft.md` |

---

## Start here

```
pip install -r requirements.txt
python code/run_everything.py
```

This makes everything again, from the tables in `data/` to the paper and the slides. It runs the steps of the code, in order. Each step is one file that answers one question.

| I want to ... | Do this | Time |
|---|---|---|
| make everything again | `python code/run_everything.py` | 30 to 45 minutes (step 4 is the long one) |
| make the paper and the slides again, without the long step | `python code/run_everything.py 1 2 3 7 8 9 10 11` | 3 seconds |
| change a sentence of the paper | edit `paper/text_part1.tex`, `text_part2.tex` or `text_part3.tex`, then `python code/step10_write_the_paper.py` | 4 seconds |
| change a slide | edit `slides/slides_text.html`, then `python code/step11_write_the_slides.py` | 1 second |
| understand the idea | read `code/step1_small_example.py` first | |
| know where a number of the paper comes from | see "How a number gets into the paper" below | |

You need Python and a C compiler (`gcc`). The code was run on Linux with Python 3.13 and gcc 13; it uses no syntax newer than Python 3.9, and it was not tried on Windows or macOS. `pdflatex` is optional: without it, step 10 writes the `.tex` file and no PDF.

---

## The study in a few lines

- The 2018 Supply and Use Tables of the Philippines give what each industry made and used in the whole year. They do not give the order of production.
- The study divides the year of every industry into 52 equal **batches**. A batch can **fire** only if all of its inputs are in **stock**. When it fires, it takes its inputs from the stock and adds its outputs.
- The year starts with an **opening stock**. It is measured in **weeks of use**: one week is what all industries take in one batch each.
- A **run** fires the batches one after another. It **completes the year** if every batch fires. It reaches a **deadlock** if batches are left and none of them can fire.
- In the words of Petri nets, the year is a workflow net. For this net, with at least one week of stock: it is **relaxed sound** if some run completes the year with every batch, and **sound** if, in addition, no run can reach a deadlock. (Section 3 of the paper has the general definitions.)

The paper asks from which opening stock some run completes the year, from which stock every run completes it, and what share of random runs completes it between these stocks. Its abstract gives the answers.

---

## Map of the folder

```
code/        the programs: the steps, and the files that they share
data/        the supply and use tables, as CSV files (input; the code never changes them)
results/     what the steps computed (small files; the paper is written from them)
paper/       the text of the paper, and the paper that step 10 writes
slides/      the text of the slides
docs/        the web page that step 11 writes (GitHub Pages shows this folder)
```

Inside `code/`:

```
run_everything.py             runs the steps in order
step1_small_example.py        ...
step11_write_the_slides.py    the steps (table below)
shared.py                     the few things that several steps need: folders, the plan, the z-test, number formats
list_of_experiments.py        every set of runs that the paper reports, with its seed
simulator.c                   the program that makes the runs (step 4 compiles and calls it)
```

---

## The steps

Every step file begins with the same headings: **The question**, how the step works, **Reads**, **Writes**, **Run it**, **Paper**. You can run any step alone, for example `python code/step3_steam_and_water.py`.

| Step | Question | Writes | Time | Paper |
|---|---|---|---|---|
| 1 `step1_small_example.py` | From each opening stock, which orders of the 9 batches of the small example complete the year? | `results/small_example.csv` | 1 s | Sections 2, 3 |
| 2 `step2_build_the_plans.py` | What does one batch of each industry take and add, in whole tokens? (It first checks that the tables balance.) | `results/plans/`, `results/plan_summary.json` | 1 s | Sections 4, 5, 6.6 |
| 3 `step3_steam_and_water.py` | At which stocks does the condition for a deadlock at steam hold, and what does the water rule give? | `results/steam_and_water.json`, `results/steam_rule_by_stock.csv` | 1 s | Sections 6.4, 6.5, 8.2 |
| 4 `step4_run_the_experiments.py` | How many runs of each experiment complete the year? | `results/all_runs.csv`, `results/runs/` | 30 to 45 min | Sections 6.4, 7, 8 |
| 5 `step5_replay_saved_runs.py` | Is each saved run a deadlock, when it is fired again with exact whole numbers? | `results/replays.csv` | 6 s | Section 6.4 |
| 6 `step6_groups_that_hold_a_run.py` | When a run stops in a deadlock, which industries keep it from going on? | `results/groups_that_hold_a_run.json` | 8 s | Sections 8.2 to 8.4 |
| 7 `step7_numbers_for_the_text.py` | Which numbers does the paper quote, and where does each come from? | `results/numbers_for_the_text.json` | 1 s | all |
| 8 `step8_tables_and_figure.py` | What do the tables of results and the figure show? | `paper/tables/`, `paper/figures/` | 1 s | Tables 2, 4, 6, 7, 8; Figure 2 |
| 9 `step9_check_the_sentences.py` | Do the results still support the sentences that are typed in the paper? | nothing (it prints each check: `ok` or `FAILED`) | 1 s | all |
| 10 `step10_write_the_paper.py` | What does the paper say, with every number and table in its place? | `paper/cs292_sut_workflow_final_draft.tex` and `.pdf`, `paper/changes_from_second_draft.md` | 4 s | |
| 11 `step11_write_the_slides.py` | What does the web page say, with the same numbers? | `docs/index.html` | 1 s | |

The times were measured on Linux machines with 2 processor cores; two full runs took 30 and 44 minutes. Step 4 can be interrupted and started again: it continues where it was. It keeps an old result only if `simulator.c` and the plan have not changed since; otherwise it makes the runs again.

**Which steps need which.** Steps 1 to 3 need only `data/`. Step 4 needs step 2. Steps 5 and 6 need the working files of step 4 (`results/runs/`, 28 MB, not kept in the repository). Steps 7 to 11 need only the small result files in `results/`, which are kept in the repository, and step 11 also needs the plans of step 2.

---

## How a number gets into the paper

A number that the steps compute is not typed by hand into the paper or the slides. The text has a **mark** in its place, and a step fills it. Typed numbers remain: the settings of the study (52 batches, the stocks of the experiments) and some numbers inside sentences (for example "13, 26 and 39 weeks"). Step 9 has a check for the typed sentences that depend on the results.

Example: the paper says that **92.8%** of random runs complete the year with 9 weeks of stock.

| Where | What is there |
|---|---|
| `paper/text_part3.tex` | `@@completed_80_at_9@@\%` (the mark) |
| `code/step7_numbers_for_the_text.py` | `numbers["completed_80_at_9"] = completed("completion_by_stock", "year_plan_80", 9)` |
| `results/all_runs.csv` | the line `completion_by_stock__year_plan_80__9_weeks`: 10,000 runs, seed 12345, 9,284 completed |
| `code/list_of_experiments.py` | the group `completion_by_stock`, which defines this experiment |
| `code/simulator.c` | the program that made the 10,000 runs |

So, to find where a number comes from: search `results/numbers_for_the_text.json` for the number, take its name, and search `code/step7_numbers_for_the_text.py` for that name.

The marks:

| Mark | Filled by | With |
|---|---|---|
| `@@name@@` | steps 10 and 11 | a number of `results/numbers_for_the_text.json` |
| `%%TABLE:name%%` | step 10 | a table of `paper/tables/` |
| `%%DATA:name%%` | step 11 | the plan and the results that the web page draws |

Some sentences have no number to fill in, for example "the ranges do not overlap". Step 9 has checks for such sentences; a typed sentence without a check there is not tested. Steps 10 and 11 run these checks first and write nothing if one fails. They also write nothing if the numbers of step 7 or the tables of step 8 were made from other results than those in `results/` now; then run steps 7 and 8 first.

---

## The experiments

One experiment is many runs of one net, from one opening stock, with one rule. `code/list_of_experiments.py` lists all 400 of them (about 1.4 million runs). With the same plan, the same `simulator.c`, the same arguments and the same seed, an experiment gives the same runs, on any number of processor cores. The experiments of one group and one net start from the same seed, and so do a net and its version without self-loops, so the runs that a table compares are not independent samples of one another.

| Group | Runs | Paper |
|---|---|---|
| `completion_by_stock` | 10,000 random runs at 1, 2, 4, 9, 13, 17, 22, 26, 35 and 52 weeks; 80 and 240 sectors | Table 6 |
| `pure_net` | the same for the nets without self-loops | Table 8 |
| `pure_net_same_opening_stock` | the nets without self-loops, from the opening stock of the nets with self-loops | Section 8.4 |
| `rare_deadlocks` | 100,000 random runs at 17, 22, 26 and 35 weeks, and at 26.140625 weeks for the note on the second draft | Section 8.1 |
| `every_quarter_week` | 2,000 random runs at every quarter week from 1 to 30 | Figure 2 |
| `steam_ranges` | 10,000 random runs at stocks inside and beside the ranges of the steam rule | Table 7 |
| `palay` | 10,000 random runs at 13.5, 14.5 and 15.5 weeks, where Palay holds runs, and at 14.25 and 14.75 weeks for comparison | Section 8.3 |
| `rounds` | the run in rounds: every import delivery once, then every industry once, 52 times | Proposition 2, Table 4 |
| `electricity_first_steam_last` | Electricity fires whenever it is enabled, Steam fires last; 48.3 weeks | Table 4 |
| `water_supply_last` | Water supply fires last; 51.85 weeks, and every quarter week from 1 to 51.75 | Table 4 |

To make one experiment by hand, after steps 2 and 4 have run once:

```
./code/simulator plan=results/plans/year_plan_80.txt weeks=9 runs=10000 seed=12345 rule=random
```

It prints `rule=random weeks=9 runs=10000 completed=9284 stopped=716 ...`. The top of `code/simulator.c` lists every argument.

To add an experiment, add it to `code/list_of_experiments.py` and run step 4. Step 4 makes only the experiments that have no result yet, or whose result was made with another `simulator.c` or another plan.

The opening stock of a product is its week of use times the number of weeks, rounded up to a whole token (Equation 6 of the paper). All programs compute it with whole numbers, from the number of weeks as it is written in decimals (51.85 is 5185/100).

---

## Words used in the code

The code uses the words of the paper. The paper's symbols are in the comments.

| Word | Meaning | Paper |
|---|---|---|
| product, industry | the rows and the columns of the supply and use tables | places, transitions |
| batch | 1/52 of an industry's year: what it takes and what it adds | one firing of an industry |
| token | one unit of a product. Each product has its own unit, a power of ten in pesos | |
| plan | what one batch of every industry takes and adds, in whole tokens | ã, b̃, m̃, f̃ |
| net | one of the plans `year_plan_80`, `year_plan_240`, `pure_80`, `pure_240` (pure = without self-loops) | |
| stock | how many tokens of each product there are now | the marking |
| opening stock | the stock at the start, in weeks of use | z0, w |
| enabled | a batch is enabled if all of its inputs are in stock | |
| run | one way of firing the batches, one after another | firing sequence |
| completed | the run fired every batch of the year | |
| stopped, deadlock | batches are left and none is enabled | |
| waits for, holds | at a deadlock: an industry waits for another if it lacks a product that the other adds; a group holds the run if its members wait only for one another | Section 7 |
| z-test range | the shares that the z-test does not reject at the 5% level | Section 7 |

---

## The checks that are built in

| Check | Where | What it shows |
|---|---|---|
| the tables | step 2 | every product balances (output + imports = use by industries + final demand, within PSA's rounding), and the 80-sector tables are the 240-sector tables added up, cell by cell |
| known answers | step 4, before the runs | the compiled simulator gives the expected counts for small experiments, and it starts from the same opening stock as the Python steps, token for token |
| the state equation | `simulator.c`, at the end of every completed run | the final stock is the opening stock plus what final users receive |
| replay | step 5 | a second program, with exact whole numbers, fires each saved run again: every firing was enabled, and at the end nothing is enabled |
| the sentences | step 9 | the typed sentences that it lists are still true for the results. It does not prove the propositions, and it does not read the text of the paper |
| the same results | steps 10 and 11 | the numbers and the tables were made from the result files as they are now |

---

## The result files

| File | Made by | Content |
|---|---|---|
| `results/small_example.csv` | step 1 | for each opening stock of the small example: orders that complete, that reach a deadlock, that are not allowed; the share of random runs that complete; the property of the net |
| `results/plan_summary.json` | step 2 | counts and values of the tables and the plans: balance, products, links, rounding, self-loops, value of a week of stock |
| `results/steam_and_water.json` | step 3 | the numbers of the steam rule and of the water rule |
| `results/steam_rule_by_stock.csv` | step 3 | for each opening stock: whole batches of Electricity in the stock of steam, tokens left over, inside a range or not, the chance P_k of Equation 8 |
| `results/all_runs.csv` | step 4 | one line per experiment: net, stock, runs, seed, rule, completed, stopped |
| `results/replays.csv` | step 5 | one line per replayed run: deadlock or not, firings, which industry has batches left, what it needs and what is in stock |
| `results/groups_that_hold_a_run.json` | step 6 | for each experiment: the stopped runs by the kind of group that holds them, which industries, and the runs that end with too little steam or are held by Palay |
| `results/numbers_for_the_text.json` | step 7 | name of a number, and the number as the paper writes it |
| `paper/tables/made_from_the_results.txt` | step 8 | a fingerprint of the result files that the tables were made from (step 10 compares it) |
| `results/plans/`, `results/runs/` | steps 2 and 4 | working files (31 MB). They are not kept in the repository; the steps make them again |

---

## The slides

`slides/slides_text.html` is one file with the text of the slides, their style, and the programs that draw the charts and make small simulations in the reader's browser. A comment at its top says what is in it. Step 11 fills its marks and writes `docs/index.html`.

The slides follow the paper section by section, and the last line of each slide names the section it comes from. The simulations in the browser use the same plan and the same rules as `simulator.c`, with other random numbers, so their counts differ from the paper's by chance.

The programs inside the slides (JavaScript) are not written in the step-by-step style of the Python code. They come from the page of the second draft, with the parts for the third draft added.

---

## The data

The code reads these from `data/`:

| Folder or file | Content |
|---|---|
| `data/tables/` | the 2018 Supply and Use Tables of the Philippine Statistics Authority (PSA) with 240 products and 240 industries, as CSV files in million pesos. `data/tables/README.txt` describes every table and column |
| `data/tables80/` | the same tables added up over the 80 groups of PSA's 2018 Input-Output Industry Classification |
| `data/classification.csv` | for each of the 240 codes, its group among the 80 |

These files were made once, by scripts that stay at the top of the repository and that the steps do not use: `make_tables.py` (from PSA's workbook, as of December 2021), `make_tables80.py` (from `data/Philippines_2018_80_Sector_Observed_SUT.xlsx`), and `aggregate.py` with `data.py` (which check that the 80-sector tables are the 240-sector tables added up). `make_tables.py` and `make_tables80.py` need the package `openpyxl`.

---

## The code of the earlier drafts

The Python program of the first and second drafts (`run.py`, `simulation.py`, `part1_runs.py` and the files beside them) is in the history of this repository, at commit `5dfa086`. The third draft does not use it. The file `paper/changes_from_second_draft.md` lists what the third draft removes, keeps and adds.

## References

- Bonanno, G. (1995). Modeling production with Petri nets. *Economic Notes*, 24(2), 263–292.
- van der Aalst, W. M. P., van Hee, K. M., ter Hofstede, A. H. M., Sidorova, N., Verbeek, H. M. W., Voorhoeve, M., and Wynn, M. T. (2011). Soundness of workflow nets: Classification, decidability, and analysis. *Formal Aspects of Computing*, 23(3), 333–363.
- Philippine Statistics Authority (2021). *2018 Supply and Use Tables* [Excel workbook, as of December 2021].
- Philippine Statistics Authority (2021). *2018 Input-Output Industry Classification* [Excel workbook, as of December 2021].

The paper has the full list.

## License

MIT. See `LICENSE`.
