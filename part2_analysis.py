# -*- coding: utf-8 -*-
"""
Part 2. Analysis of the firing logs (paper, Sections 7 and 9), for each number of
batches in settings.BATCHES. Uses the files saved by Part 1.

  2a. For every industry and every n (its 1st, 2nd, ... firing), the
      distribution of the moment (0 = start of the year, 1 = end) at which its
      n-th firing happened, over all finished years.
  2b. A sequence: industries ranked by how early they fire, compared with the
      reference years.
  2c. A DAG: a link A -> B when A's n-th firing comes before B's n-th firing in
      clearly more than half of the cases.
  2d. Only where some years stopped: waiting and selection. In the first K
      firings of every year, where K is the number of firings of the year that
      stopped first (so every year is still running), the lead of each
      industry in the completed years is split into two parts:
        waiting    all years (completed and stopped) against the reference years:
                   no year is left out, so this part comes from waiting alone;
        selection  the completed years against all years: this part comes from
                   leaving out the years that stopped. It equals the share of
                   stopped years times (completed years minus stopped years).
The analysis is made for the firing logs at the stock found by the search
(paths/batches{N}_chosen) and at LOG_STOCK, if given (paths/batches{N}_stock{w}).
Saved in settings.OUT: one folder per set of firing logs, analysis_batches{N}/
(at the stock found by the search) and analysis_batches{N}_stock{w}/ (at LOG_STOCK).
"""
import json

import numpy as np
from scipy.stats import kendalltau

import settings
from firing_stats import (benjamini_hochberg, cycles_in, dag_links, earliness, firing_moments, load_logs,
                          pairwise_order, welch, window_lateness)
from helpers import write_csv


def part2_analysis(sut):
    OUT = settings.OUT
    for N in settings.BATCHES:
        sets = [("chosen", f"analysis_batches{N}")]
        if N in settings.LOG_STOCK:
            w = settings.LOG_STOCK[N]
            sets.append((f"stock{w:g}", f"analysis_batches{N}_stock{w:g}"))
        reference_dir = OUT / "paths" / f"batches{N}_reference"
        for name, out_name in sets:
            chosen_dir = OUT / "paths" / f"batches{N}_{name}"
            if not (list(chosen_dir.glob("part_*.npz")) and list(reference_dir.glob("part_*.npz"))):
                print(f"No firing logs in {chosen_dir.name} (or no reference logs): run Part 1 first.")
                continue
            analyze(sut, N, chosen_dir, reference_dir, OUT / out_name)


