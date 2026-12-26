import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/skin_weight_validation.py'
SAMPLE = ROOT / 'assets/sleeve.json'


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


def test_sum_and_repeat_across_sets():
    report = invoke(SAMPLE)
    first, second = report['vertices']
    assert first['total'] == 255 and first['active'] == 5 and first['issues'] == []
    assert second['total'] == 254 and second['duplicate_joints'] == [1]
    assert second['invalid_slots'] == ['JOINTS_1[1]']
    assert set(second['issues']) == {'sum', 'joint_range', 'duplicate_joint'}
    assert report['affected_vertices'] == [1]


def test_floating_point_tolerance_and_range():
    a, b, c = invoke(ROOT / 'assets/cuff.json')['vertices']
    assert a['issues'] == []
    assert set(b['issues']) == {'sum', 'zero_total'}
    assert c['issues'] == ['weight_range']


def test_float_tolerance_includes_both_endpoints(tmp_path):
    path = tmp_path / 'boundary.json'
    path.write_text(json.dumps({
        'weightEncoding': 'FLOAT', 'joints': [10, 20],
        'vertices': [{'JOINTS_0': [0, 1, 0, 0], 'WEIGHTS_0': [0.1, w, 0, 0]}
                     for w in [0.89999, 0.90001, 0.899989, 0.900011]],
    }))
    report = invoke(path)
    assert report['affected_vertices'] == [2, 3]
    assert [row['issues'] for row in report['vertices']] == [[], [], ['sum'], ['sum']]


def test_unsigned_short_uses_raw_integer_total(tmp_path):
    def edit(d):
        d['weightEncoding'] = 'UNORM16'
        for vertex in d['vertices']:
            for i in range(2):
                key = f'WEIGHTS_{i}'
                vertex[key] = [w * 257 for w in vertex[key]]
    report = revised(tmp_path, edit, error=False)
    assert report['vertices'][0]['total'] == 65535
    assert report['affected_vertices'] == [1]


def test_zero_weight_does_not_make_a_bad_index_invisible(tmp_path):
    result = revised(tmp_path, lambda d: d['vertices'][0]['JOINTS_1'].__setitem__(3, 7), error=False)
    assert result['vertices'][0]['issues'] == ['joint_range']


@pytest.mark.parametrize('edit', [lambda d: d.update(joints=[2, 2]), lambda d: d.update(weightEncoding='BYTE'),
                                  lambda d: d['vertices'][0].pop('WEIGHTS_0'),
                                  lambda d: d['vertices'][0].update(JOINTS_0=[0, 1, 2]),
                                  lambda d: d['vertices'][0].update(WEIGHTS_1=[255, False, 0, 0]),
                                  lambda d: d['vertices'][1].update(WEIGHTS_1=[256, 0, 0, 0])])
def test_reject_incomplete_or_undecodable_sets(tmp_path, edit):
    revised(tmp_path, edit)
