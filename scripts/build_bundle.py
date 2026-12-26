"""Build and verify the installable skill ZIP from the current Git commit."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = '.claude-plugin/marketplace.json'
INCLUDE = ('skills', MANIFEST, 'LICENSE', 'SCOPE.md', 'INSTALL')


def git(root, *args):
    # Git writes local time into ZIP headers, so the same commit needs a fixed zone.
    return subprocess.check_output(['git', '-C', root, *args], env={**os.environ, 'TZ': 'UTC0'})


def revision(root):
    return git(root, 'rev-parse', '--verify', 'HEAD^{commit}').decode('ascii').strip()


def verify(root, archive, sha):
    """Check the ZIP against the Git tree, not the possibly modified working copy."""
    tree = {}
    for entry in git(root, 'ls-tree', '-rz', sha, '--', *INCLUDE).decode('utf-8').split('\0'):
        if not entry:
            continue
        metadata, name = entry.split('\t', 1)
        mode, kind, oid = metadata.split()
        if kind != 'blob' or mode not in ('100644', '100755'):
            raise ValueError(f'not a regular file: {name}')
        tree[name] = oid
    if not set(INCLUDE[1:]) <= tree.keys():
        raise ValueError('missing installation files')
    with zipfile.ZipFile(archive) as z:
        if z.comment != sha.encode('ascii'):
            raise ValueError('wrong archive revision')
        directories = {parent.as_posix() + '/' for name in tree for parent in Path(name).parents if parent != Path('.')}
        members = z.namelist()
        if len(set(members)) != len(members) or any(p.endswith('/') and p not in directories for p in members):
            raise ValueError('unexpected directory or duplicate archive entry')
        if sorted(p for p in members if not p.endswith('/')) != sorted(tree):
            raise ValueError('archive file list differs from Git')
        for name, oid in tree.items():
            data = z.read(name)
            # Git object IDs include the object type, decimal size and a NUL byte.
            digest = hashlib.new('sha1' if len(oid) == 40 else 'sha256')
            digest.update(f'blob {len(data)}\0'.encode('ascii'))
            digest.update(data)
            if digest.hexdigest() != oid:
                raise ValueError(f'archive content differs from Git: {name}')
        manifest = json.loads(z.read(MANIFEST))
        plugin, = [p for p in manifest['plugins'] if p['name'] == 'game-re-skills']
        folders = ['./' + p.removesuffix('/SKILL.md') for p in tree if p.endswith('/SKILL.md')]
        if not folders or sorted(plugin['skills']) != sorted(folders):
            raise ValueError('installed skills differ from marketplace')
        version = manifest['metadata']['version']
        if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
            raise ValueError('invalid skills version')
        return version


def build(root, destination):
    sha = revision(root)
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        archive = Path(tmp) / 'bundle.zip'
        git(root, '-c', 'core.autocrlf=false', 'archive', '--format=zip', '-o', archive.resolve(), sha, '--', *INCLUDE)
        version = verify(root, archive, sha)
        result = destination / f'game-re-skills-{version}.zip'
        checksums = destination / 'SHA256SUMS'
        if result.exists() or checksums.exists():
            raise FileExistsError('use a fresh output directory')
        data = archive.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        with result.open('xb') as f:
            f.write(data)
        with checksums.open('x', encoding='ascii', newline='\n') as f:
            f.write(f'{digest}  {result.name}\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='fresh output directory for the ZIP and SHA256SUMS')
    print(build(ROOT, parser.parse_args().destination))
