"""Check affine calibration with strictly separate fit and control examples."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/sensor_data_calibration.py"
SAMPLE = (ROOT / "assets/measurements.csv").read_bytes()
HEADER = b"id,split,raw,raw_unit,reference,reference_unit\n"


def run_cli(
    cwd: Path, data: bytes = SAMPLE, tolerance: str = "0.5"
) -> subprocess.CompletedProcess[str]:
    """Run the CLI without changing the retained calibration data."""
    assert SCRIPT.is_file(), f"Missing CLI: {SCRIPT}"
    path = cwd / "sample.csv"
    path.write_bytes(data)
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, path, "--tolerance", tolerance],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert list(cwd.iterdir()) == [path] and path.read_bytes() == data
    return result


def test_calibration_reports_signed_errors_and_inclusive_tolerance(
    tmp_path: Path,
) -> None:
    result = run_cli(tmp_path)
    assert result.returncode == 0 and not result.stderr
    report = json.loads(result.stdout)
    assert (report["raw_unit"], report["reference_unit"]) == ("count", "degC")
    assert report["fit_rows"] == 3 and report["fit_range"] == [100, 300]
    assert report["gain"] == pytest.approx(0.1) and report["offset"] == pytest.approx(
        -10
    )
    assert report["checks"] == [
        {"id": "C1", "estimate": 5, "error": -0.25, "extrapolated": False},
        {"id": "C2", "estimate": 15, "error": 0.5, "extrapolated": False},
    ]
    assert report["max_abs_error"] == 0.5 and report["tolerance"] == 0.5
    assert report["within_tolerance"] is True


@pytest.mark.parametrize(
    ("tolerance", "passed"), [("0.5", True), ("0.49999999999999999999", False)]
)
def test_decimal_boundary_is_exact(tmp_path: Path, tolerance: str, passed: bool) -> None:
    data = HEADER + b"a,fit,100,x,0,y\nb,fit,300,x,20,y\nc,check,161,x,5.6,y\n"
    result = run_cli(tmp_path, data, tolerance)
    assert result.returncode == 0 and not result.stderr
    report = json.loads(result.stdout)
    assert report["max_abs_error"] == 0.5
    assert report["within_tolerance"] is passed


def test_control_outlier_must_not_refit_the_line(tmp_path: Path) -> None:
    result = run_cli(tmp_path, SAMPLE.replace(b"14.5", b"1000"))
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["gain"] == pytest.approx(0.1) and report["offset"] == pytest.approx(
        -10
    )
    assert report["within_tolerance"] is False and report["max_abs_error"] == 985


def test_negative_slope_and_out_of_range_control(tmp_path: Path) -> None:
    data = HEADER + b"a,fit,0,V,5,mm\nb,fit,2,V,1,mm\nc,check,3,V,-1,mm"
    result = run_cli(tmp_path, data, "0")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["gain"] == -2 and report["offset"] == 5
    assert report["checks"][0]["extrapolated"] is True
    assert report["max_abs_error"] == 0


def test_least_squares_uses_all_fit_rows_not_only_endpoints(tmp_path: Path) -> None:
    data = HEADER + b"a,fit,0,x,0,y\nb,fit,1,x,4,y\nc,fit,2,x,2,y\nd,check,0,x,1,y"
    result = run_cli(tmp_path, data)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["gain"] == pytest.approx(1) and report["offset"] == pytest.approx(1)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        HEADER,
        SAMPLE.replace(b"check", b"fit"),
        SAMPLE.replace(b"fit", b"check"),
        SAMPLE.replace(b"C1,check", b"F1,check"),
        SAMPLE.replace(b"C1,check", b",check"),
        SAMPLE.replace(b"C1,check", b"C1,hold"),
        SAMPLE.replace(b"count", b"mV", 1),
        SAMPLE.replace(b"degC", b"K", 1),
        SAMPLE.replace(b"count", b" "),
        SAMPLE.replace(b"5.25", b"NaN"),
        SAMPLE.replace(b"14.5", b"Inf"),
        SAMPLE.replace(b"100,", b"1e500,"),
        SAMPLE.replace(b"200,", b"100,").replace(b"300,", b"100,"),
        SAMPLE + b"broken",
        SAMPLE + b"\xff",
        SAMPLE.replace(b"F1", b"\x00"),
        HEADER + b"a,fit,0,x,0,y\nb,check,1,x,1,y",
    ],
)
def test_bad_measurements_never_produce_partial_coefficients(
    tmp_path: Path, data: bytes
) -> None:
    result = run_cli(tmp_path, data)
    assert result.returncode == 2 and not result.stdout and result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "tolerance", ["-1", "NaN", "Inf", "invalid", "1e-50000000", "1e50000000", "1/2", "_5", "5.__25"]
)
def test_tolerance_requires_a_finite_nonnegative_number(
    tmp_path: Path, tolerance: str
) -> None:
    result = run_cli(tmp_path, SAMPLE, tolerance)
    assert (
        result.returncode == 2
        and not result.stdout
        and "Traceback" not in result.stderr
    )
