"""Read bounded replay lines and preserve the next record after an oversized line."""
from dataclasses import dataclass


MAX_RECORD = 1 << 20


@dataclass(frozen=True, slots=True)
class Line:
    number: int
    body: bytes | None


def _drain(source, limit):
    while True:
        chunk = source.readline(limit + 1)
        if not chunk or chunk.endswith(b'\n'):
            return


def lines(source, limit=MAX_RECORD):
    number = 0
    while raw := source.readline(limit + 1):
        number += 1
        if len(raw) <= limit:
            yield Line(number, raw)
        elif raw.endswith(b'\n'):
            yield Line(number, raw[:-1])
        else:
            _drain(source, limit)
            yield Line(number, None)
