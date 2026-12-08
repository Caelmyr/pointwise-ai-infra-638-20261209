"""Replay a live capture over a pipe, optionally checking saved receipts."""
import argparse
from contextlib import nullcontext
from itertools import zip_longest
import sys

from .client import ReplayError, child_client
from .contract import Bad
from .files import open_input, report_error
from .lines import lines
from .messages import read_receipt


def options(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture')
    parser.add_argument('--chunk', type=int, default=4096, help='maximum bytes per write')
    parser.add_argument('--timeout', type=float, default=2, help='seconds per request and receipt')
    parser.add_argument('--expected', help='compare against a saved receipt stream')
    args = parser.parse_args(argv)
    if not 1 <= args.chunk <= 65536 or not 0 < args.timeout <= 60:
        parser.error('chunk must be 1–65536, timeout must be greater than 0 and at most 60')
    if args.capture == '-' and args.expected == '-':
        parser.error('cannot read capture and expected receipts from the same stdin')
    return args


def compare(source, saved):
    received = read_receipt(source)
    expected = read_receipt(saved)
    if expected != received:
        raise ReplayError(f'receipt differs: expected {expected!r}, observed {received!r}')


def run(client, source, expected, output):
    wait = 0.0
    count = 0
    expected_lines = lines(expected) if expected is not None else ()
    for request, prior in zip_longest(lines(source), expected_lines):
        if request is None or expected is not None and prior is None:
            raise ReplayError('capture and expected receipt counts differ')
        if request.body is None:
            raise ReplayError(f'capture line {request.number} is oversized')
        result = client.request(request.body)
        if expected is not None:
            compare(result.body, prior.body)
        output.write(result.body)
        output.flush()
        count += 1
        wait = max(wait,result.seconds)
    return count, wait


def main(argv=None):
    args = options(argv)
    command = [sys.executable, '-B', '-m', 'rebase_slate']
    try:
        with open_input(args.capture) as source:
            reference = open_input(args.expected) if args.expected is not None else nullcontext(None)
            with reference as expected, child_client(command,args.chunk,args.timeout) as client:
                count, slowest = run(client,source,expected,sys.stdout.buffer)
        print(f'{count} receipts, max wait {slowest:.6f} s',file=sys.stderr)
    except (ReplayError, Bad, OSError) as exc:
        return report_error('replay',exc)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
