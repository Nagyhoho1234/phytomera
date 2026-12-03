"""Verify the Windows W4 package against the independently accepted native install."""

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import struct
import subprocess
import sys
from zipfile import ZipFile

import pytest


ROOT = Path(__file__).resolve().parents[3]
NAME = "cropsim-w4-research"
ARCHIVE = f"{NAME}.zip"
SCRIPT = Path("scripts/package_w4_research.ps1")
BINARIES = {
    "bin/cropsim.exe": "ceb605f70acedb3e2f9135f93af14fa4c1a3fa34e56f450bc52570a76e8bc1cc",
    "bin/cropsim_native.dll": "e50a90a58e2f80f6dabd22d84514c81dffd106ac7025d1881b7d7001bdb66ae4",
}
EXAMPLES = {
    "a2_008_internode_v1.json",
    "a2_008_leaf_source_v1.json",
    "w4_profile_v1.json",
    "w4_light_geometry_v1.json",
    "w4_plant_v1.json",
    "w4_reliability_v1.json",
}
REFERENCE = "52a5535b105547b87d6420fd4985820874b5b521563c3383ce2d10ba034c6857"
REFINED_INPUT = "b231d2afdd27663f25b7734531203e0251c3902ee1c07c761f52a600aebc69a2"
REFINED_RESULT = "f30aa704374541d7e58a6f69e1e09e3746fca94f4e0988f8d40acea7cb2d5f35"
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows x64 package")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def files_beneath(root):
    return {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}


def powershell():
    return Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"


