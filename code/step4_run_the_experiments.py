"""
STEP 4  -  RUN THE EXPERIMENTS                          (the long step)
=======================================================================

The question
    For every experiment in list_of_experiments.py: how many of its runs
    complete the year, and how many stop early?

What this step does
    1. Compiles simulator.c into a program (once).
    2. Checks the simulator on small experiments whose answers are known.
    3. Runs every experiment that has no result yet.
       You can interrupt this step and start it again: it continues where it was.
       An old result is kept only if it was made with the same arguments, the
       same simulator.c and the same plan. If one of them changed, the
       experiment runs again.
    4. Collects all results in one table, results/all_runs.csv.

    Example of one line of that table:
        completion_by_stock__year_plan_80__9_weeks ... runs 10000, completed 9284, stopped 716

Reads      code/list_of_experiments.py     which experiments to run
           results/plans/                  the plans of step 2
Writes     results/all_runs.csv            one line per experiment        <-- the result
           results/runs/NAME.result.txt    what the simulator printed for experiment NAME
           results/runs/NAME.stops.bin     the stopped runs (only where step 6 needs them)
           results/runs/NAME.order.txt     the firings of the first stopped run (only where step 5 replays it)
Run it     python code/step4_run_the_experiments.py            30 to 45 minutes with 2 processor cores
           python code/step4_run_the_experiments.py --redo     run everything again, whatever the old results are
Needs      a C compiler (gcc)
Paper      Sections 6.4, 7 and 8
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
import shutil
import subprocess
import sys
import time

from shared import (CODE, RESULTS, RUNS, load_plan, plan_file, opening_stock, weeks_as_text, with_commas,
                    write_csv, start_of_step, end_of_step, stop)
from list_of_experiments import EXPERIMENTS

# The compiled program. On Windows a program file ends in ".exe".
SIMULATOR = CODE / ("simulator.exe" if os.name == "nt" else "simulator")
SOURCE = CODE / "simulator.c"


# ======================================================================
# 1. COMPILE THE SIMULATOR
# ======================================================================

def compile_the_simulator():
    """Make the program code/simulator from code/simulator.c, if it is missing or older than its source."""
    if SIMULATOR.exists() and SIMULATOR.stat().st_mtime >= SOURCE.stat().st_mtime:
        return
    if shutil.which("gcc") is None:
        stop("The C compiler gcc was not found. Install it (Linux: 'sudo apt install gcc', "
             "macOS: 'xcode-select --install') and run this step again.")

    command = ["gcc", "-O3", "-march=native", "-o", str(SIMULATOR), str(SOURCE)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    if compiled.returncode != 0:
        # Some compilers do not know -march=native. It only makes the program faster.
        command.remove("-march=native")
        compiled = subprocess.run(command, capture_output=True, text=True)
    if compiled.returncode != 0:
        stop("simulator.c could not be compiled:\n" + compiled.stderr)
    print("Compiled the simulator:  " + " ".join(command[:3]) + " ...")


# ======================================================================
# 2. RUN ONE EXPERIMENT
# ======================================================================

def arguments_for(experiment, plans):
    """The command-line arguments of the simulator for one experiment.

    The simulator is started inside the folder results/, so the file names are
    short and the same on every computer.
    Example:  plan=plans/year_plan_80.txt weeks=9 runs=10000 seed=12345 rule=random
    """
    name = experiment["name"]
    plan = plans[experiment["net"]]
    arguments = [
        "plan=plans/" + experiment["net"] + ".txt",
        "weeks=" + weeks_as_text(experiment["weeks"]),
        "runs=%d" % experiment["runs"],
        "seed=%d" % experiment["seed"],
        "rule=" + experiment["rule"],
    ]
    if experiment["last"] is not None:
        arguments.append("last=%d" % plan.industry_number(experiment["last"]))
    if experiment["first"] is not None:
        arguments.append("first=%d" % plan.industry_number(experiment["first"]))
    if experiment["week_of_use_from"] is not None:
        arguments.append("week_of_use=plans/" + experiment["week_of_use_from"] + ".week_of_use.txt")
    if experiment["find_groups"]:
        arguments.append("save_stops=runs/" + name + ".stops.bin")
    if experiment["replay"]:
        arguments.append("save_order=runs/" + name + ".order.txt")
    return arguments


def fingerprint_of_the_inputs(experiment):
    """A short code made from the content of the files that decide the result of
    an experiment: simulator.c, the plan, and the week-of-use file if one is used.

    If one of these files changes, the code changes. Step 4 then sees that an
    old result was made with other inputs, and runs the experiment again.
    """
    files = [SOURCE, plan_file(experiment["net"], ".txt")]
    if experiment["week_of_use_from"] is not None:
        files.append(plan_file(experiment["week_of_use_from"], ".week_of_use.txt"))
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def first_line_for(experiment, plans):
    """Line 1 of a result file: the arguments of the simulator, and the fingerprint of its inputs."""
    return " ".join(arguments_for(experiment, plans)) + " inputs=" + fingerprint_of_the_inputs(experiment)


def result_file(experiment):
    return RUNS / (experiment["name"] + ".result.txt")


def read_result(experiment):
    """The result file of an experiment as (line 1, counts), or None if there is none.

    The file has two lines. Line 1: the arguments that the simulator got, and
    the fingerprint of its inputs. Line 2: what it printed, for example
        rule=random weeks=9 runs=10000 completed=9284 stopped=716 ...
    """
    path = result_file(experiment)
    if not path.exists():
        return None
    lines = path.read_text().splitlines()
    if len(lines) != 2:
        return None
    counts = dict(word.split("=", 1) for word in lines[1].split())
    return lines[0], counts


def saved_runs_are_complete(experiment, counts, plan):
    """True if the files that the experiment should have saved are there, with the right size.

        NAME.stops.bin    one record per stopped run (for step 6)
        NAME.order.txt    the firings of the first stopped run, if a run stopped (for step 5)
    """
    stopped = int(counts["stopped"])
    if experiment["find_groups"]:
        # one record: 2 numbers of 4 bytes, 4 bytes per industry, 8 bytes per product (see simulator.c)
        bytes_per_record = 8 + 4 * plan.number_of_industries + 8 * plan.number_of_products
        stops_file = RUNS / (experiment["name"] + ".stops.bin")
        if not stops_file.exists() or stops_file.stat().st_size != stopped * bytes_per_record:
            return False
    if experiment["replay"] and stopped > 0:
        if not (RUNS / (experiment["name"] + ".order.txt")).exists():
            return False
    return True


def already_done(experiment, plans):
    """True if the experiment has a result that was made with the same arguments
    and the same inputs, and its saved runs are complete."""
    earlier = read_result(experiment)
    if earlier is None:
        return False
    first_line, counts = earlier
    return (first_line == first_line_for(experiment, plans)
            and saved_runs_are_complete(experiment, counts, plans[experiment["net"]]))


def run_the_simulator(arguments):
    """Start the simulator and return the one line that it prints."""
    finished = subprocess.run([str(SIMULATOR)] + arguments, cwd=RESULTS, capture_output=True, text=True)
    if finished.returncode != 0:
        stop("The simulator failed with the arguments " + " ".join(arguments) + "\n" + finished.stderr)
    return finished.stdout.strip()


def run_one_experiment(experiment, plans):
    """Run one experiment and write its result file. Returns the seconds it took."""
    start = time.time()
    arguments = arguments_for(experiment, plans)

    # Files of an earlier run must not be mistaken for new ones. (The simulator
    # writes an order file only if a run stops.)
    for ending in (".result.txt", ".order.txt"):
        old_file = RUNS / (experiment["name"] + ending)
        if old_file.exists():
            old_file.unlink()

    printed = run_the_simulator(arguments)

    # The result file is written last, and in one move, so that an interrupted
    # experiment leaves no result file behind.
    unfinished = RUNS / (experiment["name"] + ".result.tmp")
    unfinished.write_text(first_line_for(experiment, plans) + "\n" + printed + "\n")
    os.replace(unfinished, result_file(experiment))
    return time.time() - start


# ======================================================================
# 3. CHECK THE SIMULATOR ON KNOWN ANSWERS
# ======================================================================

# Each line: the arguments of a small experiment, and a piece of text that the
# simulator must print for it.
KNOWN_ANSWERS = [
    # The run in rounds with 1 week of stock completes the year (Proposition 2).
    ("weeks=1 runs=1 seed=1 rule=rounds", "completed=1 "),
    # A completed run of the 80-sector net has 52 x (80 + 67) = 7,644 firings.
    ("weeks=1 runs=1 seed=1 rule=rounds", "firings_of_a_completed_run=7644"),
    # With 52 weeks of stock every run completes (Proposition 3).
    ("weeks=52 runs=20 seed=5 rule=random", "completed=20 "),
    # The same seed gives the same runs: 185 of the first 200 runs complete with 9 weeks.
    ("weeks=9 runs=200 seed=12345 rule=random", "completed=185 "),
]


# Opening stocks whose decimals a computer cannot hold exactly as a floating-point
# number. For these, the simulator's opening stock is compared with Python's.
STOCKS_TO_COMPARE = [("year_plan_80", 0.9), ("year_plan_80", 48.3), ("year_plan_80", 51.85),
                     ("year_plan_240", 51.85), ("year_plan_80", 26.140625)]


def check_the_simulator(plans):
    """If you change simulator.c and one of the known answers changes, your
    change has altered the runs, and the numbers of the paper will change too."""
    for arguments, expected in KNOWN_ANSWERS:
        printed = run_the_simulator(["plan=plans/year_plan_80.txt"] + arguments.split())
        if expected not in printed + " ":
            stop("Self-check of the simulator failed.\n"
                 "   arguments:  " + arguments + "\n"
                 "   expected:   " + expected + "\n"
                 "   it printed: " + printed)

    # Equation 6: the simulator and Python must start every run from the same stock, token for token.
    saved = RUNS / "opening_stock_for_the_self_check.txt"
    for net, weeks in STOCKS_TO_COMPARE:
        run_the_simulator(["plan=plans/" + net + ".txt", "weeks=" + weeks_as_text(weeks), "runs=1", "rule=rounds",
                           "save_opening_stock=runs/" + saved.name])
        from_the_simulator = [int(number) for number in saved.read_text().split()]
        if from_the_simulator != opening_stock(plans[net].week_of_use, weeks):
            stop("Self-check of the simulator failed: with %s weeks of stock (%s) its opening stock\n"
                 "differs from the opening stock that shared.py computes." % (weeks_as_text(weeks), net))
    saved.unlink()
    print("Self-check of the simulator: passed (%d known answers; the opening stock at %d stocks)." % (
        len(KNOWN_ANSWERS), len(STOCKS_TO_COMPARE)))


# ======================================================================
# 4. COLLECT THE RESULTS IN ONE TABLE
# ======================================================================

def collect_the_results():
    """Read every result file and write results/all_runs.csv, in the order of the list."""
    rows = []
    for experiment in EXPERIMENTS:
        _, counts = read_result(experiment)
        fewest = counts["fewest_firings_in_a_stopped_run"]
        rows.append({
            "experiment": experiment["name"],
            "group": experiment["group"],
            "net": experiment["net"],
            "weeks": weeks_as_text(experiment["weeks"]),
            "runs": experiment["runs"],
            "seed": experiment["seed"],
            "rule": experiment["rule"],
            "first": experiment["first"] or "",
            "last": experiment["last"] or "",
            "opening_stock_from": experiment["week_of_use_from"] or "",
            "completed": counts["completed"],
            "stopped": counts["stopped"],
            "fewest_firings_in_a_stopped_run": "" if fewest == "-1" else fewest,
            "firings_of_a_completed_run": counts["firings_of_a_completed_run"],
        })
    path = RESULTS / "all_runs.csv"
    write_csv(path, rows)
    return path


# ======================================================================
# 5. MAIN
# ======================================================================

def main():
    start_of_step(4, "Run the experiments",
                  "how many runs of each experiment complete the year?")
    redo_everything = "--redo" in sys.argv

    for net in ("year_plan_80", "pure_80", "year_plan_240", "pure_240"):
        if not plan_file(net, ".txt").exists():
            stop("The plans are missing. Run step 2 first:  python code/step2_build_the_plans.py")
    plans = {net: load_plan(net) for net in ("year_plan_80", "pure_80", "year_plan_240", "pure_240")}

    RUNS.mkdir(parents=True, exist_ok=True)
    compile_the_simulator()
    check_the_simulator(plans)

    # ---- Which experiments still have to run? ----
    to_run = [experiment for experiment in EXPERIMENTS
              if redo_everything or not already_done(experiment, plans)]
    print("%d experiments in the list; %d already have a result; %d to run now." % (
        len(EXPERIMENTS), len(EXPERIMENTS) - len(to_run), len(to_run)))
    print()

    # ---- Run them, several at the same time (one per processor core) ----
    cores = os.cpu_count() or 1
    start = time.time()
    with ThreadPoolExecutor(max_workers=cores) as pool:
        waiting = [(experiment, pool.submit(run_one_experiment, experiment, plans)) for experiment in to_run]
        for number, (experiment, job) in enumerate(waiting, start=1):
            seconds = job.result()                      # waits until this experiment is finished
            counts = read_result(experiment)[1]
            print("[%3d of %d]  %-62s completed %7s of %7s   (%.0f s)" % (
                number, len(to_run), experiment["name"], with_commas(counts["completed"]),
                with_commas(counts["runs"]), seconds), flush=True)
    if to_run:
        print()
        print("All experiments finished after %.0f minutes." % ((time.time() - start) / 60))

    path = collect_the_results()
    end_of_step([path])
    print("   results/runs/   (one result file per experiment, and the saved runs for steps 5 and 6)")


if __name__ == "__main__":
    main()
