"""Check paired glTF joint and weight lanes in a decoded primitive export."""

import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('duplicate JSON field')
    return result


def number(token):
    value = Decimal(token)
    if not value.is_finite():
        raise ValueError('expected finite numbers')
    return value


def load(path):
    if not path.is_file():
        raise ValueError('expected a regular file')
    with path.open('rb') as stream:
        raw = stream.read(2_097_153)
    if len(raw) > 2_097_152:
        raise ValueError('input exceeds 2 MiB')
    return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique,
                      parse_float=number, parse_constant=number)


def exact(row, *fields):
    if not isinstance(row, dict) or row.keys() != set(fields):
        raise ValueError(f"expected exactly {', '.join(fields)}")


def items(rows, field, limit, minimum=0):
    if not isinstance(rows, list) or not minimum <= len(rows) <= limit:
        raise ValueError(f'{field}: expected a list of {minimum} to {limit} items')
    return rows


def uint(value, field, maximum=2**32 - 1):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f'{field}: expected integer from 0 to {maximum}')
    return value


TOTALS = {'UNORM8': 255, 'UNORM16': 65535, 'FLOAT': 1.0}


def inspect(row, sets, encoding, palette_size, index):
    target = TOTALS[encoding]
    weights, invalid, active = [], [], []
    for n in range(sets):
        joint_field, weight_field = f'JOINTS_{n}', f'WEIGHTS_{n}'
        joints = items(row[joint_field], joint_field, 4, 4)
        values = items(row[weight_field], weight_field, 4, 4)
        for lane, (joint, weight) in enumerate(zip(joints, values)):
            uint(joint, joint_field, 65535)
            if encoding == 'FLOAT':
                if type(weight) not in (Decimal, int) or abs(weight) > Decimal('3.40282347e38'):
                    raise ValueError(f'vertex {index}: expected finite float32-range weights')
            else:
                uint(weight, weight_field, target)
            if joint >= palette_size:
                invalid.append(f'{joint_field}[{lane}]')
            if weight > 0:
                active.append(joint)
            weights.append(weight)

    repeated = sorted(j for j, amount in Counter(active).items() if amount > 1)
    total = sum(weights)
    issues = []
    if invalid:
        issues.append('joint_range')
    if repeated:
        issues.append('duplicate_joint')
    if any(not 0 <= w <= target for w in weights):
        issues.append('weight_range')
    if not any(weights):
        issues.append('zero_total')
    if encoding == 'FLOAT':
        # Compare the exported decimal weights before rounding the display value.
        if abs(total - 1) > Decimal('1e-5'):
            issues.append('sum')
        total = float(total)
    elif total != target:
        issues.append('sum')
    return {'vertex': index, 'total': total, 'active': len(active), 'issues': issues,
            'duplicate_joints': repeated, 'invalid_slots': invalid}


def audit(data):
    exact(data, 'joints', 'vertices', 'weightEncoding')
    joints = items(data['joints'], 'joints', 65536, 1)
    if len({uint(j, 'joint node') for j in joints}) != len(joints):
        raise ValueError('duplicate skin joint node')
    encoding = data['weightEncoding']
    if not isinstance(encoding, str) or encoding not in TOTALS:
        raise ValueError('expected UNORM8, UNORM16 or FLOAT')
    vertices = items(data['vertices'], 'vertices', 10000, 1)
    if not isinstance(vertices[0], dict) or not 2 <= len(vertices[0]) <= 16:
        raise ValueError('expected 1 to 8 paired sets')
    sets = len(vertices[0]) // 2
    fields = [f'{kind}_{i}' for i in range(sets) for kind in ('JOINTS', 'WEIGHTS')]
    results = []
    for i, row in enumerate(vertices):
        exact(row, *fields)
        results.append(inspect(row, sets, encoding, len(joints), i))
    return {'sets': sets, 'target_total': TOTALS[encoding], 'vertices': results,
            'affected_vertices': [r['vertex'] for r in results if r['issues']]}


def main():
    try:
        if len(sys.argv) != 2:
            raise ValueError('usage: skin_weight_validation.py FILE.json')
        path = Path(sys.argv[1])
        output = json.dumps(audit(load(path)), allow_nan=False)
    except (OSError, ValueError, RecursionError, ArithmeticError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == '__main__':
    sys.exit(main())
