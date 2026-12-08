"""Validate the fixed-point fragments a worker used to encode one update."""
from ..stream import array, integer


Q_SHIFT = 20
MAX_BLOCKS = 64
MAX_TERMS = 64


def blocks(value, width):
    out = []
    for block in array(value,1,MAX_BLOCKS):
        shift, updates = array(block,2,2)
        power = integer(shift,0,Q_SHIFT)
        terms = []
        for pair in array(updates,1,MAX_TERMS):
            col, weight = array(pair,2,2)
            index = integer(col,0,width-1)
            mantissa = integer(weight,-(1 << 31),(1 << 31)-1)
            terms.append((index,mantissa))
        out.append((power,terms))
    return out
