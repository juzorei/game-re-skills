"""Audit one packed sprite sheet and its independent trim rectangles."""

import json
import math
import sys
from itertools import combinations
from pathlib import Path


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('duplicate JSON field')
    return result


def number(token):
    value = float(token)
    if not math.isfinite(value):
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


def text(value, field):
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > 128:
        raise ValueError(f'{field}: expected a printable label of 1 to 128 characters')
    return value


def flag(value, field):
    if type(value) is not bool:
        raise ValueError(f'{field}: expected a boolean')
    return value


def dimensions(row, field):
    w, h = row['w'], row['h']
    if not all(type(n) is int and 0 < n < 2**31 for n in (w, h)):
        raise ValueError(f'{field}: expected positive 31-bit sizes')
    return w, h


def rectangle(row, field):
    exact(row, 'x', 'y', 'w', 'h')
    x, y = row['x'], row['y']
    if not all(type(n) is int and -(2**31) <= n < 2**31 for n in (x, y)):
        raise ValueError(f'{field}: expected signed 32-bit origins')
    w, h = dimensions(row, field)
    return x, y, x + w, y + h


def inside(rect, size):
    x, y, right, bottom = rect
    return x >= 0 and y >= 0 and right <= size[0] and bottom <= size[1]


def audit(data):
    exact(data, 'meta', 'frames')
    exact(data['meta'], 'size')
    exact(data['meta']['size'], 'w', 'h')
    sheet = dimensions(data['meta']['size'], 'meta.size')
    frames = data['frames']
    if not isinstance(frames, dict) or not 1 <= len(frames) <= 256:
        raise ValueError('expected 1 to 256 named frames')
    report = {}
    for name, row in frames.items():
        text(name, 'frame name')
        exact(row, 'frame', 'rotated', 'trimmed', 'spriteSourceSize', 'sourceSize')
        rotated = flag(row['rotated'], 'rotated')
        trimmed = flag(row['trimmed'], 'trimmed')
        packed = rectangle(row['frame'], 'frame')
        trim = rectangle(row['spriteSourceSize'], 'spriteSourceSize')
        exact(row['sourceSize'], 'w', 'h')
        source = dimensions(row['sourceSize'], 'sourceSize')
        extent = (packed[2] - packed[0], packed[3] - packed[1])
        issues = []
        if not inside(packed, sheet):
            issues.append('outside_atlas')
        if not inside(trim, source):
            issues.append('outside_source')
        if (extent[::-1] if rotated else extent) != (trim[2] - trim[0], trim[3] - trim[1]):
            issues.append('size_mismatch')
        if not trimmed and trim != (0, 0, *source):
            issues.append('untrimmed_mismatch')
        report[name] = {'packed_xyxy': packed, 'trim_xyxy': trim, 'issues': issues}

    overlaps = []
    for left, right in combinations(sorted(report), 2):
        a, b = report[left]['packed_xyxy'], report[right]['packed_xyxy']
        dx = min(a[2], b[2]) - max(a[0], b[0])
        dy = min(a[3], b[3]) - max(a[1], b[1])
        if dx > 0 and dy > 0:
            overlaps.append({'frames': [left, right], 'area': dx * dy, 'identical': a == b})
    return {'sheet_wh': sheet, 'frames': report, 'overlaps': overlaps}


def main():
    try:
        if len(sys.argv) != 2:
            raise ValueError('usage: sprite_atlas_bounds.py FILE.json')
        path = Path(sys.argv[1])
        output = json.dumps(audit(load(path)), allow_nan=False)
    except (OSError, ValueError, RecursionError, ArithmeticError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == '__main__':
    sys.exit(main())
