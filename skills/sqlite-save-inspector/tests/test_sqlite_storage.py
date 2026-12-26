"""Check opt-in storage comparisons through the installed CLI."""

import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/sqlite_save_inspector.py'


def run(tmp_path, *args, error=False):
    files = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    result = subprocess.run([sys.executable, '-I', '-B', SCRIPT, *args], cwd=tmp_path,
                            capture_output=True, timeout=10)
    assert files == {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    if error:
        assert result.returncode == 2 and not result.stdout
        assert result.stderr and b'Traceback' not in result.stderr
        return
    assert result.returncode == 0 and not result.stderr, result.stderr
    return json.loads(result.stdout)


def make(path, page_size=4096):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('PRAGMA auto_vacuum=NONE')
        db.execute(f'PRAGMA page_size={page_size}')
        db.execute('CREATE TABLE items(value)')
        db.executemany('INSERT INTO items VALUES(zeroblob(3500))', [()] * 20)


def test_freed_space_is_not_file_shrinkage(tmp_path):
    a, b = tmp_path / 'before.db', tmp_path / 'after.db'
    make(a)
    b.write_bytes(a.read_bytes())
    with closing(sqlite3.connect(b)) as db, db:
        db.execute('DELETE FROM items')
        db.execute('CREATE TABLE quests(id INTEGER PRIMARY KEY)')
    report = run(tmp_path, a, '--compare', b)
    assert report['before']['storage']['page_size'] == 4096
    assert report['after']['storage']['freelist_count'] > 0
    assert report['delta']['file_bytes'] == 0
    assert report['delta']['free_bytes'] > 0
    assert report['added_tables'] == ['quests'] and report['removed_tables'] == []
    assert 'dbstat' not in report['before']


def test_different_page_sizes_still_compare_in_bytes(tmp_path):
    a, b = tmp_path / 'a.db', tmp_path / 'b.db'
    make(a, 1024)
    make(b, 8192)
    report = run(tmp_path, a, '--compare', b)
    assert report['delta']['file_bytes'] == b.stat().st_size - a.stat().st_size
    assert report['delta']['free_bytes'] == 0
    assert report['after']['storage']['page_count'] * 8192 == b.stat().st_size


def test_dbstat_cannot_be_shadowed_by_a_table(tmp_path):
    path = tmp_path / 'export.db'
    make(path)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('CREATE TABLE dbstat(name, pgsize)')
        db.execute("INSERT INTO dbstat VALUES('private text', 1)")
        available = db.execute("SELECT 1 FROM pragma_module_list WHERE name='dbstat'").fetchone()
    report = run(tmp_path, path, '--dbstat')
    assert 'private text' not in str(report)
    if available:
        assert report['dbstat']['status'] == 'ok'
        assert report['dbstat']['bytes_by_object']['items'] >= 20 * 3500
    else:
        assert report['dbstat'] == {'status': 'unavailable'}


@pytest.mark.parametrize('companion', ['-wal', '-shm', '-journal'])
def test_no_partial_comparison(tmp_path, companion):
    a, b = tmp_path / 'a.db', tmp_path / 'b.db'
    make(a)
    make(b)
    (tmp_path / (b.name + companion)).touch()
    run(tmp_path, a, '--compare', b, error=True)
