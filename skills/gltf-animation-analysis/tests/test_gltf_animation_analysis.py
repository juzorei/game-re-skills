"""Check decoded glTF channel timelines, vector widths and morph group counts."""

import base64
import json
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "gltf_animation_analysis.py"


def run_cli(cwd: Path, data: bytes, *options: str) -> subprocess.CompletedProcess[str]:
    """Invoke the inspector without modifying the export or creating sidecars."""
    assert SCRIPT.is_file(), f"Missing CLI: {SCRIPT}"
    path = cwd / "channel.json"
    path.write_bytes(data)
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *options, path],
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


def gltf_channel(values=(1, 2, 3, 4, 5, 6), times=(0.25, 1.5)):
    """Two nonzero view offsets, an accessor offset and a non-aligned buffer end."""
    binary = b"pads" + struct.pack("<2f", *times) + b"skip"
    binary += struct.pack(f"<{len(values)}f", *values) + b"!"
    return {
        "asset": {"version": "2.0"}, "nodes": [{}],
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": [{"buffer": 0, "byteOffset": 4, "byteLength": 8},
                        {"buffer": 0, "byteOffset": 12, "byteLength": len(binary) - 13}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "type": "SCALAR", "count": 2,
             "min": [times[0]], "max": [times[1]]},
            {"bufferView": 1, "byteOffset": 4, "componentType": 5126, "type": "VEC3", "count": 2},
        ],
        "animations": [{"samplers": [{"input": 0, "output": 1}],
                        "channels": [{"sampler": 0, "target": {"node": 0, "path": "translation"}}]}],
    }, binary


def embedded(doc, binary, media="application/octet-stream"):
    doc["buffers"][0]["uri"] = f"data:{media};base64," + base64.b64encode(binary).decode()
    return json.dumps(doc).encode()


def glb(doc, binary):
    metadata = json.dumps(doc).encode()
    metadata += b" " * (-len(metadata) % 4)
    binary += b"\0" * (-len(binary) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28 + len(metadata) + len(binary),
                        len(metadata), b"JSON") + metadata
            + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


def native_error(cwd, raw, *args):
    result = run_cli(cwd, raw, "--gltf", *args)
    assert result.returncode == 2 and not result.stdout
    assert result.stderr and "Traceback" not in result.stderr
    assert "unrecognized arguments" not in result.stderr


@pytest.mark.parametrize("container", [glb, embedded])
def test_self_contained_channel_matches_decoded_report(tmp_path, container):
    doc, binary = gltf_channel()
    doc["accessors"][1].update(min=[1, 2, 3], max=[4, 5, 6])
    raw = container(doc, binary)
    result = run_cli(tmp_path, raw, "--gltf")
    assert result.returncode == 0 and not result.stderr, result.stderr
    assert json.loads(result.stdout) == {
        "path": "translation", "interpolation": "LINEAR", "keys": 2,
        "time_range": [0.25, 1.5], "output_type": "VEC3", "output_count": 2,
        "elements_per_key": 1, "first_value_range": [0, 1], "last_value_range": [1, 2],
    }
    assert run_cli(tmp_path, raw).returncode == 2


def test_embedded_buffers_resolve_view_indices_independently(tmp_path):
    doc, binary = gltf_channel()
    doc["buffers"][0]["byteLength"] = 12
    doc["buffers"].append({"byteLength": 29, "uri": "data:application/gltf-buffer;base64,"
                           + base64.b64encode(binary[12:]).decode()})
    doc["bufferViews"][1].update(buffer=1, byteOffset=0)
    result = run_cli(tmp_path, embedded(doc, binary[:12]), "--gltf")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["time_range"] == [0.25, 1.5]
    doc["bufferViews"][1].update(buffer=2)
    native_error(tmp_path, embedded(doc, binary[:12]))


def test_channel_sampler_is_local_to_selected_animation(tmp_path):
    doc, binary = gltf_channel()
    doc["animations"].append({
        "samplers": [{"input": 0, "output": 1}, {"input": 0, "output": 1, "interpolation": "STEP"}],
        "channels": [{"sampler": 0, "target": {"node": 0, "path": "translation"}},
                     {"sampler": 1, "target": {"node": 0, "path": "scale"}}],
    })
    raw = embedded(doc, binary, "application/gltf-buffer")
    result = run_cli(tmp_path, raw, "--gltf", "--animation", "1", "--channel", "1")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["path"] == "scale" and report["interpolation"] == "STEP"


