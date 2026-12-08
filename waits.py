# -*- coding: utf-8 -*-
"""
Waits and stops (paper, Sections 7.6 and 9.6).

Question: in a simulated year, which industry waited, for which batch, for how
long, and for whom? And when a year stops, what holds it?
Example: industry j has batches left, but a batch of industry k uses the last
units of steel, so that less steel is left than one batch of j needs. From that
step, j waits. j can run again only when a firing brings the last input that it
lacks, for example a batch of the steel industry, or an import delivery of
steel. This stretch of steps is one spell of waiting, and "j waited for" the
steel industry (or for the imports of steel).

The replay takes the saved order of firings of a year and fires the same
transitions again, in the same order, from the same opening stock. It checks
that every saved firing was possible at its step, that a finished year ends at
z0 + N f, and that it finds the same number of waiting steps as the simulation.

Terms:
  spell       a stretch of steps during which an industry with batches left lacks
              at least one input, so that it cannot run
  batch       the batch that the industry waits to run (1 = its first batch)
  began by    the firing after which the industry lacks an input: it used an input
              that was then missing (it can be the waiting industry's own batch)
  ended by    the firing that brought the last missing input (an industry batch or
              an import delivery); a spell that is still open when the year stops
              has no end
  waits for   in a stopped year, industry j waits for industry k if j lacks a
              product of which a batch of k would add some (k has batches left)

Orders from the structure of the table, for comparison (paper, Section 7.6):
  upstreamness       (Antras et al., 2012) the average number of production stages
                     between a peso of an industry's output and final demand
  triangular order   an order of the industries that puts as much as possible of
                     the value of the flows between industries on one side of the
                     diagonal (the problem studied by Fukui, 1986), found by moving
                     one industry at a time to its best position
"""
import networkx as nx
import numpy as np

NO_STEP = -1            # in a spell: began at the opening, or still open when the year stopped
OPENING = -1            # "began by" the opening (the industry lacked an input at the start)


def replay_year(plan, z0, row, steps):
    """Fire the saved transitions of one year again, in their saved order, and record every spell of waiting.

    row: the saved order (transition numbers: industries first, then import deliveries; -1 after a stop).
    steps: the number of firings in the year.

    Returns a dict:
      spells     list of (industry, batch, began_step, began_by, began_products,
                 ended_step, ended_by, ended_products); a step is the number of the firing
                 (0 = the first firing). ended_step = NO_STEP if the spell was still open
                 when the year stopped.
      blocked    the number of steps at which some industry with batches left had to wait
                 (the same count as the simulation makes)
      finished   True if every batch and every delivery fired
      z, batches_left, lacks   the state after the last firing
    """
    A, change, changed = plan["A"], plan["change"], plan["changed"]
    m, imported, N = plan["m"], plan["imported"], plan["N"]
    n = A.shape[1]
    z = z0.copy()
    batches_left = np.full(n, N)
    deliveries_left = np.full(len(imported), N)
    lacks = z[:, None] < A                                  # lacks[i, j]: industry j lacks product i
    n_lacking = lacks.sum(axis=0).astype(np.int64)
    waiting = (n_lacking > 0) & (batches_left > 0)
    # The spell that each industry is in now (if it waits): its start.
    began_step = np.full(n, NO_STEP)
    began_by = np.full(n, OPENING)
    began_products = [()] * n
    batch = np.zeros(n, dtype=np.int64)
    for j in np.flatnonzero(waiting):                      # waits from the start (only if z0 is very small)
        began_products[j] = tuple(np.flatnonzero(lacks[:, j]).tolist())
        batch[j] = 1
    spells = []
    blocked = 0
    for s in range(steps):
        if waiting.any():
            blocked += 1
        tr = int(row[s])
        if tr < n:                                          # one batch of industry tr
            if n_lacking[tr] > 0 or batches_left[tr] == 0:
                raise RuntimeError(f"Replay: the saved firing at step {s} (industry {tr}) was not possible.")
            z += change[tr]
            batches_left[tr] -= 1
            rows = changed[tr]
        else:                                               # one import delivery
            t = tr - n
            if deliveries_left[t] == 0:
                raise RuntimeError(f"Replay: the saved delivery at step {s} was not due.")
            i = imported[t]
            z[i] += m[i]
            deliveries_left[t] -= 1
            rows = np.array([i])
        old = lacks[rows]
        new = z[rows, None] < A[rows]
        n_lacking += new.sum(axis=0) - old.sum(axis=0)
        lacks[rows] = new
        now = (n_lacking > 0) & (batches_left > 0)
        if (now != waiting).any():
            for j in np.flatnonzero(now & ~waiting):       # a spell begins after this firing
                began_step[j] = s
                began_by[j] = tr
                began_products[j] = tuple(rows[new[:, j] & ~old[:, j]].tolist())
                batch[j] = N - batches_left[j] + 1
            for j in np.flatnonzero(waiting & ~now):       # this firing brought the last missing input
                spells.append((int(j), int(batch[j]), int(began_step[j]), int(began_by[j]), began_products[j],
                               s, tr, tuple(rows[old[:, j] & ~new[:, j]].tolist())))
            waiting = now
    for j in np.flatnonzero(waiting):                       # spells still open when the year stopped
        spells.append((int(j), int(batch[j]), int(began_step[j]), int(began_by[j]), began_products[j],
                       NO_STEP, NO_STEP, ()))
    finished = steps == plan["total"]
    # Checks: a finished year ends at z0 + N f; in a stopped year, every delivery has
    # arrived and no industry with batches left can run.
    if finished and not np.array_equal(z, z0 + N * plan["f_tilde"]):
        raise RuntimeError("Replay: a finished year must leave z0 + N f.")
    if not finished and (deliveries_left.any() or ((n_lacking == 0) & (batches_left > 0)).any()):
        raise RuntimeError("Replay: a stopped year must have nothing left that can fire.")
    return dict(spells=spells, blocked=blocked, finished=finished, z=z, batches_left=batches_left, lacks=lacks)


