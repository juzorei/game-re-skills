"""Trace the synthetic Unreal referencer export and its per-chunk manifests."""

import json
from collections import defaultdict, deque
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[1] / "evals" / "example.json"
INPUTS = json.loads(EXAMPLE.read_text(encoding="utf-8"))["inputs"]
ROOT = "/Game/Maps/Fair"
BOOTH = "/Game/Stalls/BP_Booth"
FABRIC = "/Game/Data/DA_Fabric"
PLUGIN = "/Festival/Cloth/T_Weave"
BASE = "/Game/Cloth/T_Weave"


def package(obj: str) -> str:
    return obj.rsplit(".", 1)[0]


def dependencies() -> dict:
    edges = defaultdict(list)
    for row in INPUTS["referencers"]:
        source = package(row["referencer"])
        edges[source].append((row["kind"], package(row["target"])))
    return edges


def shortest_paths(edges: dict, kinds: set[str]) -> dict:
    root = package(INPUTS["selected_root"])
    paths = {root: []}
    queue = deque([root])
    while queue:
        source = queue.popleft()
        for kind, target in edges.get(source, ()):
            if kind in kinds and target not in paths:
                paths[target] = paths[source] + [(source, kind, target)]
                queue.append(target)
    return paths


def test_hard_game_witness_counts_the_cycle_once_and_keeps_plugin_mount() -> None:
    edges = dependencies()
    paths = shortest_paths(edges, {"hard-game"})
    assert ("hard-game", BOOTH) in edges[FABRIC]
    assert set(paths) == {ROOT, BOOTH, FABRIC, PLUGIN}
    assert paths[PLUGIN] == [
        (ROOT, "hard-game", BOOTH),
        (BOOTH, "hard-game", FABRIC),
        (FABRIC, "hard-game", PLUGIN),
    ]


def test_optional_traversal_adds_audio_but_not_managed_or_editor_assets() -> None:
    edges = dependencies()
    assert ("manage", BASE) in edges[ROOT]
    assert ("editor-only", "/Game/Tools/Preview") in edges[BOOTH]
    paths = shortest_paths(edges, {"hard-game", "soft-game"})
    audio = "/Game/Audio/S_Wave"
    assert set(paths) == {ROOT, BOOTH, FABRIC, PLUGIN, audio}
    assert paths[audio] == [(ROOT, "soft-game", audio)]


@pytest.mark.parametrize(
    "extra_chunks, missing", [(set(), {PLUGIN}), ({"7"}, set())],
    ids=["base-only", "chunk-7-installed"],
)
def test_first_missing_stage_depends_on_chunk_installation(
    extra_chunks: set[str], missing: set[str]
) -> None:
    required = set(shortest_paths(dependencies(), {"hard-game"}))
    chunks = INPUTS["staged_packages_by_chunk"]
    installed_ids = set(INPUTS["installed_chunk_ids"]) | extra_chunks
    cooked = set(INPUTS["cooked_packages"])
    staged = set().union(*chunks.values())
    installed = set().union(*(chunks[chunk] for chunk in installed_ids))

    assert BASE in installed  # An installed namesake does not satisfy the plugin edge.
    assert {chunk for chunk, packages in chunks.items() if PLUGIN in packages} == {"7"}
    assert {
        "cook": required - cooked,
        "staging": required - staged,
        "installation": required - installed,
    } == {"cook": set(), "staging": set(), "installation": missing}