def command(args, cwd, env=None):
    return subprocess.run(
        [str(arg) for arg in args], cwd=cwd, env=env, capture_output=True,
        encoding="utf-8", errors="replace", timeout=120,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def package(install, output, source=ROOT):
    return command([powershell(), "-NoLogo", "-NoProfile", "-File", source / SCRIPT,
                    "-InstallDir", install, "-OutputDir", output], source)


@pytest.fixture(scope="module")
def accepted_install():
    pinned = os.environ.get("CROPSIM_W4_PACKAGE_INSTALL")
    if not pinned:
        pytest.skip("set CROPSIM_W4_PACKAGE_INSTALL to the accepted W4 verifier install")
    install = Path(pinned).resolve(strict=True)
    for path, digest in BINARIES.items():
        assert sha((install / path).read_bytes()) == digest, path
    assert (install / "share/cropsim/data").is_dir()
    return install


@pytest.fixture(scope="module")
def repeat_package(tmp_path_factory, accepted_install):
    root = tmp_path_factory.mktemp("package with spaces")
    staged_install = root / "accepted install copy"
    for path in ("bin", "share/cropsim/data"):
        shutil.copytree(accepted_install / path, staged_install / path)
    outputs = [root / "delivery one", root / "delivery two"]
    for output in outputs:
        result = package(staged_install, output)
        assert result.returncode == 0, (result.stdout, result.stderr)
    assert not list(root.glob(".w4-research-stage-*"))
    return outputs


def verify_inventory(delivery, accepted_install, moved):
    archive_path = delivery / ARCHIVE
    manifest_path = delivery / NAME / "manifest.json"
    sums = (delivery / "SHA256SUMS.txt").read_text(encoding="utf-8")
    assert sums.splitlines() == [f"{sha(archive_path.read_bytes())}  {ARCHIVE}",
                                 f"{sha(manifest_path.read_bytes())}  {NAME}/manifest.json"]
    manifest_data = manifest_path.read_bytes()
    manifest = json.loads(manifest_data)
    assert manifest["format"] == "cropsim-w4-research-package-1"
    assert manifest["platform"] == "Windows x64"
    assert manifest["configuration"] == "MSVC Release"
    assert manifest["producer"] == {"path": SCRIPT.as_posix(), "sha256": sha((ROOT / SCRIPT).read_bytes())}
    assert manifest["native"]["tested_build_commit"] == "503500591124280a19e5a4fe34ea9bf4d273f5d0"
    assert manifest["native"]["tested_build_dirty"] is False
    assert manifest["reference"]["whole_and_resumed_sha256"] == REFERENCE
    refined = manifest["reference"]["refined_control"]
    assert refined["scenario"] == "examples/research/w4_reliability_v1.json"
    assert refined["subdivision_depth"] == 4 and refined["final_day"] == 80
    assert refined["whole_sha256"] == REFINED_RESULT

    records = manifest["files"]
    expected = {record["path"]: record for record in records}
    assert len(expected) == len(records)
    assert sorted(expected) == list(expected)
    assert len({path.casefold() for path in expected}) == len(expected)
    assert set(expected) | {"manifest.json"} == files_beneath(delivery / NAME)
    sources = {path: accepted_install / path for path in BINARIES}
    data = "share/cropsim/data"
    sources.update({f"{data}/{path}": accepted_install / data / path
                    for path in files_beneath(accepted_install / data)})
    sources.update({f"LICENSES/{path}": ROOT / "LICENSES" / path
                    for path in files_beneath(ROOT / "LICENSES")})
    sources.update({"README.md": ROOT / "examples/research/package/README.md",
                    "scripts/process_errors.ps1": ROOT / "scripts/process_errors.ps1",
                    "share/cropsim/examples/single-plant/baseline.json": ROOT / "examples/single-plant/baseline.json"})
    examples = {path for path in expected if path.startswith("examples/research/")}
    assert {f"examples/research/{name}" for name in EXAMPLES} <= examples
    sources.update({path: ROOT / path for path in examples})
    assert set(expected) == set(sources)

    with ZipFile(archive_path) as bundle:
        assert bundle.testzip() is None
        assert bundle.namelist() == [f"{NAME}/{path}" for path in [*expected, "manifest.json"]]
        for item in bundle.infolist():
            path = PurePosixPath(item.filename)
            assert path.parts[0] == NAME and ".." not in path.parts
            assert "\\" not in item.filename and ":" not in item.filename
            assert item.date_time == (1980, 1, 1, 0, 0, 0)
        assert bundle.read(f"{NAME}/manifest.json") == manifest_data
        for path, record in expected.items():
            payload = bundle.read(f"{NAME}/{path}")
            assert len(payload) == record["bytes"], path
            assert sha(payload) == record["sha256"], path
            assert payload == (delivery / NAME / path).read_bytes() == sources[path].read_bytes(), path
            if path in BINARIES:
                pe_offset, = struct.unpack_from("<I", payload, 0x3c)
                assert payload[pe_offset:pe_offset + 6] == b"PE\0\0\x64\x86", path
                assert record["sha256"] == BINARIES[path]
        bundle.extractall(moved)
    extracted = moved / NAME
    assert files_beneath(extracted) == set(expected) | {"manifest.json"}
    for path, record in expected.items():
        assert sha((extracted / path).read_bytes()) == record["sha256"], path
    return extracted


def test_repeated_builds_produce_the_same_complete_package(repeat_package, accepted_install, tmp_path):
    first, second = repeat_package
    for path in (ARCHIVE, "SHA256SUMS.txt", f"{NAME}/manifest.json"):
        assert (first / path).read_bytes() == (second / path).read_bytes(), path
    verify_inventory(first, accepted_install, tmp_path / "fresh extraction")


@pytest.fixture(scope="module")
def delivery(repeat_package):
    external = os.environ.get("CROPSIM_W4_PACKAGE_ARTIFACT")
    rebuilt = repeat_package[0]
    if not external:
        return rebuilt
    shipped = Path(external).resolve(strict=True)
    for path in (ARCHIVE, "SHA256SUMS.txt", f"{NAME}/manifest.json"):
        assert (shipped / path).read_bytes() == (rebuilt / path).read_bytes(), path
    return shipped


def test_delivered_archive_runs_after_relocation(delivery, accepted_install, tmp_path):
    extracted = verify_inventory(delivery, accepted_install, tmp_path / "relocated W4 package")
    cli = extracted / "bin/cropsim.exe"
    work = tmp_path / "fresh output files"
    work.mkdir()
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("CROPSIM_")}
    system = Path(os.environ["SystemRoot"])
    env["PATH"] = os.pathsep.join(map(str, [system / "System32", system]))
    env["W4_PACKAGE_CLI"] = str(cli)
    env["W4_PACKAGE_ERROR_MODE"] = str(extracted / "scripts/process_errors.ps1")
    args_file = work / "startup arguments.json"
    env["W4_PACKAGE_ARGS"] = str(args_file)
    wrapper = ('. $env:W4_PACKAGE_ERROR_MODE; '
               '$argv = @(Get-Content -LiteralPath $env:W4_PACKAGE_ARGS -Raw | ConvertFrom-Json); '
               '& $env:W4_PACKAGE_CLI @argv; exit $LASTEXITCODE')

    def invoke(*args):
        args_file.write_text(json.dumps(list(map(str, args))), encoding="ascii")
        result = command([powershell(), "-NoLogo", "-NoProfile", "-Command", wrapper], work, env)
        assert result.returncode == 0 and not result.stderr, (args, result.stderr)
        return json.loads(result.stdout)

    examples = extracted / "examples/research"
    assert invoke("version", "--json")["git_hash"] == "503500591124"
    for suffix, experiment in [("internode", "a2_008_internode_experiment_v1"),
                               ("leaf-source", "a2_008_leaf_source_v1")]:
        payload = invoke(f"research-a2-008-{suffix}", examples / f"a2_008_{suffix.replace('-', '_')}_v1.json")
        assert payload["experiment"] == experiment

    def run(source, day, output):
        path = work / output
        invoke("run", source, "--days", day, "--hash-every-day", "--out", path)
        return path

    for source in ("w4_profile_v1.json", "w4_light_geometry_v1.json"):
        path = run(examples / source, 2, f"{source}.csrun")
        assert json.loads(path.read_bytes())["committed_day"] == 2
    scenario = examples / "w4_plant_v1.json"
    whole = run(scenario, 80, "whole.csrun")
    checkpoint = run(scenario, 25, "checkpoint.csrun")
    resumed = run(checkpoint, 80, "resumed.csrun")
    assert resumed.read_bytes() == whole.read_bytes()
    assert sha(whole.read_bytes()) == REFERENCE
    state = json.loads(whole.read_bytes())["closing_state"]
    assert len(state["organs"]) == 121
    assert sum(o["kind"] == "fruit" and o["ripe"] for o in state["organs"]) == 17

    refined = examples / "w4_reliability_v1.json"
    assert sha(refined.read_bytes()) == REFINED_INPUT
    assert json.loads(refined.read_bytes())["initial"]["subdivision_depth"] == 4
    refined_out = run(refined, 80, "depth-four.csrun")
    assert sha(refined_out.read_bytes()) == REFINED_RESULT

    legacy = extracted / "share/cropsim/examples/single-plant/baseline.json"
    legacy_out = run(legacy, 42, "legacy.csim.json")
    assert json.loads(legacy_out.read_bytes())["last_day"] == 42

    env["W4_PACKAGE_DLL"] = str(extracted / "bin/cropsim_native.dll")
    env["W4_PACKAGE_PYTHON"] = sys.executable
    code = ("import ctypes, os; dll = ctypes.WinDLL(os.environ['W4_PACKAGE_DLL']); "
            "dll.cs_abi_version.argtypes = []; dll.cs_abi_version.restype = ctypes.c_uint32; "
            "assert dll.cs_abi_version() == 1")
    script = work / "inspect ABI.py"
    script.write_text(code, encoding="ascii")
    env["W4_PACKAGE_ABI"] = str(script)
    result = command([powershell(), "-NoLogo", "-NoProfile", "-Command",
                      '. $env:W4_PACKAGE_ERROR_MODE; & $env:W4_PACKAGE_PYTHON -I $env:W4_PACKAGE_ABI; '
                      'exit $LASTEXITCODE'], work, env)
    assert result.returncode == 0, result.stderr


