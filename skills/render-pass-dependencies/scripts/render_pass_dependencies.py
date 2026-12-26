"""Compare resource hazards in pass order with explicit predecessor reachability."""

import json
import math
import sys
from graphlib import TopologicalSorter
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


def text(value, field):
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > 128:
        raise ValueError(f'{field}: expected a printable label of 1 to 128 characters')
    return value


def labels(values, field, limit):
    result = [text(v, field) for v in items(values, field, limit)]
    if len(result) != len(set(result)):
        raise ValueError(f'duplicate {field} label')
    return result


def predecessors(passes):
    graph = {}
    for row in passes:
        exact(row, 'name', 'reads', 'writes', 'after')
        name = text(row['name'], 'pass name')
        if name in graph:
            raise ValueError(f'duplicate pass {name}')
        graph[name] = labels(row['after'], 'after', 512)
        for field in ('reads', 'writes'):
            labels(row[field], field, 128)
    for name, deps in graph.items():
        if not set(deps) <= graph.keys():
            raise ValueError(f'{name}: unknown predecessor')
    closure = {}
    for name in TopologicalSorter(graph).static_order():
        prior = set(graph[name])
        for dep in graph[name]:
            prior.update(closure[dep])
        closure[name] = prior
    return closure


def audit(data):
    exact(data, 'imports', 'passes')
    external = set(labels(data['imports'], 'imports', 4096))
    passes = items(data['passes'], 'passes', 512, 1)
    before = predecessors(passes)
    writers, readers = {}, {}
    edges, unresolved = [], []

    def edge(src, dst, resource, kind):
        order = 'unordered'
        if src in before[dst]:
            order = 'ordered'
        elif dst in before[src]:
            order = 'reversed'
        edges.append({'from': src, 'to': dst, 'resource': resource, 'kind': kind, 'order': order})

    # Preserve supplied observation order even when the declared DAG disagrees.
    for row in passes:
        name = row['name']
        for key in row['reads']:
            if key in writers:
                edge(writers[key], name, key, 'RAW')
            elif key not in external:
                unresolved.append({'pass': name, 'resource': key})
            readers.setdefault(key, []).append(name)
        for key in row['writes']:
            if key in writers:
                edge(writers[key], name, key, 'WAW')
            for prior in readers.pop(key, []):
                if prior != name:
                    edge(prior, name, key, 'WAR')
            writers[key] = name
    return {'edges': edges, 'unresolved_reads': unresolved}


def main():
    try:
        if len(sys.argv) != 2:
            raise ValueError('usage: render_pass_dependencies.py FILE.json')
        path = Path(sys.argv[1])
        output = json.dumps(audit(load(path)), allow_nan=False)
    except (OSError, ValueError, RecursionError, ArithmeticError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == '__main__':
    sys.exit(main())
