import json
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/dds_mip_layout.py'
SAMPLE = ROOT / 'assets/planks.dds'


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


def changed(tmp_path, start, replacement, *, error=True, source=SAMPLE):
    raw = bytearray(source.read_bytes())
    raw[start:start + len(replacement)] = replacement
    path = tmp_path / 'copy.bin'
    path.write_bytes(raw)
    return invoke(path, error=error)


@pytest.mark.parametrize('size', [0, 12, 79, 127, -1])
def test_truncation(tmp_path, size):
    path = tmp_path / 'short.bin'
    path.write_bytes(SAMPLE.read_bytes()[:size])
    invoke(path, error=True)


def test_npot_and_sub_block_tail():
    result = invoke(SAMPLE)
    assert result['format'] == 'DXT1'
    assert [(r['width'], r['height'], r['offset'], r['length']) for r in result['levels']] == [
        (12, 8, 128, 48), (6, 4, 176, 16), (3, 2, 192, 8), (1, 1, 200, 8)]
    assert result['levels'][0]['row_bytes'] == 24
    assert result['trailing_bytes'] == 0


def test_array_order_and_dx10_header():
    report = invoke(ROOT / 'assets/badges.dds')
    assert report['format'] == 'BC3_UNORM'
    assert [(r['slice'], r['mip'], r['offset']) for r in report['levels']] == [
        (0, 0, 148), (0, 1, 164), (1, 0, 180), (1, 1, 196)]


@pytest.mark.parametrize('offset,value', [(0, 0), (4, 120), (12, 0), (28, 5), (76, 12),
                                          (80, 0), (84, 1), (112, 0x200)])
def test_reject_bad_header(tmp_path, offset, value):
    changed(tmp_path, offset, struct.pack('<I', value))


@pytest.mark.parametrize('offset,value', [(128, 28), (132, 4), (136, 4), (140, 0), (140, 99999)])
def test_unsupported_dx10_shape(tmp_path, offset, value):
    changed(tmp_path, offset, struct.pack('<I', value), source=ROOT / 'assets/badges.dds')


def test_disagreement_is_not_used_as_stride(tmp_path):
    report = changed(tmp_path, 20, struct.pack('<I', 47), error=False)
    assert report['linear_size_matches'] is False
    assert report['levels'][1]['offset'] == 176


def test_partial_chain_leaves_unassigned_bytes(tmp_path):
    report = changed(tmp_path, 28, struct.pack('<I', 2), error=False)
    assert report['trailing_bytes'] == 16
