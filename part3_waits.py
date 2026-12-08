# -*- coding: utf-8 -*-
"""
Part 3. Waits and stops (paper, Sections 7.6 and 9.6), for each number of batches in
settings.BATCHES and each stock in settings.WAIT_STOCKS. Uses the years of
Table 2, saved by Part 1a in paths/batches{N}_grid{w}. If they are missing, they
are made again from their random streams, which gives the same years.

  3a. Replay every year in its saved order of firings, and record every spell of
      waiting (waits.replay_year) and, for every stopped year, what holds it
      (waits.what_holds).
  3b. The links "industry j waited for industry k": k's batch ended a spell of j.
      The links found in at least WAIT_LINK_YEARS of the years are kept.
      Industries that wait for one another are joined into one group, and the
      groups form a DAG, whose levels give an order of dependencies.
  3c. The order of dependencies compared with other orders: the timing order of
      the same years (the average moment of each industry's firings in the years
      that finish, as in Part 2), upstreamness, and the triangular order of the table.

Saved in settings.OUT / "waits": one folder per stock (batches{N}_grid{w}) with
spells.csv, links_waited_for.csv, order.csv, stops.csv and summary.txt;
summary.csv, with one row per stock; and table_orders.csv, the orders from the
structure of the table.
"""
import json
from collections import Counter, defaultdict

import numpy as np
from joblib import Parallel, delayed
from scipy.stats import binomtest, kendalltau

import settings
from firing_stats import firing_moments, load_logs
from helpers import minutes, write_csv
from part1_runs import start_log_folder
from simulation import run_stock
from waits import (NO_STEP, OPENING, groups_and_levels, industry_flows, replay_file, triangular_order,
                   upstreamness)
from yearplan import build_plan

KINDS = ["own product", "shared product", "several products", "no maker left"]


def table_orders(sut):
    """Orders from the structure of the table: upstreamness, and the triangular order."""
    flows = industry_flows(sut)
    u = upstreamness(sut)
    W = flows - np.diag(np.diag(flows))
    starts = [np.argsort(-u, kind="stable"),                              # most upstream first
              np.argsort(W.sum(axis=0) - W.sum(axis=1), kind="stable")]    # sells more than it buys first
    position, forward = triangular_order(flows, starts)
    return u, position, forward


def agreement(links, before):
    """For links j -> k ("j waited for k"): the number of links in which k comes
    before j in another order (before[k, j] is True), the number of links that can
    be compared, and the p-value of a sign test against one half."""
    agree = sum(bool(before(k, j)) for j, k in links)
    total = len(links)
    p = binomtest(agree, total).pvalue if total else float("nan")
    return agree, total, p