@pytest.fixture
def cloned_install(tmp_path, accepted_install):
    install = tmp_path / "disposable install copy"
    for path in ("bin", "share/cropsim/data"):
        shutil.copytree(accepted_install / path, install / path)
    return install


def assert_rejected(result, output, expected_error):
    assert result.returncode != 0, result.stdout
    assert expected_error.lower() in result.stderr.lower(), result.stderr
    assert not output.exists()
    assert not list(output.parent.glob(".w4-research-stage-*"))


@pytest.mark.parametrize("change, error", [
    ("missing DLL", "Missing accepted file"), ("extra DLL", "Unexpected entry"),
    ("modified executable", "SHA-256 mismatch"), ("modified data", "SHA-256 mismatch"),
    ("extra data", "SHA-256 mismatch"),
])
def test_install_tampering_does_not_publish(cloned_install, tmp_path, change, error):
    if change == "missing DLL":
        (cloned_install / "bin/cropsim_native.dll").unlink()
    elif change == "extra DLL":
        (cloned_install / "bin/unexpected.dll").write_bytes(b"not a DLL")
    elif change == "modified executable":
        with (cloned_install / "bin/cropsim.exe").open("ab") as stream:
            stream.write(b"tampered")
    elif change == "modified data":
        with (cloned_install / "share/cropsim/data/crops/tomato/tomato.yaml").open("ab") as stream:
            stream.write(b"\n# tampered\n")
    else:
        (cloned_install / "share/cropsim/data/unexpected.txt").write_text("extra", encoding="ascii")
    output = tmp_path / "unpublished delivery"
    assert_rejected(package(cloned_install, output), output, error)


