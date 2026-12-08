"""Open command-line streams without taking ownership of standard streams."""
from contextlib import nullcontext
import sys


def open_input(path):
    if path == '-':
        return nullcontext(sys.stdin.buffer)
    return open(path,'rb')


def report_error(command, exc):
    print(f'{command}: {exc}',file=sys.stderr)
    return 1
