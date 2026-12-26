"""Bound modular GPU timestamp differences for a single exported Vulkan queue."""

import json
import sys
from decimal import Decimal, localcontext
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


def text(value, field):
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > 128:
        raise ValueError(f'{field}: expected a printable label of 1 to 128 characters')
    return value


def flag(value, field):
    if type(value) is not bool:
        raise ValueError(f'{field}: expected a boolean')
    return value


def endpoint(row, modulus):
    exact(row, 'value', 'available')
    if not flag(row['available'], 'available'):
        if row['value'] is not None:
            raise ValueError('replace unavailable values with null')
        return None
    return uint(row['value'], 'timestamp', modulus - 1)


def measure(row, modulus, bound, period):
    begin = endpoint(row['begin'], modulus)
    end = endpoint(row['end'], modulus)
    result = {'label': row['label'], 'status': 'unavailable', 'residue_ticks': None,
              'candidate_count': None, 'elapsed_ns': None, 'crossed_zero': None}
    if begin is None or end is None:
        return result
    delta = (end - begin) % modulus
    result['residue_ticks'] = delta
    count = None if bound is None else (0 if delta > bound else 1 + (bound - delta) // modulus)
    result['candidate_count'] = count
    if count == 1:
        # Preserve the supplied decimal period even at 64-bit tick counts.
        with localcontext() as context:
            context.prec = 48
            duration = format((period * delta).normalize(), 'f')
        result.update(status='unique', elapsed_ns=duration, crossed_zero=end < begin)
    else:
        result['status'] = 'inconsistent' if count == 0 else 'ambiguous'
    return result


def audit(data):
    exact(data, 'queue', 'timestampValidBits', 'timestampPeriod', 'maxElapsedTicks', 'intervals')
    queue = text(data['queue'], 'queue')
    bits = uint(data['timestampValidBits'], 'timestampValidBits', 64)
    if bits < 36:
        raise ValueError('expected a supported Vulkan counter with 36 to 64 valid bits')
    raw_period = data['timestampPeriod']
    if type(raw_period) not in (int, Decimal):
        raise ValueError('timestampPeriod must be numeric')
    period = Decimal(raw_period)
    if not Decimal('1e-12') <= period <= Decimal('1e12') or len(period.as_tuple().digits) > 24:
        raise ValueError('period outside profile range or precision')
    bound = data['maxElapsedTicks']
    if bound is not None:
        uint(bound, 'maxElapsedTicks', 2**64 - 1)
    labels, rows = set(), []
    for row in items(data['intervals'], 'intervals', 8192, 1):
        exact(row, 'label', 'begin', 'end')
        label = text(row['label'], 'label')
        if label in labels:
            raise ValueError(f'duplicate interval {label}')
        labels.add(label)
        rows.append(measure(row, 1 << bits, bound, period))
    return {'queue': queue, 'modulus': 1 << bits, 'intervals': rows}


def main():
    try:
        if len(sys.argv) != 2:
            raise ValueError('usage: gpu_timestamp_intervals.py FILE.json')
        path = Path(sys.argv[1])
        output = json.dumps(audit(load(path)), allow_nan=False)
    except (OSError, ValueError, RecursionError, ArithmeticError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == '__main__':
    sys.exit(main())
