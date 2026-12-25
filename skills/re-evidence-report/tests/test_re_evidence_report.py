import json
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'check_evidence.py'
SAMPLE = ROOT / 'assets' / 'inventory.json'


def check(path):
    return subprocess.run([sys.executable, '-I', SCRIPT, path], text=True,
                          capture_output=True, cwd=path.parent, timeout=10)


def test_separate_held_out_check_and_open_question(tmp_path):
    assert SCRIPT.is_file() and SAMPLE.is_file()
    copy = tmp_path / 'inventory.json'
    copy.write_bytes(SAMPLE.read_bytes())
    result = check(copy)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        'skill': 'binary-record-layout', 'findings': 2,
        'with_holdout': ['total-size'], 'unresolved': ['layout'],
    }
    assert copy.read_bytes() == SAMPLE.read_bytes()


@pytest.mark.parametrize('constant', ['NaN', 'Infinity', '-Infinity'])
def test_extra_measurements_cannot_contain_non_json_numbers(tmp_path, constant):
    path = tmp_path / 'extra.json'
    report = SAMPLE.read_text(encoding='utf-8')
    path.write_text(report.replace('{', '{"measurement":' + constant + ',', 1), encoding='utf-8')
    result = check(path)
    assert result.returncode == 2 and not result.stdout and 'Traceback' not in result.stderr


@pytest.mark.parametrize('problem', ['circular', 'unknown', 'missing', 'self', 'no_holdout', 'no_question', 'duplicate', 'status'])
def test_unjustified_reports_are_rejected(tmp_path, problem):
    assert SAMPLE.is_file()
    doc = json.loads(SAMPLE.read_bytes())
    row, tail = doc['findings']
    if problem == 'circular':
        row['evidence'].append(row['check'])
    elif problem == 'unknown':
        row['evidence'] = ['unlisted']
    elif problem == 'missing':
        row['evidence'] = []
    elif problem == 'self':
        row['check'] = row['evidence'][0]
    elif problem == 'no_holdout':
        del row['check']
    elif problem == 'no_question':
        del tail['next_check']
    elif problem == 'duplicate':
        tail['id'] = row['id']
    else:
        row['status'] = 'certain'
    path = tmp_path / 'case.json'
    path.write_text(json.dumps(doc), encoding='utf-8')
    result = check(path)
    assert result.returncode == 2 and result.stdout == ''
    assert 'error:' in result.stderr and 'Traceback' not in result.stderr


@pytest.mark.parametrize('payload', [b'[]', b'{"sources":{},"sources":{}}', b'null', b'{', b'\xff'])
def test_invalid_report_never_produces_partial_output(tmp_path, payload):
    assert SCRIPT.is_file()
    path = tmp_path / 'broken.json'
    path.write_bytes(payload)
    result = check(path)
    assert result.returncode == 2 and not result.stdout and 'Traceback' not in result.stderr
