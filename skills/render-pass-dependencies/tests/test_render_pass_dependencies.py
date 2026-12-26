import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/render_pass_dependencies.py'
SAMPLE = ROOT / 'assets/lighting.json'


def invoke(path, *, error=False):
    result = subprocess.run(
        [sys.executable, '-I', '-B', '-S', SCRIPT, path],
        capture_output=True, timeout=10,
    )
    if error:
        assert result.returncode == 2
        assert result.stdout == b''
        assert result.stderr and b'Traceback' not in result.stderr
        return
    assert result.returncode == 0, result.stderr
    assert result.stderr == b''
    return json.loads(result.stdout)


def test_missing_file_and_directory(tmp_path):
    invoke(tmp_path / 'absent', error=True)
    invoke(tmp_path, error=True)


def revised(tmp_path, edit, *, error=True):
    data = json.loads(SAMPLE.read_bytes())
    edit(data)
    path = tmp_path / 'changed.json'
    path.write_text(json.dumps(data), encoding='utf-8')
    return invoke(path, error=error)


@pytest.mark.parametrize('raw', [b'[]', b'\xff', b'{"k":3,"k":4}', b'{"n":NaN}', b'[' * 1500])
def test_invalid_document(tmp_path, raw):
    path = tmp_path / 'invalid.json'
    path.write_bytes(raw)
    invoke(path, error=True)


def test_resource_edges_and_transitive_coverage():
    report = invoke(SAMPLE)
    edges = [(e['from'], e['to'], e['resource'], e['kind'], e['order']) for e in report['edges']]
    assert ('Geometry', 'Light', 'depth', 'RAW', 'ordered') in edges
    assert ('Light', 'Tone', 'hdr', 'RAW', 'unordered') in edges
    assert ('Geometry', 'Clear', 'depth', 'WAW', 'ordered') in edges
    assert ('Light', 'Clear', 'depth', 'WAR', 'ordered') in edges
    assert report['unresolved_reads'] == [{'pass': 'Tone', 'resource': 'lut'}]
    assert len(edges) == 4


def test_contradiction_not_sorted_away():
    report = invoke(ROOT / 'assets/post.json')
    assert report['edges'][0] == {'from': 'Read', 'to': 'Reset', 'resource': 'color',
                                  'kind': 'WAR', 'order': 'reversed'}
    assert report['unresolved_reads'] == []


def test_read_modify_write_has_no_self_edge(tmp_path):
    report = revised(tmp_path, lambda d: d['passes'][1].update(writes=['depth', 'hdr']), error=False)
    assert all(e['from'] != e['to'] for e in report['edges'])
    assert any(e['from'] == 'Light' and e['kind'] == 'WAW' for e in report['edges'])


def test_all_readers_since_last_write_are_retained(tmp_path):
    report = revised(tmp_path, lambda d: d['passes'][2]['reads'].append('depth'), error=False)
    assert {e['from'] for e in report['edges'] if e['kind'] == 'WAR'} == {'Light', 'Tone'}


@pytest.mark.parametrize('edit', [lambda d: d['passes'][0].update(after=['Clear']),
                                  lambda d: d['passes'][1].update(after=['missing']),
                                  lambda d: d['passes'][1].update(name='Clear'),
                                  lambda d: d['passes'][2].update(reads=['hdr', 'hdr']),
                                  lambda d: d['passes'][3].update(writes=['']), lambda d: d.update(imports='sky')])
def test_malformed_or_cyclic_declarations(tmp_path, edit):
    revised(tmp_path, edit)
