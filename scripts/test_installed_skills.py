"""Run standalone examples from the checkout or a verified SKILLS_TEST_ZIP."""

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import zipfile
from functools import cache
from io import BytesIO
from pathlib import Path

import pytest

import build_bundle

ROOT = Path(__file__).resolve().parents[1]


@cache
def _installed_files(config):
    """Collect parameters once, using only the selected installation's files."""
    root = ROOT
    if "SKILLS_TEST_ZIP" in os.environ:
        # Extract the same immutable bytes that were checked against HEAD.
        archive = BytesIO(Path(os.environ["SKILLS_TEST_ZIP"]).read_bytes())
        build_bundle.verify(ROOT, archive, build_bundle.revision(ROOT))
        installation = tempfile.TemporaryDirectory(prefix="skills-install-")
        config.add_cleanup(installation.cleanup)
        root = Path(installation.name)
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(root)
    skills = sorted(p.parent for p in (root / "skills").glob("*/SKILL.md"))
    helpers = sorted((root / "skills").glob("*/scripts/*.py"))
    return skills, helpers


def pytest_generate_tests(metafunc):
    skills, helpers = _installed_files(metafunc.config)
    if "skill" in metafunc.fixturenames:
        metafunc.parametrize("skill", skills, ids=lambda p: p.name)
    if "script" in metafunc.fixturenames:
        metafunc.parametrize("script", helpers, ids=lambda p: p.stem)


# One distinguishing result per documented command. Full checks live with each skill.
EXAMPLES = {
    "alignment_candidates": ("survivors.0.alignment", 8),
    "apk_comparison": ("raw_bytes.after", 13400),
    "audit_table_rows": ("changed_cells.0.before", '07'),
    "behavior_state_machine": ("gaps.0.first_missing", 2),
    "binary_bitfield_layout": ("fields.bias.value", -6),
    "binary_change_map": ("ambiguous", [[2, 3]]),
    "binary_endianness_analysis": ("result", "little"),
    "binary_format_identification": ("candidate", "PNG"),
    "binary_structure_visualizer": ("diagram", "AAAA..BBBB!!CC.."),
    "bucket_exposure": ("buckets.1.delta_per_10k", -1),
    "check_evidence": ("unresolved", ["layout"]),
    "check_export_sidecars": ("routes.1.status", 'target_case_only'),
    "compare_cooked_packages": ("reassigned.1.gained.0", 3),
    "compare_format_slots": ("pairs.2.removed.0", 'n'),
    "compare_player_files": ("changes.0.delta", 200),
    "compression_format_analysis": ("output_bytes", 5),
    "data_relationship_mapping": ("child.distinct_keys", 3),
    "dds_mip_layout": ("levels.2.offset", 192),
    "decode_tmj_blocks": ("layers.0.blocks.0.rows.0.2", 2147483650),
    "diff_texture_imports": ("textures.0.changes.maxTextureSize.1", 1024),
    "display_cadence": ("longest_alternation.intervals", 4),
    "dotnet_api_diff": ("removed", ["method instance System.Int32 Trail.Grid.Tile::Cost(System.Int32)"]),
    "fixed_word_scale": ("survivors.0.fraction_bits", 8),
    "frame_time_regression": ("baseline.p99_ms", 20),
    "gc_pause_slots": ("peak.ticks", 90000),
    "gltf_animation_analysis": ("elements_per_key", 6),
    "gpu_timestamp_intervals": ("intervals.0.residue_ticks", 16),
    "indexed_offset_spans": ("slot_to_span.0", 2),
    "inspect_po_entries": ("entries.2.empty.0", 1),
    "inspect_scene_signals": ("connections.1.issues.0", 'method_not_listed'),
    "ktx2_level_index": ("levels.0.byteOffset", 256),
    "load_ready_path": ("work_path.0", 'Music'),
    "logic_analyzer_traces": ("intervals.0.samples", 3),
    "mesh_format_analysis": ("referenced_vertices", 3),
    "mod_file_conflicts": ("conflicts.0.path", "ui/map.dds"),
    "native_dependency_analysis": ("missing_from_package", ["libink.so.2"]),
    "opus_page_clock": ("playable_samples", 1488),
    "png_chunk_ledger": ("chunks.3.header", 67),
    "pool_sharing": ("equal_targets.0.2", 24),
    "probe_csv_dialects": ("matches.0.multiline.0.lines", [3, 4]),
    "protobuf_wire_analysis": ("fields.1.offset", 3),
    "render_pass_dependencies": ("edges.1.order", 'unordered'),
    "renderdoc_frame_analysis": ("last_change_event", 20),
    "replay_desync": ("first_observed_difference.tick", 42),
    "reproducible_build_diff": ("added", ["notes/new.txt"]),
    "resolve_tile_gids": ("cells.3.local_id", 4),
    "runtime_snapshot_diff": ("field_changes.crate-1.world_y.after", 2.5),
    "savegame_diff": ("candidates./player/coins.after", 8),
    "savegame_migration_validation": ("status", "consistent"),
    "sensor_data_calibration": ("max_abs_error", 0.5),
    "shader_interface_analysis": ("compatible", False),
    "skeleton_retarget_map": ("mismatches.0.actual_target_anchor", 14),
    "skin_weight_validation": ("vertices.1.total", 254),
    "speedscope_weights": ("profiles.0.frames.0.self", 4),
    "sprite_atlas_bounds": ("overlaps.0.area", 4),
    "sqlite_save_inspector": ("foreign_key_check.violations", 1),
    "texture_color_space": ("uses.1.status", 'unexpected_decode'),
    "trace_ini_overrides": ("keys.0.history.2.spelling", 'SCALE'),
    "trace_jsonl_sequences": ("streams.0.missing.0", [12, 12]),
    "trace_lane_spans": ("lanes.0.repeated_us", 16),
    "trace_prefab_layers": ("properties.0.status", 'restored'),
    "unity_addressables_analysis": ("duplicate_implicit_assets.0.total_serialized_bytes", 8448),
    "unity_memory_retention": ("cycles", [0, 1, 2, 3]),
    "usb_hid_report_analysis": ("report_bytes", 4),
    "variable_length_records": ("record_count", 3),
    "wasm_module_analysis": ("exports.2.after", "(i32,f32)->(i32)"),
    "wave_chunk_ledger": ("chunks.2.payload.0", 56),
    "zip_directory_ledger": ("duplicates.0.indices.1", 2),
}