def what_holds(plan, batches_left, lacks):
    """What holds a stopped year.

    Every industry with batches left (a stuck industry) lacks some product. j waits
    for k if j lacks a product of which a batch of k would add some, and k is stuck
    too (it has batches left). The groups of industries that wait for one another
    (the strongly connected parts of this graph) form a DAG; the groups at its
    bottom wait for nothing outside themselves, so nothing can ever free them. Each
    of them is one of:
      "own product"       one industry that waits for its own product (it lacks a
                          product that only it can add), like Steam in the paper's
                          figure of single years, panel (d);
      "shared product"    several industries that all make one product and all lack it;
      "several products"  several industries that wait for one another's products.
    (With an opening stock of at least 1 week, every product that a stuck industry
    lacks can be added by some stuck industry, so there is no other case; the code
    reports "no maker left" if there were one.)

    Returns: the stuck industries, and a list of (kind, industries, products that
    they lack and that only the group can add) for each group that holds the year.
    """
    change = plan["change"]                                 # change[k, i] > 0: a batch of k adds product i
    stuck = np.flatnonzero(batches_left > 0)
    G = nx.DiGraph()
    G.add_nodes_from(stuck.tolist())
    for j in stuck:
        for i in np.flatnonzero(lacks[:, j]):
            for k in stuck[change[stuck, i] > 0]:
                G.add_edge(int(j), int(k))
    C = nx.condensation(G)
    holds = []
    for c in C.nodes:
        if C.out_degree(c) > 0:
            continue
        members = sorted(C.nodes[c]["members"])
        inside = np.array(members)
        products = sorted({int(i) for j in members for i in np.flatnonzero(lacks[:, j])
                           if (change[inside, i] > 0).any()})
        if len(members) > 1:
            kind = "shared product" if len(products) == 1 else "several products"
        elif G.has_edge(members[0], members[0]):
            kind = "own product"
        else:
            kind = "no maker left"
        holds.append((kind, members, products))
    return stuck.tolist(), holds


def replay_file(plan, file, first_year):
    """Replay every year saved in one file of firing logs.

    Returns, for every year: (year number, finished, steps, spells, stuck
    industries, groups that hold the year). Years are numbered from first_year."""
    d = np.load(file)
    out = []
    for r in range(len(d["steps"])):
        steps = int(d["steps"][r])
        res = replay_year(plan, d["z0"], d["order"][r], steps)
        if res["blocked"] != int(d["blocked"][r]) or res["finished"] != bool(d["finished"][r]):
            raise RuntimeError(f"Replay of {file.name}, year {r}: not the same as the simulation.")
        stuck, holds = ([], []) if res["finished"] else what_holds(plan, res["batches_left"], res["lacks"])
        out.append((first_year + r, res["finished"], steps, res["spells"], stuck, holds))
    return out


