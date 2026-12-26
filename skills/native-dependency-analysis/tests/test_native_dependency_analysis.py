"""Exercise native dependency checks against inert manifests from a separate cwd."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "native_dependency_analysis.py"


def run(
    cwd: Path, imports: Path, package: Path, *options: str
) -> subprocess.CompletedProcess[str]:
    """Run the helper, not the module named in an export."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *options, imports, package],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )


def compare(
    cwd: Path, imports: list[dict[str, str]], provides: list[str]
) -> dict[str, Any]:
    """Check that the command reads just the two supplied files."""
    data = {
        "imports.json": {"target": "linux-x64", "module": "map.so", "imports": imports},
        "package.json": {"target": "linux-x64", "provides": provides},
    }
    for name, doc in data.items():
        (cwd / name).write_text(json.dumps(doc), encoding="utf-8")
    result = run(cwd, Path("imports.json"), Path("package.json"))
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == {
        name: json.dumps(doc).encode() for name, doc in data.items()
    }
    return json.loads(result.stdout)


def test_example_separates_package_gaps_from_unknown_system_state(
    tmp_path: Path,
) -> None:
    assets = ROOT / "assets"
    result = run(tmp_path, assets / "imports.json", assets / "package.json")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "target": "linux-x64",
        "module": "libroute.so",
        "matched": ["libgrid.so.1"],
        "missing_from_package": ["libink.so.2"],
        "system_unverified": ["libc.so.6"],
        "unknown_provider": ["libweather.so"],
    }


def test_exact_names_only_and_no_host_lookup(tmp_path: Path) -> None:
    imports = [
        {"name": "texture.so.1", "source": "package"},
        {"name": "alpha.so", "source": "package"},
        {"name": "libc.so.6", "source": "unknown"},
        {"name": "@rpath/view.dylib", "source": "unknown"},
        {"name": "imports.json", "source": "package"},
    ]
    report = compare(tmp_path, imports, ["texture.so.2", "Alpha.so", "view.dylib"])
    assert report["matched"] == report["system_unverified"] == []
    assert report["missing_from_package"] == [
        "alpha.so",
        "imports.json",
        "texture.so.1",
    ]
    assert report["unknown_provider"] == ["@rpath/view.dylib", "libc.so.6"]


def test_package_presence_does_not_require_a_known_provider(tmp_path: Path) -> None:
    report = compare(tmp_path, [{"name": "A", "source": "unknown"}], ["A", "extra"])
    assert report["matched"] == ["A"] and report["unknown_provider"] == []


def test_no_direct_imports_is_a_valid_observation(tmp_path: Path) -> None:
    report = compare(tmp_path, [], [])
    assert not any(
        report[key]
        for key in (
            "matched",
            "missing_from_package",
            "system_unverified",
            "unknown_provider",
        )
    )


@pytest.mark.parametrize(
    "rows",
    [
        None,
        ["file"],
        [{"name": "", "source": "system"}],
        [{"name": " x", "source": "package"}],
        [{"name": "x", "source": "auto"}],
        [{"name": "x"}],
        [{"name": "x", "source": "package"}, {"name": "x", "source": "system"}],
    ],
)
def test_invalid_import_rows_fail_without_partial_json(
    tmp_path: Path, rows: object
) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text(
        json.dumps({"target": "linux-x64", "module": "m", "imports": rows}),
        encoding="utf-8",
    )
    result = run(tmp_path, bad, ROOT / "assets" / "package.json")
    assert result.returncode == 2 and not result.stdout
    assert "bad.json" in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "data",
    [
        None,
        b"{",
        b"\xff",
        b"[]",
        b'{"target":"linux-x64","provides":[1]}',
        b'{"target":"linux-x64","provides":["x","x"]}',
        b'{"target":"linux-x64","provides":[],"provides":[]}',
        b'{"target":"win-arm64","provides":[]}',
    ],
)
def test_mismatched_or_invalid_package_is_not_an_empty_package(
    tmp_path: Path, data: bytes | None
) -> None:
    bad = tmp_path / "package.json"
    if data is not None:
        bad.write_bytes(data)
    result = run(tmp_path, ROOT / "assets" / "imports.json", bad)
    assert result.returncode == 2 and not result.stdout
    assert "package.json" in result.stderr and "Traceback" not in result.stderr


LLVM = ("--format", "llvm-readobj", "--target", "linux-x64")
HEADER = b"File: out/libroute.so\nFormat: elf64-x86-64\nArch: x86_64\nAddressSize: 64bit\n"


def test_llvm_needed_libs_does_not_guess_the_provider(tmp_path: Path) -> None:
    assets = ROOT / "assets"
    result = run(tmp_path, assets / "needed-libs.txt", assets / "package.json", *LLVM)
    assert result.returncode == 0 and not result.stderr, result.stderr
    assert json.loads(result.stdout) == {
        "target": "linux-x64",
        "module": "libroute.so",
        "matched": ["libgrid.so.1"],
        "missing_from_package": [],
        "system_unverified": [],
        "unknown_provider": ["libc.so.6", "libink.so.2", "libweather.so"],
    }
    assert not list(tmp_path.iterdir())


def test_llvm_explicit_empty_block_and_literal_module_label(tmp_path: Path) -> None:
    source = tmp_path / "empty.txt"
    source.write_bytes(b"\xef\xbb\xbf\n" + HEADER + b"NeededLibraries [\r\n]\r\n")
    result = run(tmp_path, source, ROOT / "assets/package.json", *LLVM)
    assert result.returncode == 0 and not result.stderr, result.stderr
    report = json.loads(result.stdout)
    assert report["module"] == "out/libroute.so"
    assert report["matched"] == report["unknown_provider"] == []


@pytest.mark.parametrize("data", [
    b"\xff", b"", HEADER, b"NeededLibraries [\n]\n", HEADER + b"NeededLibraries [\n  a.so\n",
    HEADER + b"NeededLibraries [\n  a.so\n  a.so\n]",
    HEADER + b"NeededLibraries [\n  0x1 (NEEDED) [liba.so]\n]",
    HEADER + b"NeededLibraries [\n]\n" + HEADER + b"NeededLibraries [\n]",
    HEADER + b"NeededLibraries [\n]\nSymbols [\n]",
    HEADER.replace(b"elf64-x86-64", b"COFF-x86-64") + b"NeededLibraries [\n]",
])
def test_llvm_rejects_truncated_mixed_or_ambiguous_reports(tmp_path: Path, data: bytes) -> None:
    source = tmp_path / "bad.txt"
    source.write_bytes(data)
    result = run(tmp_path, source, ROOT / "assets/package.json", *LLVM)
    assert result.returncode == 2 and not result.stdout
    assert "bad.txt" in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize("options", [(), LLVM[:2], (*LLVM[:2], "--target", "win-x64")])
def test_llvm_requires_explicit_mode_and_matching_target(tmp_path: Path, options: tuple) -> None:
    result = run(tmp_path, ROOT / "assets/needed-libs.txt", ROOT / "assets/package.json", *options)
    assert result.returncode == 2 and not result.stdout
    assert result.stderr and "Traceback" not in result.stderr
