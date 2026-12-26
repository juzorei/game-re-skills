import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/sprite_atlas_bounds.py'
SAMPLE = ROOT / 'assets/ui.json'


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


def test_rotated_trim_touch_and_intersection():
    report = invoke(SAMPLE)
    assert report['frames']['needle']['issues'] == []
    assert report['frames']['tab']['issues'] == ['outside_atlas', 'outside_source']
    assert report['overlaps'] == [{'frames': ['dial', 'glow'], 'area': 4, 'identical': False}]


def test_identical_rectangles_are_separate_evidence():
    report = invoke(ROOT / 'assets/aliases.json')
    assert report['overlaps'] == [{'frames': ['hold', 'idle'], 'area': 64, 'identical': True}]


def test_bad_rotation_and_trim_claim(tmp_path):
    report = revised(tmp_path, lambda d: d['frames']['needle'].update(rotated=False, trimmed=False), error=False)
    assert report['frames']['needle']['issues'] == ['size_mismatch', 'untrimmed_mismatch']


def test_negative_origin_is_an_observation(tmp_path):
    report = revised(tmp_path, lambda d: d['frames']['dial']['frame'].update(x=-1), error=False)
    assert 'outside_atlas' in report['frames']['dial']['issues']


@pytest.mark.parametrize('edit', [lambda d: d.update(frames=[]), lambda d: d['meta']['size'].update(h=0),
                                  lambda d: d['frames']['glow'].update(rotated=1),
                                  lambda d: d['frames']['tab']['frame'].update(w=False),
                                  lambda d: d['frames']['dial'].pop('sourceSize')])
def test_reject_unmeasurable_sheet(tmp_path, edit):
    revised(tmp_path, edit)
