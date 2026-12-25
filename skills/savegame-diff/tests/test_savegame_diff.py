"""Exercise the standalone JSON save comparison through its command line."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "savegame_diff.py"


def run_cli(cwd: Path, *args: str | Path) -> subprocess.CompletedProcess[str]:
    """Run from outside the skill with no project imports."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", SCRIPT, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


def compare(
    cwd: Path,
    before: str,
    after: str,
    control: str | None = None,
    *,
    match_by_id: tuple[str, str] | None = None,
) -> dict[str, Any]:
    """Compare literal JSON documents and verify that the inputs stay intact."""
    docs = {"before.json": before, "after.json": after}
    args = list(docs)
    if control is not None:
        docs["control.json"] = control
        args.extend(["--control", "control.json"])
    if match_by_id is not None:
        args.extend(["--match-by-id", *match_by_id])
    for name, data in docs.items():
        (cwd / name).write_bytes(data.encode())
    result = run_cli(cwd, *args)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == {
        name: data.encode() for name, data in docs.items()
    }
    return json.loads(result.stdout)


def test_control_exposes_shared_changes_even_when_values_differ(tmp_path: Path) -> None:
    report = compare(
        tmp_path,
        '{"clock":0,"coins":3,"idle":0}',
        '{"clock":4,"coins":4,"idle":0}',
        '{"clock":5,"coins":3,"idle":1}',
    )
    assert report["control_used"] is True
    assert report["candidates"] == {"/coins": {"before": 3, "after": 4}}
    assert report["ambiguous"] == {"/clock": {"before": 0, "after": 4}}
    assert report["control_changes"] == {
        "/clock": {"before": 0, "after": 5},
        "/idle": {"before": 0, "after": 1},
    }


def test_control_overlap_includes_ancestors_not_siblings(tmp_path: Path) -> None:
    report = compare(
        tmp_path,
        '{"a":{"n":1},"ab":0,"b":{"n":1},"c":{"m":1}}',
        '{"a":{"n":2},"ab":1,"b":null,"c":{"m":2}}',
        '{"ab":0,"b":{"n":2},"c":{"m":1,"x":2}}',
    )
    assert set(report["ambiguous"]) == {"/a/n", "/b"}
    assert set(report["candidates"]) == {"/ab", "/c/m"}


def test_missing_is_not_null_and_booleans_are_not_numbers(tmp_path: Path) -> None:
    report = compare(
        tmp_path,
        '{"old":null,"x":true,"y":0,"z":1}',
        '{"new":null,"x":1,"y":false,"z":1.0}',
    )
    assert report["control_used"] is False
    assert report["ambiguous"] == report["control_changes"] == {}
    changes = report["candidates"]
    assert set(changes) == {"/old", "/new", "/x", "/y"}
    assert changes["/old"] == {"before": None}
    assert changes["/new"] == {"after": None}
    assert changes["/x"]["before"] is True and type(changes["/x"]["after"]) is int
    assert changes["/y"]["after"] is False and type(changes["/y"]["before"]) is int


def test_arrays_are_positional_and_keys_use_json_pointer_escaping(
    tmp_path: Path,
) -> None:
    report = compare(tmp_path, '{"a/b~":[1,2],"":[]}', '{"a/b~":[2],"":[null]}')
    assert report["candidates"] == {
        "/a~1b~0/0": {"before": 1, "after": 2},
        "/a~1b~0/1": {"before": 2},
        "//0": {"after": None},
    }


def test_null_control_and_root_replacement(tmp_path: Path) -> None:
    report = compare(tmp_path, '["a"]', '{"0":"a"}', "null")
    assert report["control_used"] is True
    assert report["ambiguous"] == {"": {"before": ["a"], "after": {"0": "a"}}}
    assert report["control_changes"][""]["after"] is None


def test_order_and_formatting_are_not_changes(tmp_path: Path) -> None:
    report = compare(tmp_path, '\ufeff{"a":1,"b":[]}', '{ "b": [], "a": 1 }')
    assert report["candidates"] == report["ambiguous"] == {}


@pytest.mark.parametrize(
    "data",
    [b"{", b"\xff", b'{"a":1,"a":2}', b"NaN", b"Infinity", b"1e400", b"[" * 2000, None],
)
def test_bad_control_fails_without_partial_json(
    tmp_path: Path, data: bytes | None
) -> None:
    (tmp_path / "ok.json").write_bytes(b"{}")
    if data is not None:
        (tmp_path / "bad.json").write_bytes(data)
    result = run_cli(tmp_path, "ok.json", "ok.json", "--control", "bad.json")
    assert result.returncode == 2 and result.stdout == ""
    assert "bad.json" in result.stderr and "Traceback" not in result.stderr


