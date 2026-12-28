import json
import os
import struct
from decimal import Decimal
from fractions import Fraction
from pathlib import Path


def unique(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj or k != k.strip():
            raise ValueError('invalid key')
        obj[k] = v
    return obj


def reject(value):
    raise ValueError('nonfinite')


def parse(data):
    return json.loads(data, parse_int=Decimal, parse_float=Decimal,
                      parse_constant=reject, object_pairs_hook=unique)


def cost_minimum(cost):
    # Hungarian assignment on integer costs: 0 for valid edges, 1 otherwise.
    n = len(cost)
    u, v, p, prev = ([0] * (n + 1) for _ in range(4))
    for row in range(1, n + 1):
        p[0] = row
        col = 0
        slack = [n + 2] * (n + 1)
        seen = [False] * (n + 1)
        while p[col]:
            seen[col] = True
            i = p[col]
            for j in range(1, n + 1):
                if not seen[j]:
                    reduced = cost[i-1][j-1] - u[i] - v[j]
                    if reduced < slack[j]:
                        slack[j], prev[j] = reduced, col
            delta, nxt = min((slack[j], j) for j in range(1, n+1) if not seen[j])
            for j in range(n+1):
                if seen[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    slack[j] -= delta
            col = nxt
        while col:
            p[col] = p[prev[col]]
            col = prev[col]
    return -v[0]


def coordinate(value, size):
    if type(value) is not Decimal or not value.is_finite() or not 0 <= value <= size-1:
        raise ValueError('coordinate')
    if value.as_tuple().exponent < -64:
        raise ValueError('precision')
    return Fraction(value) if value else Fraction(0)


def field_ok(rows, truth, size):
    if type(rows) is not list or len(rows) != len(truth):
        return False
    costs = []
    for row in rows:
        if type(row) is not dict or row.keys() != {'x', 'y', 'kind'}:
            return False
        x, y = coordinate(row['x'], size[0]), coordinate(row['y'], size[1])
        costs.append([int(row['kind'] != ref['kind'] or
                          (x-Fraction(ref['x']))**2 + (y-Fraction(ref['y']))**2 > 64)
                      for ref in truth])
    return cost_minimum(costs) == 0


def evaluate(work):
    truth = parse(Path(__file__).with_name('gt.json').read_text())
    try:
        with (work/'answer.json').open('rb') as f:
            data = f.read(65537)
        if len(data) > 65536:
            return 0
        pred = parse(data.decode('utf-8'))
        if type(pred) is not dict or pred.keys() != truth.keys():
            return 0
        for key, targets in truth.items():
            with (work/'assets'/f'{key}.png').open('rb') as f:
                size = struct.unpack('>II', f.read(24)[16:24])
            if not field_ok(pred[key], targets, size):
                return 0
        return 1
    except (OSError, ValueError, ArithmeticError, RecursionError, struct.error):
        return 0


if __name__ == '__main__':
    logs = Path(os.getenv('VLE_LOG_DIR','/logs/verifier'))
    logs.mkdir(parents=True, exist_ok=True)
    reward = evaluate(Path(os.getenv('VLE_WORKSPACE_DIR','/workspace')))
    (logs/'reward.txt').write_text(f'{reward}\n')
    (logs/'report.json').write_text(json.dumps({'reward': reward})+'\n')
