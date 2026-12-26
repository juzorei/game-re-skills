import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/texture_color_space.py'
SAMPLE = ROOT / 'assets/views.json'
DOCUMENT = ROOT / 'assets/coat.gltf'


def invoke(path, *, error=False):
    result = subprocess.run(
        [sys.executable, '-I', '-B', '-S', SCRIPT, DOCUMENT, path],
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


def test_mixed_image_roles_and_unknown_slot():
    report = invoke(SAMPLE)
    assert report['mixed_images'] == [0]
    rows = {r['slot']: r for r in report['uses']}
    assert rows['baseColorTexture']['status'] == 'consistent'
    assert rows['metallicRoughnessTexture']['status'] == 'unexpected_decode'
    assert rows['normalTexture']['status'] == 'consistent'
    assert rows['emissiveTexture']['status'] == 'unknown'
    assert rows['emissiveTexture']['decode_count'] is None


def test_manual_decode_is_counted_once():
    uses = {u['slot']: u for u in invoke(ROOT / 'assets/review.json')['uses']}
    assert uses['baseColorTexture']['status'] == 'double_decode'
    assert uses['emissiveTexture']['status'] == 'consistent'
    assert uses['metallicRoughnessTexture']['status'] == 'consistent'


def test_unorm_alone_cannot_decode_color(tmp_path):
    report = revised(tmp_path, lambda d: d['views'][0].update(format='VK_FORMAT_R8G8B8A8_UNORM'), error=False)
    assert report['uses'][0]['status'] == 'missing_decode'


@pytest.mark.parametrize('edit', [lambda d: d.update(document='other.gltf'),
                                  lambda d: d['views'].append(d['views'][0]),
                                  lambda d: d['views'][0].update(texture=2),
                                  lambda d: d['views'][0].update(format='invalid'),
                                  lambda d: d['views'][0].update(material=False),
                                  lambda d: d['views'][0].update(manualDecode=1)])
def test_reject_unmatched_or_ambiguous_view(tmp_path, edit):
    revised(tmp_path, edit)


@pytest.mark.parametrize('edit', [lambda d: d['asset'].update(version='1.0'),
                                  lambda d: d['textures'][0].update(source=4),
                                  lambda d: d.update(extensionsUsed=['KHR_texture_basisu']),
                                  lambda d: d['materials'][0]['normalTexture'].update(index=-1)])
def test_invalid_document_is_not_silently_mapped(tmp_path, edit, monkeypatch):
    data = json.loads(DOCUMENT.read_bytes())
    edit(data)
    path = tmp_path / DOCUMENT.name
    path.write_text(json.dumps(data), encoding='utf-8')
    monkeypatch.setitem(globals(), 'DOCUMENT', path)
    invoke(SAMPLE, error=True)