def test_rotation_cubic_values_and_tangents_are_whole_vec4s(tmp_path):
    doc, binary = gltf_channel(([0, 0, 0, 0] + [0, 0, 0, 1] + [0, 0, 0, 0]) * 2)
    doc["accessors"][1].update(type="VEC4", count=6)
    doc["animations"][0]["samplers"][0].update(interpolation="CUBICSPLINE")
    doc["animations"][0]["channels"][0]["target"].update(path="rotation")
    result = run_cli(tmp_path, glb(doc, binary), "--gltf")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["last_value_range"] == [4, 5]


def test_cubic_weights_use_mesh_not_inferred_output_length(tmp_path):
    doc, binary = gltf_channel([0] * 12)
    doc["accessors"][1].update(type="SCALAR", count=12)
    doc["animations"][0]["samplers"][0].update(interpolation="CUBICSPLINE")
    doc["animations"][0]["channels"][0]["target"].update(path="weights")
    doc["nodes"][0]["mesh"] = 0
    doc["meshes"] = [{"primitives": [{"attributes": {"POSITION": 2},
                                      "targets": [{"POSITION": 3}, {"POSITION": 4}]}]}]
    binary = binary[:-1]
    for _ in range(3):
        doc["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": 36})
        doc["accessors"].append({"bufferView": len(doc["bufferViews"]) - 1, "componentType": 5126,
                                 "type": "VEC3", "count": 3, "min": [0] * 3, "max": [0] * 3})
        binary += bytes(36)
    doc["buffers"][0]["byteLength"] = len(binary)
    result = run_cli(tmp_path, glb(doc, binary), "--gltf")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["last_value_range"] == [8, 10]
    primitives = doc["meshes"][0]["primitives"]
    primitives.append({"attributes": {"POSITION": 2}, "targets": [{"POSITION": 3}]})
    native_error(tmp_path, glb(doc, binary))
    primitives.pop(0)
    native_error(tmp_path, glb(doc, binary))


@pytest.mark.parametrize("mutate", [
    lambda d: d["asset"].update(version="1.0"),
    lambda d: d.update(extensionsRequired=["KHR_animation_pointer"]),
    lambda d: d["buffers"][0].update(byteLength=40),
    lambda d: d["buffers"][0].update(byteLength=42),
    lambda d: d["buffers"].append({"uri": "other.bin", "byteLength": 2}),
    lambda d: d["bufferViews"][0].update(buffer=False),
    lambda d: d["bufferViews"][1].update(byteLength=27),
    lambda d: d["bufferViews"][1].update(byteLength=30),
    lambda d: d["bufferViews"][1].update(byteOffset=11),
    lambda d: d["bufferViews"][1].update(byteStride=12),
    lambda d: d["bufferViews"][1].update(target=34962),
    lambda d: d["accessors"][0].pop("min"),
    lambda d: d["accessors"][0].update(max=[1.49]),
    lambda d: d["accessors"][1].update(min=[False, 2, 3]),
    lambda d: d["accessors"][1].update(max=[1, 2, 3]),
    lambda d: d["accessors"][1].update(bufferView=-1),
    lambda d: d["accessors"][1].update(byteOffset=2),
    lambda d: d["accessors"][1].update(byteOffset=-4),
    lambda d: d["accessors"][1].update(count=True),
    lambda d: d["accessors"][1].update(count=1),
    lambda d: d["accessors"][1].update(count=2**60),
    lambda d: d["accessors"][1].update(type="VEC4"),
    lambda d: d["accessors"][0].update(componentType=5126.0),
    lambda d: d["accessors"][1].update(componentType=5123),
    lambda d: d["accessors"][1].update(normalized=True),
    lambda d: d["accessors"][1].update(normalized=0),
    lambda d: d["accessors"][1].update(sparse={}),
    lambda d: d["animations"][0]["channels"][0].update(sampler=True),
    lambda d: d["animations"][0]["channels"][0]["target"].update(node=1),
    lambda d: d["animations"][0]["channels"][0]["target"].update(path="weights"),
    lambda d: d["animations"][0]["channels"][0]["target"].update(path=[]),
    lambda d: d["animations"][0]["samplers"][0].update(input=9),
    lambda d: d["animations"][0]["samplers"][0].update(output=-1),
    lambda d: d["animations"][0]["samplers"][0].update(interpolation="CUBICSPLINE"),
    lambda d: d["nodes"][0].update(matrix=[0] * 16),
    lambda d: d.update(animations=[None]),
])
def test_native_types_bounds_and_profiles_fail_atomically(tmp_path, mutate):
    doc, binary = gltf_channel()
    mutate(doc)
    native_error(tmp_path, embedded(doc, binary))


