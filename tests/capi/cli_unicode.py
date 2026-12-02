"""Exercise actual Unicode argv paths, not just filenames embedded in JSON."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

def run(exe, *args):
    p = subprocess.run([exe, *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    assert p.returncode == 0, (args, p.returncode, p.stdout, p.stderr)
    return p

exe, template = sys.argv[1:]
with tempfile.TemporaryDirectory(prefix="cropsim_unicode_") as temp:
    directory = Path(temp) / "árvíztűrő_测试"
    directory.mkdir()
    spec = directory / "futtatás_测试.json"
    spec.write_text(json.dumps({"template": template, "paramset": "calypso", "seed": 42}), encoding="utf-8")
    bundle = directory / "eredmény_测试.csrun"
    run(exe, "run", spec, "--days", 30, "--out", bundle)
    assert json.loads(bundle.read_text(encoding="utf-8"))["last_day"] == 30
    mesh = directory / "háló_测试.obj"
    run(exe, "mesh", bundle, "--day", 30, "--out", mesh)
    assert mesh.read_text().startswith("# CropSim")
    metrics = directory / "mérések_测试.csv"
    run(exe, "metrics", bundle, "--csv", metrics)
    assert len(metrics.read_text().splitlines()) == 32
    scanner = directory / "szkenner_测试.json"
    scanner.write_text(json.dumps({"angular_step_deg": 5, "fov_deg": 30}), encoding="utf-8")
    points = directory / "pontok_测试.csv"
    run(exe, "scan", bundle, "--day", 30, "--scanner", scanner, "--format", "csv", "--out", points)
    assert points.read_text().startswith("x,y,z,intensity,organ_id,organ_class,day")
print("Unicode CLI input, bundle, mesh, scanner, metrics and point export passed")