def test_control_reorder_does_not_mask_an_item_change(tmp_path: Path) -> None:
    report = compare(
        tmp_path,
        '{"bag":[{"id":"a","n":1},{"id":"b","n":1}]}',
        '{"bag":[{"id":"a","n":2},{"id":"b","n":1}]}',
        '{"bag":[{"id":"b","n":1},{"id":"a","n":1}]}',
        match_by_id=("/bag", "id"),
    )
    assert report["match_by_id"] == {"pointer": "/bag", "key": "id"}
    assert report["control_used"] is True
    assert report["control_changes"] == report["ambiguous"] == {}
    assert report["candidates"] == {"/bag/s:a/n": {"before": 1, "after": 2}}
    assert report["order_changes"] == {
        "control": {"before": ["a", "b"], "after": ["b", "a"]}
    }


def test_control_overlap_follows_ids_and_whole_item_removals(tmp_path: Path) -> None:
    report = compare(
        tmp_path,
        '[{"id":1,"n":1},{"id":2,"n":1},{"id":3,"n":1}]',
        '[{"id":3,"n":2},{"id":2,"n":2},{"id":1,"n":2}]',
        '[{"id":3,"n":1},{"id":1,"n":4}]',
        match_by_id=("", "id"),
    )
    assert report["candidates"] == {"/i:3/n": {"before": 1, "after": 2}}
    assert set(report["ambiguous"]) == {"/i:1/n", "/i:2/n"}
    assert report["control_changes"] == {
        "/i:1/n": {"before": 1, "after": 4},
        "/i:2": {"before": {"id": 2, "n": 1}},
    }
    assert report["order_changes"] == {
        "after": {"before": [1, 2, 3], "after": [3, 2, 1]},
        "control": {"before": [1, 3], "after": [3, 1]},
    }


def test_typed_ids_and_escaping_do_not_collide(tmp_path: Path) -> None:
    report = compare(
        tmp_path,
        '{"zones":[{"a/~1":[{"x/y":1},{"x/y":"1"},{"x/y":"a/~","q/~":true}]}]}',
        '{"zones":[{"a/~1":[{"x/y":"a/~","q/~":1},{"x/y":"1"},{"x/y":1,"n":2}]}]}',
        match_by_id=("/zones/0/a~1~01", "x/y"),
    )
    delta = report["candidates"]
    assert set(delta) == {"/zones/0/a~1~01/s:a~1~0/q~1~0", "/zones/0/a~1~01/i:1/n"}
    flag = delta["/zones/0/a~1~01/s:a~1~0/q~1~0"]
    assert flag["before"] is True and type(flag["after"]) is int
    assert report["order_changes"] == {
        "after": {"before": [1, "1", "a/~"], "after": ["a/~", "1", 1]}
    }


def test_membership_is_not_reordering_and_other_arrays_stay_positional(
    tmp_path: Path,
) -> None:
    report = compare(
        tmp_path,
        '{"":[{"id":"a"},{"id":1},{"id":2}],"other":[1,2]}',
        '{"":[{"id":1},{"id":"1"},{"id":2}],"other":[2,1]}',
        match_by_id=("/", "id"),
    )
    assert report["candidates"] == {
        "//s:a": {"before": {"id": "a"}},
        "//s:1": {"after": {"id": "1"}},
        "/other/0": {"before": 1, "after": 2},
        "/other/1": {"before": 2, "after": 1},
    }
    assert report["order_changes"] == {}


def test_no_implicit_matching_or_report_extensions(tmp_path: Path) -> None:
    report = compare(tmp_path, '[{"id":1},{"id":2}]', '[{"id":2},{"id":1}]')
    assert set(report) == {"control_used", "candidates", "ambiguous", "control_changes"}
    assert set(report["candidates"]) == {"/0/id", "/1/id"}


@pytest.mark.parametrize(
    ("side", "bad", "reason"),
    [
        ("before", '[{"id":0},{"id":0}]', "duplicate"),
        ("after", '[{"id":"x"},{"id":"x"}]', "duplicate"),
        ("control", '[{"id":1},{"id":1}]', "duplicate"),
        ("control", "[null]", "object"),
        ("after", "[{}]", "id"),
        ("after", '[{"id":null}]', "id"),
        ("before", '[{"id":"  "}]', "id"),
        ("after", '[{"id":true}]', "id"),
        ("control", '[{"id":1.0}]', "id"),
        ("control", '[{"id":[]}]', "id"),
        ("after", '[{"id":{}}]', "id"),
        ("control", "{}", "array"),
    ],
)
def test_match_rejects_bad_array_in_any_input(
    tmp_path: Path, side: str, bad: str, reason: str
) -> None:
    for name in ("before", "after", "control"):
        array = bad if name == side else "[]"
        (tmp_path / f"{name}.json").write_bytes(f'{{"bag":{array}}}'.encode())
    result = run_cli(
        tmp_path,
        "before.json",
        "after.json",
        "--control",
        "control.json",
        "--match-by-id",
        "/bag",
        "id",
    )
    assert result.returncode == 2 and not result.stdout
    assert "Traceback" not in result.stderr
    assert f"{side}.json" in result.stderr and "/bag" in result.stderr
    assert reason in result.stderr.split("error:")[-1]


