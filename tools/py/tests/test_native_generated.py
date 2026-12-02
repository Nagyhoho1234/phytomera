"""Generated contract tests against the installed production native binary."""
import ctypes as ct
import json
import os
import shutil
from pathlib import Path

import pytest

from cropsim_tools import native_abi as abi
from cropsim_tools.bindgen import generate
from cropsim_tools.common import repo_root
from cropsim_tools.ensemble import invoke, native_cli

ROOT = repo_root()
DLL = ROOT / "out/install/msvc/Release/bin/cropsim_native.dll"


def test_generated_bindings_are_current():
    clang = shutil.which("clang") or r"C:\Program Files\LLVM\bin\clang.exe"
    if not Path(clang).is_file():
        pytest.skip("Clang not installed")
    for path, content in generate(ROOT, clang).items():
        assert path.read_text(encoding="utf-8") == content, f"Regenerate {path}"


@pytest.mark.parametrize("record,size", [(abi.cs_scan_point, 40), (abi.cs_vertex, 32), (abi.cs_buffer_view, 32),
                                         (abi.cs_mesh_request, 40), (abi.cs_mesh_view, 72), (abi.cs_context_desc, 32)])
def test_x64_abi_layout(record, size):
    assert ct.sizeof(record) == size


@pytest.mark.skipif(os.name != "nt" or not DLL.exists(), reason="Installed Windows production native binary required")
def test_generated_abi_lifecycle_cli_agreement_and_leases(tmp_path):
    ct.windll.kernel32.SetErrorMode(0x8003)
    lib = abi.bind(ct.CDLL(str(DLL)))
    context, sim = ct.c_void_p(), ct.c_void_p()
    assert lib.cs_context_create(None, ct.byref(context)) == 0
    spec = {"template": str(ROOT / "data/crops/maize/maize.yaml"), "variant": "B", "seed": 42}
    try:
        assert lib.cs_sim_create(context, json.dumps(spec).encode(), ct.byref(sim)) == 0
        assert lib.cs_sim_run_to(sim, -1) == 0
        day = ct.c_int32()
        assert lib.cs_sim_current_day(sim, ct.byref(day)) == 0
        digest = (ct.c_uint8 * 16)()
        assert lib.cs_sim_state_hash(sim, day.value, digest) == 0
        path, result = tmp_path / "spec.json", tmp_path / "run.json"
        path.write_text(json.dumps(spec), encoding="utf-8")
        invoke(native_cli(), "run", str(path), "--out", str(result), "--hash-every-day")
        data = json.loads(result.read_text(encoding="utf-8"))
        assert data["last_day"] == day.value
        assert bytes(data["daily_hashes"][-1]).hex() == bytes(digest).hex()
        request = abi.cs_mesh_request(struct_size=ct.sizeof(abi.cs_mesh_request), day=day.value, lod=1, frame=1, organ_group_mask=2**64 - 1)
        view = abi.cs_mesh_view(struct_size=ct.sizeof(abi.cs_mesh_view))
        assert lib.cs_sim_get_mesh(sim, ct.byref(request), ct.byref(view)) == 0
        try:
            assert view.vertex_count > 0 and view.index_count > 0
            assert view.indices[0] < view.vertex_count
        finally:
            lib.cs_lease_release(context, view.lease)
    finally:
        if sim:
            lib.cs_sim_destroy(sim)
        lib.cs_context_destroy(context)
