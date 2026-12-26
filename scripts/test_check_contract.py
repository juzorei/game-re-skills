"""Exercise v1 handoffs between tools and the documented wire profiles."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/check_contract.py'
EXAMPLES = ROOT / 'contracts'


def run(path, *args, error=False):
    result = subprocess.run([sys.executable, '-I', '-B', SCRIPT, path, *args],
                            capture_output=True, timeout=10)
    if error:
        assert result.returncode == 2 and result.stdout == b''
        assert result.stderr and b'Traceback' not in result.stderr
        return
    assert result.returncode == 0 and not result.stderr, result.stderr
    return json.loads(result.stdout)


@pytest.mark.parametrize('kind', ['ranges', 'layout', 'timeline', 'graph', 'metrics', 'inventory', 'evidence'])
def test_versioned_example_and_native_payload(kind):
    path = EXAMPLES / f'{kind}.json'
    doc = json.loads(path.read_bytes())
    assert run(path) == {'schema': f're-{kind}/v1', 'valid': True}
    assert run(path, '--payload') == {k: v for k, v in doc.items() if k != 'schema'}


@pytest.mark.parametrize('kind,field,value', [
    ('ranges', 'size', True), ('ranges', 'size', 1),
    ('ranges', 'ranges', [{'name': 'A', 'start': 1, 'end': 1}]),
    ('layout', 'fields', [{'name': 'a', 'offset': 0, 'size': 0}]),
    ('layout', 'stride', 1), ('timeline', 'unit', 'minutes'),
    ('timeline', 'events', [{'time': 2, 'label': 'a'}, {'time': 1, 'label': 'b'}]),
    ('graph', 'nodes', ['hub', 'hub']), ('graph', 'nodes', ['nowhere']),
    ('metrics', 'metrics', [{'name': 'frame', 'unit': 'ms', 'value': True}]),
    ('metrics', 'metrics', [{'name': 'frame', 'unit': '', 'value': 1}]),
    ('inventory', 'artifacts', [{}]), ('evidence', 'sources', {}),
    ('timeline', 'schema', 're-timeline/v2'), ('layout', 'extra', 1),
])
def test_invalid_payload_yields_no_partial_output(tmp_path, kind, field, value):
    doc = json.loads((EXAMPLES / f'{kind}.json').read_bytes())
    doc[field] = value
    path = tmp_path / 'invalid.json'
    path.write_text(json.dumps(doc))
    run(path, '--payload', error=True)


@pytest.mark.parametrize('raw', ['{"schema":null,"schema":"re-graph/v1","nodes":[],"edges":[]}',
                                 '{"schema":[]}', '[]', 'NaN', '{"schema":"re-ranges/v1","size":1e999,"ranges":[]}'])
def test_invalid_json_or_schema(tmp_path, raw):
    path = tmp_path / 'invalid.json'
    path.write_text(raw)
    run(path, error=True)


@pytest.mark.parametrize('label', ['source', 'finding', 'skill'])
def test_evidence_rejects_nonprintable_labels(tmp_path, label):
    doc = json.loads((EXAMPLES / 'evidence.json').read_bytes())
    if label == 'source':
        doc['sources']['bad\u0000id'] = 'A readable source.'
        doc['findings'][0]['evidence'] = ['bad\u0000id']
    elif label == 'finding':
        doc['findings'][0]['id'] = 'hidden\nid'
    else:
        doc['skill'] = 'broken\tlabel'
    path = tmp_path / 'invalid-evidence.json'
    path.write_text(json.dumps(doc), encoding='utf-8')
    run(path, error=True)


@pytest.mark.parametrize('kind,consumer,key,want', [
    ('ranges', 'binary-structure-visualizer/scripts/binary_structure_visualizer.py', 'gap_bytes', 4),
    ('inventory', 'reproducible-build-diff/scripts/reproducible_build_diff.py', 'unchanged', ['data/map.bin']),
    ('evidence', 're-evidence-report/scripts/check_evidence.py', 'unresolved', ['layout']),
])
def test_handoff_runs_the_actual_consumer(tmp_path, kind, consumer, key, want):
    path = tmp_path / 'native.json'
    path.write_text(json.dumps(run(EXAMPLES / f'{kind}.json', '--payload')))
    inputs = [path, path] if kind == 'inventory' else [path]
    report = subprocess.check_output([sys.executable, '-I', '-B', ROOT / 'skills' / consumer, *inputs])
    assert json.loads(report)[key] == want