def part3_waits(sut):
    OUT = settings.OUT
    n = sut.n_industries
    codes, names = sut.industry_codes, sut.industry_names
    pcodes, pnames = sut.product_codes, sut.product_names
    out_all = OUT / "waits"
    out_all.mkdir(parents=True, exist_ok=True)

    u, tri_pos, forward = table_orders(sut)
    u_rank = np.empty(n, dtype=np.int64)
    u_rank[np.argsort(-u, kind="stable")] = np.arange(1, n + 1)             # 1 = most upstream
    write_csv(out_all / "table_orders.csv",
              [dict(industry=codes[j], upstreamness=float(u[j]), upstreamness_rank=int(u_rank[j]),
                    triangular_position=int(tri_pos[j]) + 1, name=f'"{names[j]}"') for j in range(n)])
    tau_tables, p_tables = kendalltau(-u, tri_pos)
    print(f"\n=== Part 3: orders from the table. Triangular order: {forward:.1%} of the flows between "
          f"industries go forward. Kendall tau (upstreamness, triangular order) = {tau_tables:.3f}")

    summary_rows = []
    for N in settings.BATCHES:
        plan = build_plan(sut, N, settings.D)
        imported = plan["imported"]
        for weeks in settings.WAIT_STOCKS:
            name = f"batches{N}_grid{weeks:g}"
            folder = OUT / "paths" / name
            files = sorted(folder.glob("part_*.npz"))
            if not files:
                print(f"   The years of Table 2 at {weeks:g} weeks were not saved: made again from their random streams.")
                start_log_folder(folder, sut, plan, weeks, settings.GRID_RUNS, settings.BLOCK, 1)
                run_stock(plan, weeks, 1, settings.GRID_RUNS, settings.BLOCK, folder)
                files = sorted(folder.glob("part_*.npz"))
            per_file = json.loads((folder / "info.json").read_text(encoding="utf-8"))["years_per_file"]
            out = out_all / name
            out.mkdir(exist_ok=True)

            # --- 3a. Replay every year: spells and stops.
            tasks = [delayed(replay_file)(plan, f, int(f.stem.split("_")[1]) * per_file) for f in files]
            years = [y for part in Parallel(n_jobs=settings.CORES)(tasks) for y in part]
            n_years = len(years)
            stopped_years = [y for y in years if not y[1]]

            spell_rows = []
            spells_of = np.zeros(n, dtype=np.int64)              # spells of each industry
            steps_of = np.zeros(n, dtype=np.int64)               # steps waited by each industry
            ended_for_others = np.zeros(n, dtype=np.int64)       # spells of others that each industry ended
            link_spells, link_steps, link_years = Counter(), Counter(), defaultdict(set)
            n_spells = own_batch = by_import = still_open = 0
            for year, finished, steps, spells, _, _ in years:
                for j, batch, b_step, b_by, b_prod, e_step, e_by, e_prod in spells:
                    is_open = e_step == NO_STEP
                    waited = (steps - 1 - b_step) if is_open else (e_step - b_step)
                    n_spells += 1
                    spells_of[j] += 1
                    steps_of[j] += waited
                    own_batch += b_by == j
                    still_open += is_open
                    if not is_open:
                        if e_by < n:
                            key = (j, int(e_by))
                            ended_for_others[e_by] += 1
                        else:
                            key = (j, -1 - int(imported[e_by - n]))   # an import of product i: -1 - i
                            by_import += 1
                        link_spells[key] += 1
                        link_steps[key] += waited
                        link_years[key].add(year)
                    spell_rows.append(dict(
                        year=year, year_finished=finished, industry=codes[j], batch=batch,
                        began_step="" if b_step == NO_STEP else b_step,
                        began_by_industry="opening" if b_by == OPENING else codes[b_by],
                        began_products=" ".join(pcodes[i] for i in b_prod),
                        ended_step="" if is_open else e_step,
                        ended_by_industry=codes[e_by] if (not is_open and e_by < n) else "",
                        ended_by_import=pcodes[imported[e_by - n]] if (not is_open and e_by >= n) else "",
                        ended_products=" ".join(pcodes[i] for i in e_prod),
                        steps_waited=waited, open=is_open))
            if spell_rows:
                write_csv(out / "spells.csv", spell_rows)
            else:
                (out / "spells.csv").write_text("no spells of waiting\n", encoding="utf-8")

            # --- 3b. Links, groups and levels.
            min_years = settings.WAIT_LINK_YEARS * n_years
            link_rows = []
            kept = []
            for (j, k), count in sorted(link_spells.items(), key=lambda kv: (-kv[1], kv[0])):
                is_industry = k >= 0
                keep = is_industry and len(link_years[(j, k)]) >= min_years
                if keep:
                    kept.append((j, k))
                link_rows.append(dict(
                    industry=codes[j], waited_for=codes[k] if is_industry else pcodes[-1 - k],
                    waited_for_kind="industry" if is_industry else "import",
                    spells=count, steps_waited=link_steps[(j, k)], years=len(link_years[(j, k)]),
                    share_of_spells=count / spells_of[j], kept=keep,
                    industry_name=f'"{names[j]}"',
                    waited_for_name=f'"{names[k]}"' if is_industry else f'"{pnames[-1 - k]} (imports)"'))
            if link_rows:
                write_csv(out / "links_waited_for.csv", link_rows)
            group, level = groups_and_levels(n, kept)
            in_graph = np.zeros(n, dtype=bool)
            for j, k in kept:
                in_graph[j] = in_graph[k] = True
            group_sizes = Counter(group[in_graph].tolist())
            groups = sorted((s for s in group_sizes.values() if s > 1), reverse=True)
            n_links_all = sum(1 for (j, k) in link_spells if k >= 0)
            # Other shares of years, to show how much the result depends on WAIT_LINK_YEARS.
            sensitivity = []
            for share in (0.01, 0.05, 0.10):
                links_s = [(j, k) for (j, k) in link_spells if k >= 0 and len(link_years[(j, k)]) >= share * n_years]
                g_s, l_s = groups_and_levels(n, links_s)
                sizes = Counter(g_s.tolist())
                sensitivity.append((share, len(links_s), sorted((s for s in sizes.values() if s > 1), reverse=True),
                                    int(l_s.max()) + 1 if links_s else 0))

            # --- 3c. Comparison with other orders.
            logs, _, _, _ = load_logs(folder)
            if len(logs) >= 10:
                moments = firing_moments(logs, N, n)
                mean_moment = moments.mean(axis=(0, 2))           # the timing order: earlier = smaller
            else:
                mean_moment = np.full(n, np.nan)
            timing_rank = np.full(n, 0)
            if np.isfinite(mean_moment).all():
                timing_rank[np.argsort(mean_moment, kind="stable")] = np.arange(1, n + 1)
            comparisons = [
                ("upstreamness (the industry waited for is more upstream)", lambda k, j: u[k] > u[j]),
                ("triangular order (the industry waited for comes first)", lambda k, j: tri_pos[k] < tri_pos[j]),
            ]
            if np.isfinite(mean_moment).all():
                comparisons.append(("timing order (the industry waited for fires earlier)",
                                    lambda k, j: mean_moment[k] < mean_moment[j]))
            agree = [(label,) + agreement(kept, f) for label, f in comparisons]
            taus = []
            if in_graph.sum() >= 3:
                for label, x in [("upstreamness", -u), ("triangular order", tri_pos), ("timing order", mean_moment)]:
                    if np.isfinite(x[in_graph]).all():
                        t, p = kendalltau(level[in_graph], x[in_graph])
                        taus.append((label, t, p))
            tau_timing = []
            if np.isfinite(mean_moment).all():
                for label, x in [("upstreamness", -u), ("triangular order", tri_pos)]:
                    t, p = kendalltau(mean_moment, x)
                    tau_timing.append((label, t, p))

            write_csv(out / "order.csv",
                      [dict(industry=codes[j], spells=int(spells_of[j]), steps_waited=int(steps_of[j]),
                            ended_spells_of_others=int(ended_for_others[j]), in_graph=bool(in_graph[j]),
                            group=int(group[j]), level=int(level[j]),
                            timing_mean_moment=float(mean_moment[j]), timing_rank=int(timing_rank[j]),
                            upstreamness=float(u[j]), upstreamness_rank=int(u_rank[j]),
                            triangular_position=int(tri_pos[j]) + 1, name=f'"{names[j]}"')
                       for j in np.lexsort((np.arange(n), level, ~in_graph))])

            # --- Stops: what holds each stopped year.
            stop_rows = []
            kind_years = Counter()                               # stopped years with at least one group of each kind
            holder = Counter()                                   # products that hold the years
            for year, finished, steps, _, stuck, holds in stopped_years:
                for kind in {h[0] for h in holds}:
                    kind_years[kind] += 1
                for kind, members, products in holds:
                    holder[" + ".join(pnames[i] for i in products)] += 1
                    stop_rows.append(dict(
                        year=year, firings=steps, firings_left=plan["total"] - steps,
                        stuck_industries=len(stuck), groups_holding=len(holds), kind=kind,
                        industries=" ".join(codes[j] for j in members),
                        products=" ".join(pcodes[i] for i in products),
                        industry_names=f'"{"; ".join(names[j] for j in members)}"',
                        product_names=f'"{"; ".join(pnames[i] for i in products)}"'))
            if stop_rows:
                write_csv(out / "stops.csv", stop_rows)
            else:
                (out / "stops.csv").write_text("no stopped years\n", encoding="utf-8")

            # --- Summary of this stock.
            firings_left = np.array([plan["total"] - y[2] for y in stopped_years])
            top_wait = np.argsort(-steps_of, kind="stable")[:10]
            top_links = [r for r in link_rows if r["kept"]][:15]
            lines = [
                f"Waits and stops, {N} batches per year, stock {weeks:g} weeks: the {n_years} years of Table 2",
                f"Finished years: {n_years - len(stopped_years)}; stopped years: {len(stopped_years)}.",
                "",
                "Spells of waiting (spells.csv):",
                f"  spells: {n_spells} ({n_spells / n_years:.1f} per year); industries that waited at least once: "
                f"{int((spells_of > 0).sum())} of {n}",
                f"  industry-steps of waiting per year: {steps_of.sum() / n_years:.1f} "
                f"(a spell of 10 steps counts 10)",
            ]
            if n_spells:
                lines += [
                    f"  began by the waiting industry's own batch: {own_batch / n_spells:.1%}",
                    f"  ended by a batch of an industry: {(n_spells - by_import - still_open) / n_spells:.1%}; "
                    f"by an import delivery: {by_import / n_spells:.1%}; still open when the year stopped: "
                    f"{still_open / n_spells:.1%}",
                    "  industries that waited longest (industry-steps over all years):",
                ]
                lines += [f"    {names[j]}: {int(steps_of[j])} steps in {int(spells_of[j])} spells"
                          for j in top_wait if steps_of[j] > 0]
            lines += [
                "",
                f"Links \"industry j waited for industry k\" (links_waited_for.csv): {n_links_all} links; kept "
                f"(found in at least {settings.WAIT_LINK_YEARS:.0%} of the years): {len(kept)}",
                f"  industries in the graph of kept links: {int(in_graph.sum())}; groups of industries that wait "
                f"for one another: {len(groups)} (sizes {groups if groups else '-'})",
                f"  levels of the DAG of groups: {int(level[in_graph].max()) + 1 if in_graph.any() else 0}",
                "  other shares of years (share: links, groups, levels): "
                + "; ".join(f"{s:.0%}: {k} links, groups {g if g else '-'}, {lv} levels" for s, k, g, lv in sensitivity),
                "  kept links with the most spells:",
            ]
            lines += [f"    {r['industry_name'][1:-1]} waited for {r['waited_for_name'][1:-1]}: {r['spells']} spells "
                      f"in {r['years']} years ({r['share_of_spells']:.0%} of its spells)" for r in top_links]
            lines += ["", "The order of dependencies compared with other orders (order.csv):"]
            for label, a, total, p in agree:
                if total:
                    lines.append(f"  kept links that agree with the {label}: {a} of {total} (sign test p = {p:.3g})")
            for label, t, p in taus:
                lines.append(f"  Kendall tau, level vs {label} (industries in the graph): {t:.3f} (p = {p:.3g})")
            for label, t, p in tau_timing:
                lines.append(f"  Kendall tau, timing order vs {label} (all industries): {t:.3f} (p = {p:.3g})")
            lines += ["", f"Stops (stops.csv): {len(stopped_years)} stopped years"]
            if stopped_years:
                lines += [
                    f"  firings left at the stop: median {np.median(firings_left):.0f}, "
                    f"from {firings_left.min()} to {firings_left.max()} (of {plan['total']})",
                    "  stopped years held by (a year can be held by more than one group): "
                    + "; ".join(f"{kind}: {kind_years[kind]}" for kind in KINDS if kind_years[kind]),
                    "  products that hold the years (number of groups):",
                ]
                lines += [f"    {p}: {c}" for p, c in holder.most_common(10)]
            (out / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

            agree_share = {label.split(" (")[0]: (a / total if total else float("nan")) for label, a, total, _ in agree}
            summary_rows.append(dict(
                batches=N, weeks=float(weeks), years=n_years, stopped=len(stopped_years),
                spells_per_year=n_spells / n_years, industry_steps_waited_per_year=steps_of.sum() / n_years,
                share_began_by_own_batch=own_batch / n_spells if n_spells else 0.0,
                share_ended_by_imports=by_import / n_spells if n_spells else 0.0,
                share_open_at_stop=still_open / n_spells if n_spells else 0.0,
                links=n_links_all, links_kept=len(kept), industries_in_graph=int(in_graph.sum()),
                groups=len(groups), largest_group=groups[0] if groups else 1,
                levels=int(level[in_graph].max()) + 1 if in_graph.any() else 0,
                agree_upstreamness=agree_share.get("upstreamness", float("nan")),
                agree_triangular=agree_share.get("triangular order", float("nan")),
                agree_timing=agree_share.get("timing order", float("nan")),
                stops_own_product=kind_years["own product"], stops_shared_product=kind_years["shared product"],
                stops_several_products=kind_years["several products"],
                top_holding_product=f'"{holder.most_common(1)[0][0]}"' if holder else ""))
            print(f"3  Waits    weeks {weeks:>5g}: {n_spells / n_years:.1f} spells per year, {len(kept)} kept links, "
                  f"{len(stopped_years)} stops | {minutes()}")

    write_csv(out_all / "summary.csv", summary_rows)
    print(f"\nPart 3 saved in {out_all}")
