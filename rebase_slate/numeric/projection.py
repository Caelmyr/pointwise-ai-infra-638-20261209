from .fragments import Q_SHIFT


def vector(width, blocks):
    # A term's weight is its signed mantissa in units of 2**-shift.  The
    # receipt q units are 2**-Q_SHIFT, so the exact q-domain contribution is
    # mantissa * 2**(Q_SHIFT - shift).  Every term is summed as an exact
    # integer, which makes the result independent of how a worker split the
    # update into blocks/terms and of their order.
    weights = [0] * width
    for shift, updates in blocks:
        scale = 1 << (Q_SHIFT - shift)
        for col, value in updates:
            weights[col] += value * scale
    return tuple(weights)


def project(weights, audit):
    return audit.project(weights)


def combine(columns, size):
    totals = [0] * size
    for column in columns:
        for index, value in enumerate(column):
            totals[index] += value
    return tuple(totals)


def fits(values, limit):
    return all(-limit <= value <= limit for value in values)
