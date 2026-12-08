from .fragments import Q_SHIFT


def vector(width, blocks):
    weights = [0] * width
    for shift, updates in blocks:
        for col, value in updates:
            rounded = abs(value) >> shift
            weights[col] += (-rounded if value < 0 else rounded) << Q_SHIFT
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