# --- The graph of "waited for" links: groups and levels ------------------------

def groups_and_levels(n, links):
    """Groups and levels of the graph of links j -> k ("industry j waited for industry k").

    Industries that wait for one another (directly or through others) are joined
    into one group (a strongly connected part of the graph). The groups form a DAG.
    Level 0: groups that waited for no other group; level L: groups whose longest
    chain of waits down to level 0 has L links. A higher level means further from
    the start of the chains of waits.

    Returns: group[j] (a number for each industry; numbers follow the levels) and level[j]."""
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    G.add_edges_from(links)
    C = nx.condensation(G)                                  # one node per group; edges between groups
    level_of = {}
    for c in reversed(list(nx.topological_sort(C))):        # the groups waited for come first
        level_of[c] = 1 + max((level_of[d] for d in C.successors(c)), default=-1)
    order = sorted(C.nodes, key=lambda c: (level_of[c], min(C.nodes[c]["members"])))
    group, level = np.zeros(n, dtype=np.int64), np.zeros(n, dtype=np.int64)
    for g, c in enumerate(order):
        for j in C.nodes[c]["members"]:
            group[j], level[j] = g, level_of[c]
    return group, level


# --- Orders from the structure of the table ------------------------------------

def industry_flows(sut):
    """Z[k, j]: the value of industry k's output that industry j uses, in million pesos.

    The use table says how much of each product an industry uses, not which industry
    made it. Each use of product i is split over the makers of i (and imports) in
    proportion to their shares of the supply of i (the fixed product-sales structure),
    and the imported part is left out."""
    supply = sut.V.sum(axis=1) + sut.M                      # total supply of each product
    share = np.divide(sut.V, supply[:, None], out=np.zeros_like(sut.V), where=supply[:, None] > 0)
    return share.T @ sut.U


def upstreamness(sut):
    """Upstreamness of each industry (Antras et al., 2012), computed from the supply and use tables.

    A peso of product i goes either to final demand (1 stage), or to industry j as an
    input (share U[i, j] / supply_i), where it becomes part of j's output, which is a
    mix of products. So u_i = 1 + sum_j (U[i, j] / supply_i) * u(j), where u(j), the
    upstreamness of industry j, is the average of u over j's output mix. Exports and
    changes in inventories count as final demand. Returns u(j) for every industry."""
    supply = sut.V.sum(axis=1) + sut.M
    output = sut.V.sum(axis=0)                              # output of each industry
    mix = sut.V / output[None, :]                           # mix[i, j]: share of product i in j's output
    delta = (sut.U / supply[:, None]) @ mix.T               # delta[i, k]: stages from product i to product k
    u_product = np.linalg.solve(np.eye(len(supply)) - delta, np.ones(len(supply)))
    return mix.T @ u_product


def triangular_order(Z, starts):
    """An order of the industries in which as much as possible of the flows Z[k, j]
    goes from an industry to industries later in the order (the diagonal is left
    out). From each starting order in `starts`, the search moves one industry at a
    time to the position that adds the most to this total, until no move adds
    anything (a local optimum: the problem is hard to solve exactly). The best
    result is kept.

    Returns: position[j] (0 = first, the most upstream) and the share of the flows
    between different industries that goes forward (from earlier to later)."""
    best = None
    for start in starts:
        position, forward = _improve_order(Z, list(start))
        if best is None or forward > best[1]:
            best = (position, forward)
    return best


def _improve_order(Z, order):
    """The local search of triangular_order, from one starting order."""
    n = len(Z)
    W = Z.astype(float).copy()
    np.fill_diagonal(W, 0.0)
    improved = True
    while improved:
        improved = False
        for a in list(order):
            p = order.index(a)
            rest = order[:p] + order[p + 1:]
            # Gain of putting a at position q of `rest` instead of at the start:
            # the industries before a now send forward to a, and a no longer sends forward to them.
            x = np.array([W[b, a] - W[a, b] for b in rest])
            gain = np.concatenate([[0.0], np.cumsum(x)])     # gain[q]: a placed before rest[q]
            q = int(np.argmax(gain))
            if gain[q] > gain[p] + 1e-9 * W.sum():
                order = rest[:q] + [a] + rest[q:]
                improved = True
    position = np.empty(n, dtype=np.int64)
    position[order] = np.arange(n)
    forward = W[np.subtract.outer(position, position) < 0].sum()
    return position, forward / W.sum()
