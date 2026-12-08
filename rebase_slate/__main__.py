import argparse
import sys

from .slate.campaign import Campaign
from .stream.files import open_input, report_error
from .stream.lines import lines
from .stream.messages import encode
from .stream.session import Session


def run(source, output):
    session = Session(Campaign)
    for line in lines(source):
        print(encode(session.accept(line.body)),file=output,flush=True)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description='Replay adapter offers on shadow inference audit rows.')
    parser.add_argument('capture', nargs='?', default='-')
    args = parser.parse_args(argv)
    try:
        source = open_input(args.capture)
        with source as stream:
            return run(stream, sys.stdout)
    except BrokenPipeError:
        return 1
    except OSError as exc:
        return report_error('rebase-slate',exc)


if __name__ == '__main__':
    raise SystemExit(main())