@pytest.mark.parametrize("uri", ["../outside.bin", "file:///other.bin", "https://example.invalid/a",
                                 "data:application/octet-stream;base64,???", "data:text/plain;base64,YQ==",
                                 "D:/data.bin", "//server/share/data.bin", None])
def test_no_uri_resolution_or_unsupported_data(tmp_path, uri):
    doc, _ = gltf_channel()
    doc["buffers"][0]["uri"] = uri
    native_error(tmp_path, json.dumps(doc).encode())


def test_decoder_does_not_even_attempt_external_io(tmp_path):
    # An ordinary "invalid URI" result alone would also pass if opening a file failed.
    # Install the irreversible audit hook only in a fresh interpreter, after imports.
    probe = '''
import codecs, runpy, sys
decode = runpy.run_path(sys.argv[1])["decode_channel"]
# Empty input can skip codec lookup on some Python patch releases.
codecs.lookup("utf-8-sig")
raw = sys.stdin.buffer.read()
def no_io(event, args):
    if event == "open" or event.startswith("socket."):
        raise AssertionError(event)
sys.addaudithook(no_io)
try:
    decode(raw, 0, 0)
except ValueError:
    sys.exit(2)
'''
    doc, binary = gltf_channel()
    doc["images"] = [{"uri": "ignored.png"}]
    embedded(doc, binary)
    for uri in (None, "neighbor.bin", "https://example.invalid/data.bin"):
        if uri:
            doc["buffers"][0]["uri"] = uri
        result = subprocess.run([sys.executable, "-I", "-B", "-c", probe, SCRIPT],
                                input=json.dumps(doc).encode(), capture_output=True,
                                timeout=10, cwd=tmp_path, check=False)
        assert result.returncode == (2 if uri else 0), result.stderr
        assert not result.stdout and not result.stderr


@pytest.mark.parametrize("args", [("--animation", "-1"), ("--channel", "1")])
def test_selector_bounds_and_opt_in(tmp_path, args):
    native_error(tmp_path, glb(*gltf_channel()), *args)
    result = run_cli(tmp_path, (ROOT / "assets/translation.json").read_bytes(), *args)
    assert result.returncode == 2 and not result.stdout


@pytest.mark.parametrize("mutate", [
    lambda raw: raw[:11],
    lambda raw: raw[:-1],
    lambda raw: raw + b"junk",
    lambda raw: raw[:4] + struct.pack("<I", 1) + raw[8:],
    lambda raw: raw[:12] + struct.pack("<I", 3) + raw[16:],
    lambda raw: raw[:12] + struct.pack("<I", 2**32 - 4) + raw[16:],
    lambda raw: raw.replace(b"JSON", b"BIN\0", 1),
    lambda raw: raw.replace(b"BIN\0", b"JSON", 1),
    lambda raw: raw.replace(b"BIN\0", b"NONE", 1),
    lambda raw: raw[:-1] + b"!",
])
def test_corrupt_glb_header_chunks_and_padding(tmp_path, mutate):
    native_error(tmp_path, mutate(glb(*gltf_channel())))


def test_bin_padding_is_not_data_and_uri_cannot_override_bin(tmp_path):
    doc, binary = gltf_channel()
    doc["bufferViews"][1].update(byteLength=32)
    native_error(tmp_path, glb(doc, binary))
    doc["bufferViews"][1].update(byteLength=28)
    embedded(doc, binary)
    native_error(tmp_path, glb(doc, binary))


def test_nonfinite_or_unordered_binary_samples_and_json_ambiguity(tmp_path):
    native_error(tmp_path, glb(*gltf_channel(values=[0] * 5 + [float("inf")])))
    native_error(tmp_path, glb(*gltf_channel(times=(1, 1))))
    native_error(tmp_path, embedded(*gltf_channel()).replace(b'"asset":', b'"asset": {}, "asset":'))
    native_error(tmp_path, embedded(*gltf_channel()).replace(b'"asset":', b'"extras":NaN,"asset":'))