@pytest.mark.parametrize(
    "pointer", ["bag", "/~2", "/~", "/missing", "/a/00", "/a/-1", "/a/-", "/a/1"]
)
def test_match_rejects_bad_pointer_without_fallback(
    tmp_path: Path, pointer: str
) -> None:
    (tmp_path / "in.json").write_bytes(b'{"bag":[],"~2":[],"~":[],"a":[[]]}')
    result = run_cli(tmp_path, "in.json", "in.json", "--match-by-id", pointer, "id")
    assert result.returncode == 2 and not result.stdout
    assert "pointer" in result.stderr.split("error:")[-1].lower()
    assert "Traceback" not in result.stderr


def test_pointer_cannot_switch_between_array_index_and_object_member(
    tmp_path: Path,
) -> None:
    (tmp_path / "base.json").write_bytes(b'{"a":[[{"id":1}]]}')
    (tmp_path / "idle.json").write_bytes(b'{"a":{"0":[{"id":1}]}}')
    result = run_cli(
        tmp_path,
        "base.json",
        "base.json",
        "--control",
        "idle.json",
        "--match-by-id",
        "/a/0",
        "id",
    )
    assert result.returncode == 2 and not result.stdout
    assert "idle.json" in result.stderr and "/a/0" in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "extra", [("/bag", ""), ("/bag", "id", "--match-by-id", "/bag", "x")]
)
def test_match_requires_one_unambiguous_key(
    tmp_path: Path, extra: tuple[str, ...]
) -> None:
    (tmp_path / "in.json").write_bytes(b'{"bag":[]}')
    result = run_cli(tmp_path, "in.json", "in.json", "--match-by-id", *extra)
    assert result.returncode == 2 and not result.stdout
    assert "--match-by-id" in result.stderr and "unrecognized" not in result.stderr


@pytest.mark.parametrize(
    ("side", "token"),
    [
        ("after", "9007199254740993.0"),
        ("before", "100000000000000020.0"),
        ("control", "-100000000000000020.0"),
        ("before", "0.10000000000000001"),
        ("control", "1e-400"),
        ("control", "1e-9999999999999999999999999"),
    ],
)
def test_reject_precision_loss_in_literal_json(
    tmp_path: Path, side: str, token: str
) -> None:
    for name in ("before", "after", "control"):
        value = token if name == side else "9007199254740992.0"
        (tmp_path / f"{name}.json").write_bytes(f'{{"n":{value}}}'.encode())
    result = run_cli(tmp_path, "before.json", "after.json", "--control", "control.json")
    assert result.returncode == 2 and not result.stdout
    assert f"{side}.json" in result.stderr and "Traceback" not in result.stderr
    assert all(s in result.stderr for s in ("precision", "exact integer", "string"))


def test_safe_numbers_and_exact_integer_changes_survive(tmp_path: Path) -> None:
    report = compare(
        tmp_path,
        '{"n":9007199254740992,"a":0.100,"b":1e-5}',
        '{"n":9007199254740993,"a":0.1,"b":0.00001}',
    )
    assert report["candidates"] == {
        "/n": {"before": 9007199254740992, "after": 9007199254740993}
    }


def test_bundled_bag_example(tmp_path: Path) -> None:
    assets = ROOT / "assets"
    result = run_cli(
        tmp_path,
        assets / "bag-before.json",
        assets / "bag-after.json",
        "--match-by-id",
        "/bag",
        "id",
        "--control",
        assets / "bag-idle.json",
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["candidates"] == {"/bag/s:potion/count": {"before": 2, "after": 3}}
    assert report["ambiguous"] == report["control_changes"] == {}
    reorder = {"before": ["potion", "rope"], "after": ["rope", "potion"]}
    assert report["order_changes"] == {"after": reorder, "control": reorder}


def test_bundled_pickup_example(tmp_path: Path) -> None:
    assets = ROOT / "assets"
    result = run_cli(
        tmp_path,
        assets / "before.json",
        assets / "after.json",
        "--control",
        assets / "idle.json",
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["candidates"] == {"/player/coins": {"before": 7, "after": 8}}
    assert report["ambiguous"] == {"/elapsed": {"before": 30, "after": 35}}
    assert report["control_changes"]["/elapsed"]["after"] == 36
