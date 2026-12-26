"""Validate a local v1 interchange document or print just its checked payload."""

import argparse
import json
import math
import re
import runpy
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"
LIMIT = 2 << 20


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate field")
    return data


def finite(token):
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("expected finite numbers")
    return value


def exact(row, *keys):
    if not isinstance(row, dict) or row.keys() != set(keys):
        raise ValueError(f"expected exactly {', '.join(keys)}")


def sequence(rows):
    if not isinstance(rows, list) or len(rows) > 10_000:
        raise ValueError("expected a list of at most 10000 items")
    return rows


def text(value):
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError("expected a printable label")
    return value


def uint(value):
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError("expected a nonnegative 63-bit integer")
    return value


def spans(data, layout):
    size, rows, left, right = (('stride', 'fields', 'offset', 'size') if layout else
                               ('size', 'ranges', 'start', 'end'))
    exact(data, size, rows)
    bound = uint(data[size])
    if layout and not bound:
        raise ValueError("stride must be positive")
    names = set()
    for row in sequence(data[rows]):
        exact(row, 'name', left, right)
        name = text(row['name'])
        if not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_-]{0,47}', name) or name in names:
            raise ValueError("expected unique ASCII identifiers")
        names.add(name)
        start = uint(row[left])
        end = uint(row[right]) + (start if layout else 0)
        if not start < end <= bound:
            raise ValueError("empty or out-of-bounds span")


def graph(data):
    exact(data, 'nodes', 'edges')
    nodes = {text(node) for node in sequence(data['nodes'])}
    if len(nodes) != len(data['nodes']):
        raise ValueError("duplicate node")
    for edge in sequence(data['edges']):
        exact(edge, 'from', 'to', 'kind')
        text(edge['kind'])
        if text(edge['from']) not in nodes or text(edge['to']) not in nodes:
            raise ValueError("missing endpoint")


def timeline(data):
    exact(data, 'unit', 'events')
    if data['unit'] not in ('tick', 'ns', 'us', 'ms', 's'):
        raise ValueError("unknown time unit")
    previous = 0
    for event in sequence(data['events']):
        exact(event, 'time', 'label')
        text(event['label'])
        if uint(event['time']) < previous:
            raise ValueError("times must be nondecreasing")
        previous = event['time']


def metrics(data):
    exact(data, 'metrics')
    names = set()
    for row in sequence(data['metrics']):
        exact(row, 'name', 'unit', 'value')
        text(row['unit'])
        if text(row['name']) in names or type(row['value']) not in (int, float):
            raise ValueError("expected unique metric names and numeric values")
        names.add(row['name'])


def check(path):
    if not path.is_file():
        raise ValueError("expected a regular file")
    with path.open('rb') as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("expected at most 2 MiB")
    data = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique,
                      parse_float=finite, parse_constant=finite)
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    schema = data.pop('schema', None)
    match schema:
        case 're-ranges/v1' | 're-layout/v1':
            spans(data, schema == 're-layout/v1')
        case 're-graph/v1':
            graph(data)
        case 're-timeline/v1':
            timeline(data)
        case 're-metrics/v1':
            metrics(data)
        case 're-evidence/v1':
            tool = SKILLS / 're-evidence-report/scripts/check_evidence.py'
            runpy.run_path(str(tool))['audit'](data)
            text(data['skill'])
            for source in data['sources']:
                text(source)
            for finding in data['findings']:
                text(finding['id'])
        case 're-inventory/v1':
            tool = SKILLS / 'reproducible-build-diff/scripts/reproducible_build_diff.py'
            runpy.run_path(str(tool))['validate_inventory'](data, {})
        case _:
            raise ValueError("unknown or missing schema")
    return schema, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--payload', action='store_true', help='remove the schema field after validation')
    args = parser.parse_args()
    try:
        schema, data = check(args.file)
        print(json.dumps(data if args.payload else {'schema': schema, 'valid': True}, allow_nan=False))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