def analyze(sut, N, chosen_dir, reference_dir, out):
    """Part 2 for the firing logs in chosen_dir, against the reference years in reference_dir."""
    FDR = settings.FDR
    n_industries = sut.n_industries
    industries, industry_codes = sut.industry_names, sut.industry_codes
    out.mkdir(exist_ok=True)
    for old in ("timing_links.csv", "sequence.png", "waiting_and_selection.csv"):   # written only in some runs
        (out / old).unlink(missing_ok=True)
    stock = json.loads((chosen_dir / "info.json").read_text(encoding="utf-8"))["weeks"]

    # --- 2a. The moments of every industry's n-th firing.
    logs, years, finished, blocked_share = load_logs(chosen_dir)
    ref_logs, ref_years, _, _ = load_logs(reference_dir)
    if len(logs) < 10 or len(ref_logs) < 10:
        print(f"Too few finished years for {N} batches ({len(logs)} and {len(ref_logs)}): skipped.")
        return
    moments = firing_moments(logs, N, n_industries)            # finished years at the chosen stock
    ref_moments = firing_moments(ref_logs, N, n_industries)    # reference years (52 weeks of stock)
    print(f"\n=== Part 2, {N} batches: {len(logs)} of {years} years finished at {stock:g} weeks; "
          f"{len(ref_logs)} reference years")

    # In the reference nothing ever waits, so all industries behave alike: the
    # reference moment of the n-th firing is the same for every industry.
    ref_median_n = np.median(ref_moments, axis=(0, 1))          # one value per n
    rows = []
    for j in range(n_industries):
        for n in range(N):
            x = moments[:, j, n]
            rows.append(dict(industry=industry_codes[j], n=n + 1,
                             median=float(np.median(x)), p10=float(np.percentile(x, 10)),
                             p90=float(np.percentile(x, 90)),
                             reference_median=float(ref_median_n[n]),
                             lead_weeks=float((np.median(x) - ref_median_n[n]) * 52)))
    write_csv(out / "distributions.csv", rows)

    # --- 2b. The sequence: how early each industry fires, in weeks,
    # compared with the reference (negative = earlier). An industry counts as
    # clearly earlier or later when its q-value is below FDR.
    lead, half, q_lead = earliness(moments, ref_moments)
    earlier = int(((q_lead < FDR) & (lead < 0)).sum())
    later = int(((q_lead < FDR) & (lead > 0)).sum())
    # Check: the same test within the reference years (even years against odd
    # years, so that the two samples are independent) should find (almost) none.
    _, _, ref_q_lead = earliness(ref_moments[0::2], ref_moments[1::2])
    ref_found = int((ref_q_lead < FDR).sum())
    # Is the ranking the same early and late in the year? The ranking from the
    # first half of the firings, in one half of the years, is compared with the
    # ranking from the second half of the firings, in the other half of the
    # years. (Using different years keeps chance from making them look alike.)
    early = moments[0::2, :, : N // 2].mean(axis=(0, 2))
    late = moments[1::2, :, N // 2:].mean(axis=(0, 2))
    stability, stability_p = kendalltau(early, late)

    # --- 2c. The DAG from the firing logs.
    share, t, p = pairwise_order(moments)
    links = dag_links(share, t, p, FDR)
    is_dag, on_cycles = cycles_in(links, n_industries)
    # Check: the same procedure on the reference years should find (almost) no links.
    ref_links = dag_links(*pairwise_order(ref_moments), FDR)

    # --- 2d. Waiting and selection, where some years stopped (see the top of this file).
    split = []
    stopped = years - len(logs)
    if stopped >= 2:
        all_logs, _, all_finished, _ = load_logs(chosen_dir, keep_all=True)
        K = int((all_logs[~all_finished] >= 0).sum(axis=1).min())     # firings of the year that stopped first
        x_all = window_lateness(all_logs, K, N, n_industries)          # every year, completed or stopped
        x_ref_years = window_lateness(ref_logs, K, N, n_industries)
        x_ref = x_ref_years.mean(axis=1)                               # one value per reference year
        x_fin, x_stop = x_all[all_finished], x_all[~all_finished]
        total, total_half, total_p = welch(x_fin, x_ref)               # completed years against the reference
        waiting, waiting_half, waiting_p = welch(x_all, x_ref)         # all years against the reference
        gap, gap_half, gap_p = welch(x_fin, x_stop)                    # completed against stopped years
        share_stopped = stopped / years
        selection, selection_half = share_stopped * gap, share_stopped * gap_half
        q_total, q_waiting, q_selection = (benjamini_hochberg(total_p), benjamini_hochberg(waiting_p),
                                           benjamini_hochberg(gap_p))
        # Check: the waiting test within the reference years (even against odd years) should find (almost) none.
        _, _, check_p = welch(x_ref_years[0::2], x_ref_years[1::2].mean(axis=1))
        check_found = int((benjamini_hochberg(check_p) < FDR).sum())
        order_w = np.argsort(52 * total)
        write_csv(out / "waiting_and_selection.csv",
                  [dict(industry=industry_codes[j], lead_weeks=float(52 * total[j]), q=float(q_total[j]),
                        waiting_weeks=float(52 * waiting[j]), waiting_low=float(52 * (waiting[j] - waiting_half[j])),
                        waiting_high=float(52 * (waiting[j] + waiting_half[j])), waiting_q=float(q_waiting[j]),
                        selection_weeks=float(52 * selection[j]),
                        selection_low=float(52 * (selection[j] - selection_half[j])),
                        selection_high=float(52 * (selection[j] + selection_half[j])),
                        selection_q=float(q_selection[j]), name=f'"{industries[j]}"')
                   for j in order_w])

        def count(part, q):
            return int(((q < FDR) & (part < 0)).sum()), int(((q < FDR) & (part > 0)).sum())

        tau_parts, tau_parts_p = kendalltau(waiting, selection)
        split = [
            "",
            "Waiting and selection (waiting_and_selection.csv):",
            f"  window: the first {K} firings of every year ({K / logs.shape[1]:.1%} of a finished year), "
            "where every year is still running (K = firings of the year that stopped first)",
            f"  average lead of all industries in the window, in weeks: completed years {52 * total.mean():.3f} "
            f"= waiting {52 * waiting.mean():.3f} + selection {52 * selection.mean():.3f}",
            f"  spread of the leads across industries (standard deviation, weeks): completed years "
            f"{52 * total.std():.3f}; waiting part {52 * waiting.std():.3f}; selection part {52 * selection.std():.3f}",
            "  industries clearly earlier / later (false-discovery rate {}):".format(FDR),
            "    completed years against the reference: {} / {}".format(*count(total, q_total)),
            "    waiting part (all years against the reference): {} / {}".format(*count(waiting, q_waiting)),
            "    selection part (completed against stopped years): {} / {}".format(*count(selection, q_selection)),
            f"  Kendall tau between the waiting part and the selection part: {tau_parts:.3f} (p = {tau_parts_p:.3g})",
            f"  check on the reference years (even against odd years): {check_found} industries found "
            "(should be about 0)",
        ]

    rank = np.argsort(lead)                                      # earliest first
    write_csv(out / "sequence.csv",
              [dict(rank=r + 1, industry=industry_codes[j], lead_weeks=float(lead[j]),
                    low=float(lead[j] - half[j]), high=float(lead[j] + half[j]), q=float(q_lead[j]),
                    name=f'"{industries[j]}"')
               for r, j in enumerate(rank)])
    if links:
        write_csv(out / "timing_links.csv",
                  [dict(source=industry_codes[a], target=industry_codes[b], share_first=s, t=tt, q=qq,
                        source_name=f'"{industries[a]}"', target_name=f'"{industries[b]}"')
                   for a, b, s, tt, qq in links])

    summary = [
        f"Firing-log analysis, {N} batches per year",
        f"Chosen stock: {stock:g} weeks of use. Years: {years}, finished: {len(logs)}, "
        f"stopped: {years - len(logs)}. Reference years (52 weeks): {len(ref_logs)}.",
        "",
        "Blocking (some industry with batches left had to wait for an input):",
        f"  finished years with any blocking: {np.mean(blocked_share[finished] > 0):.1%}",
        f"  average share of steps with blocking: {np.mean(blocked_share[finished]):.2%}",
        "  If there is no blocking, there is no reason for an order, and the results below show none.",
        "",
        "Sequence (sequence.csv):",
        f"  industries clearly earlier than the reference: {earlier}; clearly later: {later} "
        f"(false-discovery rate {FDR})",
        f"  average lead of all industries: {lead.mean():.3f} weeks",
        f"  check on the reference years: {ref_found} industries found (should be about 0)",
        f"  stability: ranking from early firings vs ranking from late firings, in different years "
        f"(Kendall tau): {stability:.3f} (p = {stability_p:.3g}; about 0 if there is no order)",
        "",
        "DAG from the firing logs (timing_links.csv):",
        f"  links found: {len(links)} of {n_industries * (n_industries - 1) // 2} pairs "
        f"(false-discovery rate {FDR})",
        f"  is a DAG: {is_dag}; industries on cycles: {on_cycles}",
        f"  check on the reference years: {len(ref_links)} links found (should be about 0)",
    ] + split

    (out / "summary.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print("\n".join("  " + line for line in summary[1:]))

    try:                                           # figure: the sequence, earliest first
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7, 3.5))
        x = np.arange(n_industries)
        ax.errorbar(x, lead[rank], yerr=half[rank], fmt="o", ms=2, lw=0.6)
        ax.axhline(0, color="grey", lw=0.8)
        ax.set_xlabel("Industries, from earliest to latest")
        ax.set_ylabel("Lead in weeks\n(negative = earlier)")
        ax.set_title(f"{N} batches, stock {stock:g} weeks")
        fig.tight_layout()
        fig.savefig(out / "sequence.png", dpi=200)
        plt.close(fig)
    except ImportError:
        pass
    print(f"  Saved in {out}")
