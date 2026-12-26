"""Check nearest mapped ancestors across two exported rig hierarchies."""

import json
import math
import sys
from collections import Counter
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


def hierarchy(rows, role):
    parents, names = {}, Counter()
    for row in items(rows, role, 2048, 1):
        exact(row, 'id', 'name', 'parent')
        node = uint(row['id'], 'id')
        if node in parents:
            raise ValueError(f'duplicate {role} node {node}')
        names[text(row['name'], 'name')] += 1
        parent = row['parent']
        parents[node] = None if parent is None else uint(parent, 'parent')
    checked = set()
    for node in parents:
        branch = set()
        while node is not None and node not in checked:
            if node not in parents or node in branch:
                raise ValueError(f'{role}: missing parent or cycle at {node}')
            branch.add(node)
            node = parents[node]
        checked.update(branch)
    return parents, sorted(n for n, count in names.items() if count > 1)


def anchor(node, parents, mapped):
    skipped = []
    parent = parents[node]
    while parent is not None and parent not in mapped:
        skipped.append(parent)
        parent = parents[parent]
    return parent, skipped


def audit(data):
    exact(data, 'source', 'target', 'pairs')
    source, src_names = hierarchy(data['source'], 'source')
    target, dst_names = hierarchy(data['target'], 'target')
    mapping, used = {}, set()
    for pair in items(data['pairs'], 'pairs', 2048, 1):
        src, dst = (uint(i, 'node id') for i in items(pair, 'pair', 2, 2))
        if src not in source or dst not in target or src in mapping or dst in used:
            raise ValueError(f'unknown or reused endpoint in {src} -> {dst}')
        mapping[src] = dst
        used.add(dst)

    mismatches, bridges = [], []
    for src, dst in mapping.items():
        left, src_gap = anchor(src, source, mapping)
        right, dst_gap = anchor(dst, target, used)
        if mapping.get(left) != right:
            mismatches.append({'source': src, 'target': dst, 'source_anchor': left,
                               'expected_target_anchor': mapping.get(left), 'actual_target_anchor': right})
        if src_gap or dst_gap:
            bridges.append({'source': src, 'target': dst, 'source_skipped': src_gap, 'target_skipped': dst_gap})
    return {'mismatches': mismatches, 'bridges': bridges,
            'unmapped_source': sorted(source.keys() - mapping.keys()),
            'unused_target': sorted(target.keys() - used),
            'repeated_names': {'source': src_names, 'target': dst_names}}


def main():
    try:
        if len(sys.argv) != 2:
            raise ValueError('usage: skeleton_retarget_map.py FILE.json')
        path = Path(sys.argv[1])
        output = json.dumps(audit(load(path)), allow_nan=False)
    except (OSError, ValueError, RecursionError, ArithmeticError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == '__main__':
    sys.exit(main())
