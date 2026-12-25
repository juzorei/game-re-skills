"""Check decoded glTF channel timelines, vector widths and morph group counts."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "gltf_animation_analysis.py"


def run_cli(cwd: Path, data: bytes) -> subprocess.CompletedProcess[str]:
    """Invoke the inspector without loading an asset or modifying the export."""
    assert SCRIPT.is_file(), f"Missing CLI: {SCRIPT}"
    path = cwd / "channel.json"
    path.write_bytes(data)
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, path],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert list(cwd.iterdir()) == [path] and path.read_bytes() == data
    return result


def test_cubic_morph_fixture_uses_triplets_of_scalar_groups(tmp_path: Path) -> None:
    result = run_cli(tmp_path, (ROOT / "assets/weights.json").read_bytes())
    assert result.returncode == 0 and not result.stderr
    assert json.loads(result.stdout) == {
        "path": "weights",
        "interpolation": "CUBICSPLINE",
        "keys": 2,
        "time_range": [0, 1.5],
        "output_type": "SCALAR",
        "output_count": 12,
        "elements_per_key": 6,
        "first_value_range": [2, 4],
        "last_value_range": [8, 10],
    }


def test_default_linear_counts_vectors_not_components(tmp_path: Path) -> None:
    result = run_cli(tmp_path, (ROOT / "assets/translation.json").read_bytes())
    assert result.returncode == 0 and not result.stderr
    report = json.loads(result.stdout)
    assert report["interpolation"] == "LINEAR" and report["output_type"] == "VEC3"
    assert report["keys"] == report["output_count"] == 3
    assert report["time_range"] == [0.25, 1.25] and report["last_value_range"] == [2, 3]


@pytest.mark.parametrize(
    ("channel", "count", "last"),
    [
        (
            {
                "path": "scale",
                "times": [0],
                "interpolation": "STEP",
                "outputs": [[1, 1, 1]],
            },
            1,
            [0, 1],
        ),
        (
            {
                "path": "rotation",
                "times": [0, 1],
                "interpolation": "CUBICSPLINE",
                "outputs": [[0, 0, 0, 0], [0, 0, 0, 1], [0, 0, 0, 0]] * 2,
            },
            6,
            [4, 5],
        ),
        (
            {
                "path": "weights",
                "times": [0, 1],
                "interpolation": "STEP",
                "outputs": [0, 1, 0, 1, 0, 0],
                "morph_target_count": 3,
            },
            6,
            [3, 6],
        ),
        (
            {
                "path": "weights",
                "times": [0, 1],
                "outputs": [0, 1, 1, 0],
                "morph_target_count": 2,
            },
            4,
            [2, 4],
        ),
    ],
)
def test_output_element_count_by_path_and_mode(
    tmp_path: Path, channel: dict[str, object], count: int, last: list[int]
) -> None:
    result = run_cli(tmp_path, json.dumps(channel).encode())
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["output_count"] == count
    assert json.loads(result.stdout)["last_value_range"] == last


def test_negative_time_must_not_round_to_zero(tmp_path: Path) -> None:
    channel = (ROOT / "assets/translation.json").read_bytes()
    result = run_cli(tmp_path, channel.replace(b"0.25", b"-1e-400", 1))
    assert result.returncode == 2 and not result.stdout
    assert "time 0" in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "times",
    [
        [],
        [1, 1],
        [2, 1],
        [-1, 2],
        [False, 1],
        ["0", 1],
        [0, float("nan")],
        [0, float("inf")],
        [0, 1e50],
        [1, 1.000000001],
    ],
)
def test_times_are_finite_nonnegative_increasing_float32(
    tmp_path: Path, times: list[object]
) -> None:
    channel = {
        "path": "translation",
        "times": times,
        "outputs": [[0, 0, 0]] * len(times),
    }
    result = run_cli(tmp_path, json.dumps(channel).encode())
    assert result.returncode == 2 and not result.stdout
    assert result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "patch",
    [
        {"path": "weights"},
        {"path": "weights", "morph_target_count": 0},
        {"path": "weights", "morph_target_count": True},
        {"path": "weights", "morph_target_count": 2, "outputs": [0, 1]},
        {"path": "weights", "morph_target_count": 1, "outputs": [[0], [1]]},
        {"path": "rotation"},
        {"path": "unknown"},
        {"path": []},
        {"morph_target_count": 1},
        {"interpolation": "CUBICSPLINE"},
        {"interpolation": "CUBICSPLINE", "times": [0], "outputs": [[0, 0, 0]] * 3},
        {"interpolation": "BEZIER"},
        {"outputs": [[0, 1, False], [0, 1, 2]]},
        {"outputs": [[1, 2, 3], [0, float("inf"), 1]]},
        {"outputs": [1, 2, 3, 4, 5, 6]},
    ],
)
def test_bad_shape_count_or_mode_is_not_a_valid_channel(
    tmp_path: Path, patch: dict[str, object]
) -> None:
    channel = {
        "path": "scale",
        "times": [0, 1],
        "outputs": [[1, 1, 1], [2, 2, 2]],
        **patch,
    }
    result = run_cli(tmp_path, json.dumps(channel).encode())
    assert result.returncode == 2 and not result.stdout
    assert result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"glTF",
        b"[]",
        b'{"animations":[],"buffers":[{"uri":"other.dat"}]}',
        b'{"path":"scale","path":"scale","times":[0],"outputs":[[1,1,1]]}',
        b"\xff",
    ],
)
def test_do_not_parse_raw_gltf_or_ambiguous_documents(
    tmp_path: Path, data: bytes
) -> None:
    result = run_cli(tmp_path, data)
    assert result.returncode == 2 and not result.stdout
    assert result.stderr and "Traceback" not in result.stderr
