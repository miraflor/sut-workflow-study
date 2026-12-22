"""
RUN EVERYTHING
==============

    python code/run_everything.py                 all steps, in order
    python code/run_everything.py 7 8 9 10 11     only these steps
    python code/run_everything.py --redo          all steps; step 4 makes every run again

Anything else after the name of the file (a word, a number that is not a step)
stops the program before any step runs.

The steps, and how long each takes

     1  the small example                 1 second
     2  build the plans                   1 second
     3  the steam rule and the water rule 1 second
     4  run the experiments               30 to 45 minutes with 2 processor cores   <-- the long one
     5  replay the saved runs             6 seconds
     6  the groups that hold a run        8 seconds
     7  the numbers for the text          1 second
     8  the tables and the figure         1 second
     9  check the sentences               1 second
    10  write the paper                   4 seconds
    11  write the slides                  1 second

Step 4 can be interrupted and started again: it continues where it was.

The results of steps 1 to 6 are kept in the folder results/. So after a change
of the text of the paper or of the slides, steps 7 to 11 are enough.
(Step 11 also needs the plans of step 2, which takes 1 second.)
"""
import sys
import time

import step1_small_example
import step2_build_the_plans
import step3_steam_and_water
import step4_run_the_experiments
import step5_replay_saved_runs
import step6_groups_that_hold_a_run
import step7_numbers_for_the_text
import step8_tables_and_figure
import step9_check_the_sentences
import step10_write_the_paper
import step11_write_the_slides

STEPS = {
    1: step1_small_example,
    2: step2_build_the_plans,
    3: step3_steam_and_water,
    4: step4_run_the_experiments,
    5: step5_replay_saved_runs,
    6: step6_groups_that_hold_a_run,
    7: step7_numbers_for_the_text,
    8: step8_tables_and_figure,
    9: step9_check_the_sentences,
    10: step10_write_the_paper,
    11: step11_write_the_slides,
}


def steps_asked_for(words):
    """The numbers of the steps to run, from the words on the command line.

        []                    ->  all steps
        ['7', '8', '9']       ->  [7, 8, 9]
        ['--redo']            ->  all steps (step 4 reads this word itself)
        ['five'] or ['12']    ->  the program stops: a mistyped word must not run everything
    """
    wanted = []
    for word in words:
        if word == "--redo":
            continue
        if not word.isdigit() or int(word) not in STEPS:
            raise SystemExit("\nSTOPPED: \"" + word + "\" is not a step. Give numbers from 1 to %d, "
                             "or nothing for all steps (and --redo to make every run again).\n" % len(STEPS))
        wanted.append(int(word))
    return wanted or list(STEPS)


def main():
    wanted = steps_asked_for(sys.argv[1:])
    start = time.time()
    for number in wanted:
        STEPS[number].main()
    print()
    print("Finished steps %s in %.0f minutes." % (", ".join(str(number) for number in wanted),
                                                 (time.time() - start) / 60))


if __name__ == "__main__":
    main()
