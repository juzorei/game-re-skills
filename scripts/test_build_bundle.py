"""Verify the distribution from a small, independent Git checkout."""

import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

import pytest

import build_bundle as bundle


@pytest.fixture
def checkout(tmp_path):
    root = tmp_path / 'source'
    root.mkdir()
    files = {
        '.claude-plugin/marketplace.json': json.dumps({'metadata': {'version': '1.2.3'},
            'plugins': [{'name': 'game-re-skills', 'skills': ['./skills/demo']}]}),
        'skills/demo/SKILL.md': 'Example\n', 'skills/demo/assets/a.txt': 'fixture\n',
        'INSTALL': 'Instructions\n', 'LICENSE': 'License\n', 'SCOPE.md': 'Scope\n',
        'other.txt': 'not distributed', 'tools/helper.py': 'not distributed',
    }
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
    def git(*args):
        subprocess.run(['git', '-C', root, *args], check=True, capture_output=True)
    git('init', '-q')
    git('add', '.')
    git('-c', 'user.name=Test', '-c', 'user.email=test@example.org', 'commit', '-qm', 'fixture')
    (root / 'skills/demo/SKILL.md').write_bytes(b'not committed')
    (root / 'skills/demo/extra').touch()
    return root


def test_package_contains_only_committed_installation_files(checkout, tmp_path):
    dest = tmp_path / 'build'
    archive = bundle.build(checkout, dest)
    assert archive.name == 'game-re-skills-1.2.3.zip'
    with zipfile.ZipFile(archive) as z:
        assert z.read('skills/demo/SKILL.md') == b'Example\n'
        assert {p for p in z.namelist() if not p.endswith('/')} == {
            '.claude-plugin/marketplace.json', 'LICENSE', 'SCOPE.md', 'INSTALL',
            'skills/demo/SKILL.md', 'skills/demo/assets/a.txt',
        }
        assert len(z.comment) in (40, 64)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    assert (dest / 'SHA256SUMS').read_bytes() == f'{digest}  {archive.name}\n'.encode()
    with pytest.raises(FileExistsError):
        bundle.build(checkout, dest)


def test_same_commit_produces_identical_zip_across_time_zones(checkout, tmp_path, monkeypatch):
    monkeypatch.setenv('TZ', 'UTC0')
    utc = bundle.build(checkout, tmp_path / 'utc')
    monkeypatch.setenv('TZ', 'JST-9')
    local = bundle.build(checkout, tmp_path / 'local')
    assert local.read_bytes() == utc.read_bytes()
    assert (local.parent / 'SHA256SUMS').read_bytes() == (utc.parent / 'SHA256SUMS').read_bytes()


@pytest.mark.parametrize('problem', ['content', 'extra', 'missing', 'revision', 'directory'])
def test_archive_verifier_checks_every_blob_and_commit(checkout, tmp_path, problem):
    good = bundle.build(checkout, tmp_path / 'build')
    changed = tmp_path / 'other.zip'
    with zipfile.ZipFile(good) as original, zipfile.ZipFile(changed, 'w') as copy:
        copy.comment = b'wrong' if problem == 'revision' else original.comment
        for name in original.namelist():
            if name == 'INSTALL' and problem == 'missing':
                continue
            content = b'wrong' if problem == 'content' and name == 'LICENSE' else original.read(name)
            copy.writestr(name, content)
        if problem == 'directory':
            copy.writestr('INSTALL/', b'')
        if problem == 'extra':
            copy.writestr('tools/helper.py', b'not distributed')
    with pytest.raises(ValueError):
        bundle.verify(checkout, changed, bundle.revision(checkout))
