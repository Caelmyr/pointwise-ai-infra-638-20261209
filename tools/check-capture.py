"""Summarize the sizes and coordinate coverage of each audit in a replay capture."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rebase_slate.numeric.audit import Audit
from rebase_slate.stream.contract import Bad, MAX_COLS, integer
from rebase_slate.stream.files import open_input, report_error
from rebase_slate.stream.lines import lines
from rebase_slate.stream.messages import encode, read_request


def coverage(source):
    current = None
    for frame in lines(source):
        try:
            action, values = read_request(frame.body)
            if action == 'start':
                if current is not None:
                    raise Bad('already_open')
                label, width, _, rows = values
                width = integer(width,1,MAX_COLS)
                compiled = Audit.parse(rows,width)
                current = label,width,0
            elif action == 'refresh':
                if current is None:
                    raise Bad('no_campaign')
                label,width,previous = current
                compiled = Audit.parse(values[0],width)
                current = label,width,previous+1
            elif action == 'end':
                current = None
                continue
            else:
                continue
            yield {'line':frame.number,'label':current[0],'revision':current[2],
                   'row_count':len(compiled),'feature_ranges_including_zero':compiled.envelope()}
        except Bad as exc:
            yield {'line':frame.number,'error':str(exc)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',nargs='?',default='-')
    args = parser.parse_args(argv)
    try:
        with open_input(args.capture) as source:
            for row in coverage(source):
                print(encode(row))
    except OSError as exc:
        return report_error('check-capture',exc)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
