"""Exact settlement of the staged slate when the audit cohort rotates.

A revision must keep every ticket that has already been taken.  Among the
tickets active immediately before the revision the delivered slate has to
pass every row of the new audit (both endpoints of the limit range) and must
not have a feasible strict superset inside that pre-revision set.

The campaign caps the active slate at 20 tickets, so an exact subset search
is bounded and cheap.  We search for the largest compliant extension of the
taken set: a maximum-cardinality feasible set is automatically
inclusion-maximal, which is the completeness condition of the replay
contract.  Ties are resolved deterministically in issue order, keeping the
earliest issued tickets first.

The search is a depth-first enumeration with the running exact score vector
mutated in place.  Two safe bounds prune branches:

* cardinality: even taking every undecided ticket cannot beat the incumbent;
* per-row contribution intervals: the signed extrema of the remaining
  tickets' contributions cannot bring the row back inside the limit range.

Constraint rows are also visited from the sparsest projection outward so
that contradictions surface immediately.  All arithmetic is the exact signed
integer q-domain arithmetic used by the rest of the replay; no floating
point is involved.
"""


def _within_limit(scores, limit):
    for value in scores:
        if value < -limit or value > limit:
            return False
    return True


def choose_slate(entries, claimed, limit):
    """Choose the delivered slate for one audit revision.

    ``entries`` is an ordered iterable of ``(name, projection)`` pairs in
    issue order; each projection is the ticket's ordered score tuple under
    the new audit.  ``claimed`` names are taken tickets and are forced into
    the answer.

    Returns ``(kept, blocked)`` where ``kept`` is the tuple of retained
    ticket names in issue order and ``blocked`` is True when no compliant
    slate containing every taken ticket exists.
    """
    entries = list(entries)
    if not entries:
        return (), False

    claimed = set(claimed)
    row_count = len(entries[0][1])
    raw_projections = [scores for _name, scores in entries]

    # Check selective rows first: a row touched by few tickets usually gives
    # the earliest contradiction.  Row order does not affect compliance.
    support = [0] * row_count
    for scores in raw_projections:
        for row, value in enumerate(scores):
            if value:
                support[row] += 1
    order = sorted(range(row_count), key=support.__getitem__)
    projections = [tuple(scores[row] for row in order) for scores in raw_projections]
    names = [name for name, _scores in entries]

    forced = []
    free = []
    base = [0] * row_count
    for index, name in enumerate(names):
        if name in claimed:
            forced.append(index)
            for row in range(row_count):
                base[row] += projections[index][row]
        else:
            free.append(index)

    free_count = len(free)

    # Fast path: the whole pre-revision slate already complies.
    full = base[:]
    for index in free:
        ticket_scores = projections[index]
        for row in range(row_count):
            full[row] += ticket_scores[row]
    if _within_limit(full, limit):
        return tuple(names), False

    # Per-depth extrema of the suffix of pending tickets: for each row the
    # smallest/largest contribution any subset of the suffix can add.
    suffix_min = [[0] * row_count for _ in range(free_count + 1)]
    suffix_max = [[0] * row_count for _ in range(free_count + 1)]
    for depth in range(free_count - 1, -1, -1):
        ticket_scores = projections[free[depth]]
        lower = suffix_min[depth + 1]
        upper = suffix_max[depth + 1]
        here_min = suffix_min[depth]
        here_max = suffix_max[depth]
        for row, value in enumerate(ticket_scores):
            here_min[row] = lower[row] + (value if value < 0 else 0)
            here_max[row] = upper[row] + (value if value > 0 else 0)

    best_count = -1
    best_mask = None
    current = base[:]
    low_bound = -limit
    high_bound = limit

    def search(depth, count, mask):
        nonlocal best_count, best_mask

        # The chosen prefix is itself a legal stopping point when it complies;
        # recording it seeds the cardinality bound.
        compliant = True
        for row in range(row_count):
            value = current[row]
            if value < low_bound or value > high_bound:
                compliant = False
                break
        if compliant and (count > best_count or
                          (count == best_count and (best_mask is None or mask < best_mask))):
            best_count = count
            best_mask = mask

        if count + (free_count - depth) < best_count:
            return

        # No subset of the remaining tickets can repair a row out of range.
        lower = suffix_min[depth]
        upper = suffix_max[depth]
        for row in range(row_count):
            if current[row] + upper[row] < low_bound or \
               current[row] + lower[row] > high_bound:
                return

        if depth == free_count:
            return

        index = free[depth]
        ticket_scores = projections[index]

        # Include this pending ticket first (keeps issue-order preference),
        # mutating the shared exact vector and undoing on return.
        for row, value in enumerate(ticket_scores):
            current[row] += value
        search(depth + 1, count + 1, mask | (1 << depth))
        for row, value in enumerate(ticket_scores):
            current[row] -= value

        # Leave it withdrawn.
        search(depth + 1, count, mask)

    search(0, 0, 0)

    if best_mask is None:
        # No compliant slate contains all taken tickets: the campaign blocks
        # and keeps every ticket until a later legal audit.
        return (), True

    kept_indices = set(forced)
    for depth, index in enumerate(free):
        if best_mask & (1 << depth):
            kept_indices.add(index)
    kept = tuple(name for index, name in enumerate(names) if index in kept_indices)
    return kept, False
