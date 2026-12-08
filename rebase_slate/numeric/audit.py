"""Sparse audit rows shared by individual offers and refreshed projection batches."""
from dataclasses import dataclass

from ..stream import Bad, MAX_ROWS, array, identifier, integer


@dataclass(frozen=True, slots=True)
class Row:
    name: str
    terms: tuple

    def score(self, weights):
        return sum(weights[coordinate] * feature for coordinate, feature in self.terms)


@dataclass(frozen=True, slots=True)
class Audit:
    width: int
    rows: tuple

    @classmethod
    def parse(cls, values, width):
        compiled = []
        seen = set()
        for observation in array(values, 1, MAX_ROWS):
            key, features = array(observation, 2, 2)
            key = identifier(key)
            if key in seen:
                raise Bad('duplicate_row')
            seen.add(key)
            terms = []
            for col, value in enumerate(array(features,width,width)):
                feature = integer(value,-(1 << 15),(1 << 15)-1)
                if feature:
                    terms.append((col,feature))
            compiled.append(Row(key,tuple(terms)))
        return cls(width,tuple(compiled))

    def __len__(self):
        return len(self.rows)

    def project(self, weights):
        if len(weights) != self.width:
            raise ValueError('weight vector does not match audit width')
        return tuple(row.score(weights) for row in self.rows)

    def name_scores(self, values):
        return [(row.name,value) for row,value in zip(self.rows,values,strict=True)]

    def project_batch(self, adapters):
        """Return one row-ordered column per adapter, using only nonzero coordinates."""
        keys = []
        vectors = []
        for key, weights in adapters:
            if len(weights) != self.width:
                raise ValueError('weight vector does not match audit width')
            keys.append(key)
            vectors.append(weights)
        if not vectors:
            return {}
        by_coordinate = [[] for _ in range(self.width)]
        for destination, weights in enumerate(vectors):
            for coordinate, value in enumerate(weights):
                if value != 0:
                    by_coordinate[coordinate].append((destination,value))
        columns = [[] for _ in vectors]
        for row in self.rows:
            totals = [0] * len(vectors)
            for coordinate, feature in row.terms:
                for destination, value in by_coordinate[coordinate]:
                    totals[destination] += value * feature
            for column, value in zip(columns, totals, strict=True):
                column.append(value)
        return {key:tuple(column) for key,column in zip(keys,columns,strict=True)}

    def envelope(self):
        """Describe which input coordinates are exercised, irrespective of value signs."""
        span = [(0,0)] * self.width
        for row in self.rows:
            for pos, feature in row.terms:
                lo, hi = span[pos]
                span[pos] = min(lo,feature), max(hi,feature)
        return tuple(span)
