"""Exercise the standalone audit_table_rows command against invented exports."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_table_rows.py"
FILES = [ROOT / "assets" / name for name in ["aliases.json", "tea.csv", "drinks.csv"]]


def run(*paths, error=False):
    before = {p: p.read_bytes() for p in paths if p.is_file()}
    proc = subprocess.run([sys.executable, "-I", "-S", "-B", SCRIPT, *paths],
                          capture_output=True, timeout=10)
    assert all(p.read_bytes() == data for p, data in before.items())
    if error:
        assert proc.returncode == 2 and not proc.stdout, proc.stdout
        assert b"error:" in proc.stderr and b"Traceback" not in proc.stderr, proc.stderr
        return
    assert proc.returncode == 0 and not proc.stderr, proc.stderr
    return json.loads(proc.stdout)


def replace(tmp_path, index, data, *, error=False):
    paths = FILES.copy()
    path = tmp_path / paths[index].name
    paths[index] = path
    if isinstance(data, bytes):
        path.write_bytes(data)
    else:
        text = data if isinstance(data, str) else json.dumps(data)
        path.write_text(text, encoding="utf-8", newline="")
    return run(*paths, error=error)


def test_usage_missing_file_and_bad_encoding_do_not_print_reports(tmp_path):
    run(error=True)
    run(*FILES, FILES[0], error=True)
    run(tmp_path / "missing", *FILES[1:], error=True)
    replace(tmp_path, 0, b"\xff", error=True)


def test_invalid_json_is_not_silently_repaired(tmp_path):
    for raw in ('{"x":1,"x":2}', '[]', 'NaN', '{'):
        replace(tmp_path, 0, raw, error=True)


def test_example_joins_renamed_rows_and_columns_without_coercing_csv():
    report = run(*FILES)
    assert report["added_rows"] == ["Lime"] and report["removed_rows"] == ["OldBlend"]
    assert report["added_columns"] == ["Stock"] and report["removed_columns"] == ["Legacy"]
    assert report["matched_rows"] == 2
    assert report["changed_cells"] == [{"row": "RubyTea", "column": "Price", "before": "07", "after": "7"}]
    assert report["renamed_rows"] == {"RedTea": "RubyTea"}


def test_case_only_row_spelling_and_multiline_cells_are_not_lost(tmp_path):
    report = replace(tmp_path, 2, '\ufeff---,Price,Label\nmint,3,"Fresh\nmint"\nRubyTea,07,"Tea, red"\n')
    assert report["renamed_rows"]["Mint"] == "mint"
    assert report["changed_cells"] == [{"row": "mint", "column": "Label", "before": "Mint", "after": "Fresh\nmint"}]


def test_colliding_or_unobserved_rename_cannot_swallow_a_row(tmp_path):
    plan = json.loads(FILES[0].read_bytes())
    for mapping in ({"RedTea": "Mint"}, {"Missing": "Mint"}, {"RedTea": "Ghost"}):
        replace(tmp_path, 0, dict(plan, rename_rows=mapping), error=True)
    replace(tmp_path, 0, dict(plan, rename_columns={"Gold": "Label"}), error=True)


def test_folded_duplicates_ragged_records_and_unclosed_quotes_fail(tmp_path):
    for csv in ('---,Price\nRubyTea,7\nRUBYTEA,8', '---,Price,Price\nRubyTea,7,7',
                '---,Price\nRubyTea', '---,Price\nRubyTea,"7', '---,Price\nNone,1\nRubyTea,7'):
        replace(tmp_path, 2, csv, error=True)
