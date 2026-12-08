"""Generate deterministic adapter rotation replay from noisy shadow audit cohorts."""
import argparse
import json
import random


def request(op, **values):
    return {'op': op, **values}


def capture(profile, windows):
    rng = random.Random(18583 if profile == 'rotate' else 59747)
    width = 19
    q = 1 << 20
    for index in range(windows):
        quiet = [[f'w.{row}', [0]*width] for row in range(18)]
        yield request('start', label='shadow', width=width, limit_q=q, rows=quiet)
        ticket = [(0, 2)]
        yield request('offer', ticket='live', worker='rollout', blocks=[[0, ticket]])
        yield request('take', ticket='live', worker='rollout')
        for slot in range(1, width):
            mantissa = -4 if slot in (width - 2, width - 1) else 2
            fragments = [[1, [[slot,mantissa//2]]], [1, [[slot,mantissa//2]]]]
            if profile == 'repacked':
                fragments = [[0, [[slot,mantissa//2]]], [5,[[0,111],[0,-111]]]]
            yield request('offer', ticket=f'o{slot}', worker=f'w{slot%6}', blocks=fragments)
        rows = []
        for r in range(18):
            vals = [1, *(rng.randrange(-1,2) for _ in range(16)), 1, 1]
            if r < 6:
                vals = [0]*width
                vals[1 + (index + r) % 7] = 2
            elif r < 8:
                vals = [0]*width
                vals[0] = vals[17] = vals[18] = 1
            rows.append([f'w.{r}',vals])
        if profile == 'repacked':
            rows.reverse()
        yield request('refresh', rows=rows)
        yield request('predict')
        yield request('take', ticket='o17', worker='w5')
        yield request('take', ticket='o1', worker='w1')
        yield request('end')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--profile', choices=['rotate','repacked'], default='rotate')
    p.add_argument('--windows', type=int, default=24)
    cfg = p.parse_args()
    if not 1 <= cfg.windows <= 2000:
        p.error('windows must be between 1 and 2000')
    for row in capture(cfg.profile, cfg.windows):
        print(json.dumps(row, separators=(',',':')))


if __name__ == '__main__':
    main()
