import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/gpu_timestamp_intervals.py'
SAMPLE = ROOT / 'assets/wrap.json'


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


def test_wrap_scale_and_availability():
    rows = invoke(SAMPLE)['intervals']
    assert rows[0]['residue_ticks'] == 16 and rows[0]['elapsed_ns'] == '40'
    assert rows[0]['status'] == 'unique' and rows[0]['crossed_zero'] is True
    assert rows[1]['elapsed_ns'] == '500' and rows[1]['crossed_zero'] is False
    assert rows[2]['status'] == 'unavailable' and rows[2]['elapsed_ns'] is None


def test_no_bound_is_not_evidence_of_no_wrap():
    row = invoke(ROOT / 'assets/uncertain.json')['intervals'][0]
    assert row['residue_ticks'] == 10 and row['status'] == 'ambiguous'
    assert row['elapsed_ns'] is None and row['candidate_count'] is None


def test_inclusive_bound_can_exclude_or_admit_multiple_candidates(tmp_path):
    report = revised(tmp_path, lambda d: d.update(maxElapsedTicks=2**36 + 16), error=False)
    assert report['intervals'][0]['candidate_count'] == 2
    assert report['intervals'][0]['status'] == 'ambiguous'
    assert report['intervals'][1]['status'] == 'unique'
    report = revised(tmp_path, lambda d: d.update(maxElapsedTicks=16), error=False)
    assert report['intervals'][0]['status'] == 'unique'
    assert report['intervals'][1]['status'] == 'inconsistent'
    assert report['intervals'][1]['elapsed_ns'] is None


def test_full_width_keeps_precision(tmp_path):
    def edit(d):
        d.update(timestampValidBits=64, timestampPeriod=0.125)
        d['intervals'][0]['begin']['value'] = 2**64 - 1
    row = revised(tmp_path, edit, error=False)['intervals'][0]
    assert row['residue_ticks'] == 11 and row['elapsed_ns'] == '1.375'


@pytest.mark.parametrize('edit', [lambda d: d.update(timestampValidBits=0), lambda d: d.update(timestampValidBits=65),
                                  lambda d: d.update(timestampPeriod=0), lambda d: d.update(timestampPeriod=True),
                                  lambda d: d['intervals'][0]['begin'].update(value=2**36),
                                  lambda d: d['intervals'][0]['begin'].update(available=1),
                                  lambda d: d.update(maxElapsedTicks=-1), lambda d: d['intervals'][0].update(label='Copy')])
def test_invalid_clock_or_query(tmp_path, edit):
    revised(tmp_path, edit)
