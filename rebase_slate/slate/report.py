"""Summarize production receipts without reading weights or source audit captures."""
from collections import Counter
from dataclasses import dataclass, field
import argparse


from ..stream import Bad, encode, open_input, read_lines, read_receipt, report_error


@dataclass(slots=True)
class Window:
    label: str
    revisions: int = 0
    blocked_revisions: int = 0
    issued: int = 0
    held: int = 0
    taken: int = 0
    withdrawn: int = 0
    served_predictions: int = 0
    blocked_predictions: int = 0
    peak_abs_q: int = 0
    errors: Counter = field(default_factory=Counter)

    def consume(self, row):
        event = row['event']
        if event == 'offer':
            if row['issued']:
                self.issued += 1
            else:
                self.held += 1
        elif event == 'take':
            self.taken += 1
        elif event == 'refresh':
            self.revisions += 1
            self.blocked_revisions += int(row['blocked'])
            self.withdrawn += len(row['withdrawn'])
        elif event == 'predict':
            if row['blocked']:
                self.blocked_predictions += 1
            else:
                self.served_predictions += 1
                for _, score in row['scores_q']:
                    self.peak_abs_q = max(self.peak_abs_q, abs(score))
        elif event == 'error':
            self.errors[row['code']] += 1

    def export(self, complete):
        return {'label': self.label, 'complete': complete, 'revisions': self.revisions,
                'blocked_revisions': self.blocked_revisions, 'issued': self.issued, 'held': self.held,
                'taken': self.taken, 'withdrawn': self.withdrawn, 'served_predictions': self.served_predictions,
                'blocked_predictions': self.blocked_predictions, 'peak_abs_q': self.peak_abs_q,
                'errors': dict(sorted(self.errors.items()))}


def summarize(source):
    current = None
    for line in read_lines(source):
        try:
            row = read_receipt(line.body)
            event = row['event']
            if event == 'start':
                if current is not None:
                    raise Bad('out_of_order_start')
                current = Window(row['label'])
            elif current is None:
                if event == 'error':
                    yield {'label': None, 'error': row['code']}
                else:
                    raise Bad('missing_start')
            elif event == 'end':
                if current.label != row['label']:
                    raise Bad('different_end_label')
                yield current.export(complete=True)
                current = None
            else:
                current.consume(row)
        except (Bad, KeyError, TypeError) as exc:
            raise Bad(f'line {line.number}: {exc}') from exc
    if current is not None:
        yield current.export(complete=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipts', nargs='?', default='-')
    args = parser.parse_args(argv)
    try:
        source = open_input(args.receipts)
        with source as stream:
            for result in summarize(stream):
                print(encode(result))
    except (OSError,Bad) as exc:
        return report_error('report',exc)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
