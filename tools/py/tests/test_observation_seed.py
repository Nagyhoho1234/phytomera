"""Observation seed and plant returns through the public CLI and C ABI."""

import csv
import ctypes as ct
import json
import os
import subprocess
from pathlib import Path

import pytest

from cropsim_tools import native_abi as abi

ROOT = Path(__file__).resolve().parents[3]
DAY = 60
MAX_SEED = 2**64 - 1
CS_E_BUFFER_TOO_SMALL = 12
SCANNER = {
    "positions": [[2, 0, 1], [0, 2, 1]],
    "target": [0, 0, 0.7],
    "angular_step_deg": 0.75,
    "fov_deg": 40,
    "range_noise_m": 0.003,
    "dropout": 0.2,
}


@pytest.fixture(scope="module")
def native_exe():
    path = os.environ.get("CROPSIM_NATIVE_EXE")
    if not path:
        pytest.skip("set CROPSIM_NATIVE_EXE to the native CLI under test")
    executable = Path(path).resolve()
    assert executable.is_file(), f"native CLI is missing: {executable}"
    return executable


def run_spec():
    return {"template": str(ROOT / "data/crops/tomato/tomato.yaml"), "variant": "B", "seed": 42}


def cli_scan(executable, directory, scanner_text, name):
    source = directory / "input.json"
    source.write_text(json.dumps(run_spec()), encoding="utf-8")
    config = directory / "scanner.json"
    config.write_text(scanner_text, encoding="utf-8")
    output = directory / f"{name}.csv"
    result = subprocess.run(
        [str(executable), "scan", str(source), "--day", str(DAY), "--scanner", str(config),
         "--format", "csv", "--out", str(output)],
        cwd=directory, capture_output=True, encoding="utf-8", timeout=120,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return result, output


def cs_scan_stats(lib, scanner):
    size = ct.c_size_t()
    assert lib.cs_scan_stats(scanner, None, 0, ct.byref(size)) == CS_E_BUFFER_TOO_SMALL
    buffer = ct.create_string_buffer(size.value)
    assert lib.cs_scan_stats(scanner, buffer, size.value, ct.byref(size)) == 0
    return json.loads(buffer.value)


@pytest.mark.skipif(os.name != "nt", reason="Windows production C ABI required")
def test_observation_seed_cli_api_parity_preserves_committed_plant(native_exe, tmp_path):
    legacy, legacy_path = cli_scan(native_exe, tmp_path, json.dumps(SCANNER), "legacy")
    assert legacy.returncode == 0, legacy.stderr
    assert "effective_observation_seed" not in json.loads(legacy.stdout)

    caller_seed, caller_path = cli_scan(
        native_exe, tmp_path, json.dumps(SCANNER | {"observation_seed": 42}), "caller-seed",
    )
    assert caller_seed.returncode == 0, caller_seed.stderr
    assert json.loads(caller_seed.stdout)["effective_observation_seed"] == 42
    assert caller_path.read_bytes() == legacy_path.read_bytes()

    options = SCANNER | {"observation_seed": MAX_SEED}
    cli, cli_path = cli_scan(native_exe, tmp_path, json.dumps(options), "explicit")
    assert cli.returncode == 0, cli.stderr
    metadata = json.loads(cli.stdout)
    assert metadata["effective_observation_seed"] == MAX_SEED
    assert cli_path.read_bytes() != legacy_path.read_bytes()

    lib = abi.bind(ct.CDLL(str(native_exe.with_name("cropsim_native.dll"))))
    ctx, sim, scanner, job = (ct.c_void_p() for _ in range(4))
    assert lib.cs_context_create(None, ct.byref(ctx)) == 0
    try:
        assert lib.cs_sim_create(ctx, json.dumps(run_spec()).encode(), ct.byref(sim)) == 0
        assert lib.cs_sim_run_to(sim, DAY) == 0
        saved_before = tmp_path / "before.json"
        saved_after = tmp_path / "after.json"
        before, after = (ct.c_uint8 * 16)(), (ct.c_uint8 * 16)()
        assert lib.cs_sim_state_hash(sim, DAY, before) == 0
        assert lib.cs_bundle_save(sim, str(saved_before).encode(), None) == 0
        assert lib.cs_scan_create(ctx, json.dumps(options).encode(), ct.byref(scanner)) == 0
        assert "effective_observation_seed" not in cs_scan_stats(lib, scanner)
        assert lib.cs_scan_run(scanner, sim, DAY, 1, ct.byref(job)) == 0
        assert lib.cs_job_wait(job, 30000) == 0
        stats = cs_scan_stats(lib, scanner)
        assert stats["effective_observation_seed"] == MAX_SEED
        assert stats["point_count"] == metadata["point_count"] > 0
        exported = tmp_path / "native.csv"
        assert lib.cs_export_cloud(scanner, str(exported).encode(), b"csv") == 0
        assert exported.read_bytes() == cli_path.read_bytes()
        assert lib.cs_sim_state_hash(sim, DAY, after) == 0
        assert bytes(before) == bytes(after)
        assert lib.cs_bundle_save(sim, str(saved_after).encode(), None) == 0
        assert saved_before.read_bytes() == saved_after.read_bytes()
    finally:
        if job:
            lib.cs_job_destroy(job)
        if scanner:
            lib.cs_scan_destroy(scanner)
        if sim:
            lib.cs_sim_destroy(sim)
        lib.cs_context_destroy(ctx)

    bundle = json.loads(saved_before.read_text(encoding="utf-8"))
    organ_types = {organ["id"]: organ["type"] for organ in bundle["frames"][DAY]["organs"]}
    classes = {"stem": 1, "leaf": 2, "root": 3, "flower": 4, "fruit": 5, "cotyledon": 11, "inflorescence": 14}
    with cli_path.open(encoding="utf-8", newline="") as stream:
        points = list(csv.DictReader(stream))
    assert len(points) == metadata["point_count"]
    assert any(point["organ_class"] == "2" for point in points)
    for point in points:
        assert int(point["day"]) == DAY
        assert int(point["organ_class"]) == classes[organ_types[int(point["organ_id"])]]


@pytest.mark.parametrize("value", ["true", "-1", "0.0", "1.5", '"42"', "null", "18446744073709551616", "1e309"])
def test_observation_seed_cli_rejects_noncanonical_values(native_exe, tmp_path, value):
    scanner_text = f'{{"observation_seed": {value}}}'
    result, output = cli_scan(native_exe, tmp_path, scanner_text, "rejected")
    assert result.returncode == 2, result.stderr
    assert "/observation_seed" in result.stderr
    assert not output.exists()