def test_routing_targets_use_cyrillic_and_latin_scripts(skill):
    cases = json.loads((skill / "evals/queries.json").read_bytes())
    targets = [q["query"] for q in cases if q["should_trigger"]]
    assert any(re.search("[А-Яа-яЁё]", q) for q in targets)
    assert any(re.search("[A-Za-z]", q) and not re.search("[А-Яа-яЁё]", q) for q in targets)
    assert all(skill.name not in q["query"].lower() for q in cases)


def test_each_expected_command_is_still_installed_once(pytestconfig):
    _, helpers = _installed_files(pytestconfig)
    assert sorted(script.stem for script in helpers) == sorted(EXAMPLES)


def _documented_args(destination, entry):
    document = (destination / "SKILL.md").read_text(encoding="utf-8")
    command = re.search(r"^python(?:3)? -I (?:-B )?" + re.escape(entry) + r" (.+)$", document, re.M)
    assert command, f"Add a single-line example for {entry}"
    args = shlex.split(command[1])
    assets = [arg for arg in args if arg.startswith("assets/")]
    assert assets, f"No example assets for {entry}"
    for asset in assets:
        assert (destination / asset).is_file(), f"{entry}: missing asset: {asset}"
    return args


def test_first_documented_example_rejects_missing_asset(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/present.txt").touch()
    (tmp_path / "SKILL.md").write_text(
        "python -I scripts/demo.py assets/present.txt assets/missing.txt\n"
        "python -I scripts/demo.py assets/present.txt\n",
        encoding="utf-8",
    )
    with pytest.raises(AssertionError, match=r"missing asset: assets/missing\.txt"):
        _documented_args(tmp_path, "scripts/demo.py")


def test_first_documented_example_works_in_isolation(tmp_path, script):
    folder = script.parents[1]
    destination = tmp_path / "Один скилл" / folder.name
    shutil.copytree(folder, destination, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    entry = "scripts/" + script.name
    args = _documented_args(destination, entry)

    def contents():
        return {p.relative_to(destination): p.read_bytes() for p in destination.rglob("*") if p.is_file()}

    before = contents()
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-B", entry, *args], cwd=destination,
        capture_output=True, timeout=15,
    )
    assert result.returncode == 0 and not result.stderr, result.stderr
    field, expected = EXAMPLES[script.stem]
    value = json.loads(result.stdout)
    for key in field.split("."):
        value = value[int(key)] if isinstance(value, list) else value[key]
    assert isinstance(value, bool) == isinstance(expected, bool)
    assert value == expected, field
    assert contents() == before