def test_example_tampering_cleans_the_partially_populated_stage(accepted_install, tmp_path):
    source = tmp_path / "disposable source files"
    for folder in ("scripts", "examples/research", "examples/single-plant", "LICENSES"):
        shutil.copytree(ROOT / folder, source / folder)
    with (source / "examples/research/w4_plant_v1.json").open("ab") as stream:
        stream.write(b"\n ")
    output = tmp_path / "unpublished delivery"
    assert_rejected(package(accepted_install, output, source), output, "SHA-256 mismatch")


def test_occupied_destination_is_unchanged(accepted_install, tmp_path):
    output = tmp_path / "occupied delivery"
    output.mkdir()
    sentinel = output / "existing.txt"
    sentinel.write_bytes(b"leave this file unchanged")
    result = package(accepted_install, output)
    assert result.returncode != 0 and "already exists" in result.stderr
    assert files_beneath(output) == {sentinel.name}
    assert sentinel.read_bytes() == b"leave this file unchanged"
    assert not list(tmp_path.glob(".w4-research-stage-*"))


def test_output_cannot_be_routed_back_into_the_install(cloned_install):
    normalized = cloned_install.parent / ".." / cloned_install.parent.name / cloned_install.name / "delivery"
    assert_rejected(package(cloned_install, normalized), normalized, "outside InstallDir")


@pytest.mark.parametrize("aliased_argument", ["output", "install"])
def test_junction_to_install_cannot_bypass_output_guard(cloned_install, tmp_path, aliased_argument):
    alias = tmp_path / "junction to install"
    env = dict(os.environ, W4_PACKAGE_ALIAS=str(alias), W4_PACKAGE_TARGET=str(cloned_install))
    result = command([powershell(), "-NoLogo", "-NoProfile", "-Command",
                      'New-Item -ItemType Junction -Path $env:W4_PACKAGE_ALIAS '
                      '-Target $env:W4_PACKAGE_TARGET -ErrorAction Stop | Out-Null'], tmp_path, env)
    assert result.returncode == 0, result.stderr
    try:
        if aliased_argument == "output":
            parent = alias / "ordinary child"
            parent.mkdir()
            output = parent / "delivery"
            attempt = package(cloned_install, output)
        else:
            output = cloned_install / "delivery"
            attempt = package(alias, output)
        assert_rejected(attempt, output, "reparse-point directory")
        assert not (cloned_install / "delivery").exists()
        assert not list(cloned_install.glob(".w4-research-stage-*"))
    finally:
        alias.rmdir()
