import json
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/ktx2_level_index.py'
SAMPLE = ROOT / 'assets/tiles.ktx2'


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


def test_logical_order_reverses_storage_order():
    report = invoke(SAMPLE)
    assert report['levelCount'] == 3
    assert [(r['byteOffset'], r['byteLength'], r['uncompressedByteLength']) for r in report['levels']] == [
        (256, 32, 32), (248, 8, 8), (244, 4, 4)]
    assert report['physical_order'] == [2, 1, 0]


def test_zlib_is_indexed_not_decoded(tmp_path):
    path = ROOT / 'assets/packed.ktx2'
    report = invoke(path)
    assert report['supercompressionScheme'] == 3
    assert report['levels'][0]['byteLength'] == path.stat().st_size - 196
    assert report['levels'][0]['uncompressedByteLength'] == 16
    assert changed(tmp_path, 196, b'bad', source=path, error=False) == report


def test_zero_count_still_has_one_index_record(tmp_path):
    report = changed(tmp_path, 40, bytes(4), source=ROOT / 'assets/packed.ktx2', error=False)
    assert report['levelCount'] == 0 and len(report['levels']) == 1


@pytest.mark.parametrize('offset,value', [(0, 0), (12, 0), (16, 2), (20, 0), (28, 1), (32, 4),
                                          (36, 6), (40, 4), (44, 1), (48, 80), (52, 4),
                                          (56, 244), (64, 4), (152, 88)])
def test_unsupported_shape_or_metadata(tmp_path, offset, value):
    changed(tmp_path, offset, struct.pack('<I', value))


@pytest.mark.parametrize('offset,value', [(80, 2**50 + 256), (88, 28), (96, 0), (104, 256),
                                          (128, 245), (128, 152), (136, 0)])
def test_reject_bad_index(tmp_path, offset, value):
    changed(tmp_path, offset, struct.pack('<Q', value))
