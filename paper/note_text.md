# Changes from the second draft

A note to accompany the third draft of "Can a year of production always be completed?" (CS 292, December 2026). The third draft has 18 pages; the second draft had 27.

## Removed

- The search for a stock at which every simulated run completes. The second draft found 26.140625 weeks and reported it as 26.14 weeks. With 100,000 random runs at 26.140625 weeks, @@deadlocks_in_100000_runs_at_26_14@@ run reaches a deadlock, so the stock found by such a search depends on the number of runs.
- The analysis of the firing logs: the leads and the sequence of industries, the graph made from the logs, the tests of waiting and selection, and the single years.
- The analysis of waits: the spells, the order of dependencies, and its comparison with upstreamness and with a triangular order of the table. The results of the tests for an order of industries and of these comparisons were small, or changed direction between stocks.
- The table of the groups that hold a run. Section 8.3 keeps its main counts.
- Fisher's exact test, the sign tests and the bound 3/R for a count of zero. A z-test for a share is now the only statistical tool.
- The sections on implementation and on next steps. The README of the repository describes the programs.

## Kept

- The small example, the data, the net, the opening stock in weeks of use, and the check with 240 sectors.
- The argument that every order completes with 52 weeks of stock, now Proposition 3.
- The condition under which a lack of steam holds a run, now Proposition 4.

## New

- Relaxed soundness with one week of stock (Proposition 2).
- Constructed runs that reach a deadlock with 51.85 weeks and at every quarter week of stock from 1 to 51.75 weeks (Section 6.4).
- The ranges of stock at which the steam condition holds, and an approximate chance that a random run meets it (Sections 6.5 and 8.2).
- The comparison with the net without self-loops (Proposition 5 and Section 8.4).
- A second industry that is left without its own product in random runs: Palay, at 13.5, 14.5 and 15.5 weeks of stock (Section 8.3).

## Runs

The random runs by opening stock (Table 6) were made again, with 10,000 runs per stock in place of 1,000, by a new program written in C that shares no code with the Python program. The other sets of runs of the third draft are new; Table 5 gives their sizes. The two programs build the same plan: the counts of input links, the value of a week of stock and the batch weights of steam agree.

The share of the third draft lies inside the range of the second draft's share at @@second_draft_shares_inside_its_range@@ of the 18 stocks. The exceptions are 26 weeks with 80 sectors (99.5% before, @@completed_80_at_26@@% now) and 9 and 13 weeks with 240 sectors (84.9% and 87.4% before, @@completed_240_at_9@@% and @@completed_240_at_13@@% now).

## Not explained

At 13 weeks, the second draft counted 144 runs held by steam among 1,000 with 80 sectors and 106 among 1,000 with 240 sectors. Equation 8 of the third draft gives a chance of @@steam_chance_at_13_weeks@@% for both nets. The third draft counts @@held_by_steam_80_at_13@@ of 10,000 with 80 sectors and @@held_by_steam_240_at_13@@ of 10,000 with 240 sectors. The count of 106 is lower than this chance gives, and its cause is not known.
