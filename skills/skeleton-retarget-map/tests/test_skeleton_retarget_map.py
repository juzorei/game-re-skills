import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/skeleton_retarget_map.py'
SAMPLE = ROOT / 'assets/hands.json'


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


def test_wrong_branch_names_nearest_anchors():
    report = invoke(SAMPLE)
    assert report['mismatches'] == [{'source': 2, 'target': 15, 'source_anchor': 1,
                                    'expected_target_anchor': 11, 'actual_target_anchor': 14}]
    assert report['unmapped_source'] == [4]
    assert report['unused_target'] == [12, 13]


def test_intermediate_twist_does_not_break_ancestry():
    report = invoke(ROOT / 'assets/twist.json')
    assert report['mismatches'] == []
    assert report['bridges'] == [{'source': 2, 'target': 13, 'source_skipped': [], 'target_skipped': [12]}]


def test_names_need_not_be_unique(tmp_path):
    report = revised(tmp_path, lambda d: d['target'][3].update(name='hand_r'), error=False)
    assert report['repeated_names']['target'] == ['hand_r']
    assert report['mismatches'][0]['target'] == 15


def test_root_mapped_below_another_anchor(tmp_path):
    report = revised(tmp_path, lambda d: d.update(pairs=[[0, 11], [1, 10]]), error=False)
    assert report['mismatches'][0]['source_anchor'] is None
    assert report['mismatches'][0]['actual_target_anchor'] == 10


@pytest.mark.parametrize('edit', [lambda d: d['pairs'].append([4, 11]), lambda d: d['pairs'].append([2, 12]),
                                  lambda d: d['source'][0].update(parent=4), lambda d: d['target'][2].update(parent=9),
                                  lambda d: d['pairs'].append([5, 12]), lambda d: d['source'][1].update(id=False),
                                  lambda d: d['target'][1].update(id=10), lambda d: d['source'][4].update(parent=4)])
def test_ambiguous_map_or_invalid_hierarchy(tmp_path, edit):
    revised(tmp_path, edit)
