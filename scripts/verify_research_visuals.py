"""Check rendered Research frames and package the revised Windows viewer."""

import argparse
import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import time

import verify_w4_research_viewer as prior

DEMO = "examples/research/ctrlplant-ref-d1s1-dat80-depth1.csrun.gz"
DEMO_SHA = "c5d75d24ae15394bf9718b0a2fa11c3193ed8801d20fa63ae0a06290c5fc5c91"
PAYLOAD_SHA = "b9d580b2090560f6e1e8fe0a226deb00fe45f3c3dedf9adeaf2f67c4105c19e8"
FIXTURES = Path("tests/data/single_plant/research")


def stage(package, revision):
    """Reuse the previous package manifest and keep its accepted DAT 1 example."""
    demo = FIXTURES / Path(DEMO).name
    prior.require(prior.file_sha256(demo) == DEMO_SHA, "Unexpected stored demo digest")
    prior.require(prior.sha256(prior.payload_of(demo.read_bytes())) == PAYLOAD_SHA, "Unexpected decoded demo digest")
    prior.stage_package(argparse.Namespace(package=package, backend="IL2CPP", source_revision=revision,
                                           sample=FIXTURES / Path(prior.SAMPLE).name))
    shutil.copyfile(demo, package / DEMO)
    (package / "README.md").write_text(f"""# CropSim Research for Windows x64

1. Open CropSim.exe alongside its adjacent files and data directories.
2. Select Open Research runs.
3. Select Open 80-day tomato example if the archive has not already loaded. It contains 81 plant states from transplant through DAT 80.
4. Scrub or play the DAT timeline. Drag the plant to orbit and scroll to zoom.
5. Use Import settings to view other local native W4 .csrun and .csrun.gz files.
6. Select Back to simulation to return to the simulator.

The demo at {DEMO} is the accepted depth-1 CTRLPLANT-REF-D1S1 record from native
revision 93eee1d7aa49. It models structural dry matter under declared forcing.
Fruit symbols represent structural dry mass on a display scale. Windows x64 IL2CPP
build from source {revision}, using Unity 6000.3.28f1. PACKAGE_SHA256.json identifies
each shipped file by SHA-256 and length.
""", encoding="utf-8")
    manifest = prior.read_json(package / prior.PACKAGE_MANIFEST)
    manifest["files"] = prior.payload_identity(package)
    prior.write_json(package / prior.PACKAGE_MANIFEST, manifest)
    return prior.check_package(package, Path("data"), "il2cpp")


def smoke(package, inputs, output):
    """Run the changed workflow and read back its exported fields against native JSON."""
    identity = prior.check_package(package, Path("data"), "il2cpp")
    output.mkdir(parents=True, exist_ok=False)
    prior.write_json(output / "package.json", identity)
    demo = package / DEMO
    fixtures = {key: Path(item["path"]) for key, item in prior.read_json(inputs).items()}
    env = {key: value for key, value in os.environ.items() if not key.startswith("CROPSIM_")}
    exe = package / "CropSim.exe"
    cases = (
        ("demo-transplant", (demo,), 0, 0),
        ("demo-before-thinning", (demo,), 27, 0),
        ("demo-after-thinning", (demo,), 28, 0),
        ("demo-endpoint", (demo,), 80, 0),
        ("comparison", (demo, fixtures["lod-full"]), 80, 0),
        ("opening-comparison", (fixtures["ref-prefix"], demo), 0, 0),
        ("older-fine-prefix", (package / prior.SAMPLE,), 1, 0),
        ("native-plant-prefix", (fixtures["plant-prefix"],), 25, 0),
        ("incompatible", (fixtures["plant-prefix"], demo), 25, 20),
        ("out-of-range", (demo,), 81, 20),
    )
    verdicts = []
    for name, paths, day, expected in cases:
        folder = output / name
        folder.mkdir()
        log = folder / "player.log"
        command = [str(exe), "-batchmode", "-researchA", str(paths[0]), "-researchDay", str(day),
                   "-researchExport", "-quitAfterResearch", "-output", str(folder), "-logFile", str(log)]
        if len(paths) == 2:
            command += ["-researchB", str(paths[1])]
        result = {"case": name, "command": command, "expected_exit": expected}
        start = time.monotonic()
        try:
            with (folder / "stdout-stderr.txt").open("wb") as stream:
                completed = subprocess.run(command, cwd=exe.parent, env=env, timeout=180, check=False,
                                           creationflags=subprocess.CREATE_NO_WINDOW,
                                           stdout=stream, stderr=subprocess.STDOUT)
            result["exit"] = completed.returncode
            prior.require(completed.returncode == expected, f"Exit {completed.returncode}, expected {expected}")
            if expected == 0:
                result["readback"] = prior.verify_research(folder, paths, day)
            else:
                prior.require("[CropSim]" in log.read_text(encoding="utf-8-sig") and
                              not (folder / "research_selftest.json").exists(), "Missing controlled rejection")
        except (ValueError, KeyError, OSError, subprocess.TimeoutExpired) as error:
            result["error"] = str(error)
        result["seconds"] = round(time.monotonic() - start, 3)
        verdicts.append(result)
        prior.write_json(folder / "result.json", result)
        print(f"{name}: {result.get('error', 'pass')}", flush=True)

    prior.write_json(output / "run-summary.json", verdicts)
    prior.require(not any("error" in result for result in verdicts), "Review targeted smoke failures")


def startup(package, output):
    """Observe the normal player startup via its actual first RenderTexture diagnostic."""
    prior.check_package(package, Path("data"), "il2cpp")
    output.mkdir(parents=True, exist_ok=False)
    exe = package / "CropSim.exe"
    log = output / "player.log"
    command = [str(exe), "-output", str(output / "runs"), "-logFile", str(log)]
    env = {key: value for key, value in os.environ.items() if not key.startswith("CROPSIM_")}
    window = subprocess.STARTUPINFO()
    window.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    window.wShowWindow = subprocess.SW_HIDE
    verdict = {"command": command}
    with (output / "stdout-stderr.txt").open("wb") as stream:
        process = subprocess.Popen(command, cwd=exe.parent, env=env, startupinfo=window,
                                   stdout=stream, stderr=subprocess.STDOUT)
        try:
            end = time.monotonic() + 60
            while time.monotonic() < end and process.poll() is None:
                lines = log.read_text(encoding="utf-8-sig", errors="replace").splitlines() if log.exists() else ()
                markers = [line for line in lines if line.startswith("[ResearchGeometry] Off-screen viewport rendered DAT 80 at ")]
                if markers:
                    verdict["render"] = markers[0]
                    prior.require(not any(word in markers[0].lower() for word in ("null device", "basic render", "warp", "software")),
                                  "Normal startup used a software GPU")
                    break
                time.sleep(0.25)
            prior.require("render" in verdict, f"Normal startup did not render the bundled DAT 80 plant. See {log}")
        finally:
            verdict["exit_before_stop"] = process.poll()
            if process.poll() is None:
                process.terminate()
            verdict["exit_after_stop"] = process.wait(15)
            prior.write_json(output / "result.json", verdict)
    print(verdict["render"])


def rendered_frames(output):
    import numpy as np
    from PIL import Image

    def pixels(path):
        with Image.open(path) as image:
            return np.asarray(image.convert("RGB"))

    def luminance(rgb):
        srgb = np.asarray(rgb, dtype=np.float64) / 255
        linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
        return linear @ np.array([0.2126, 0.7152, 0.0722])

    def crop(image, bounds, panel):
        scale_x = image.shape[1] / panel["width"]
        scale_y = image.shape[0] / panel["height"]
        x = round((bounds["x"] - panel["x"]) * scale_x)
        y = round((bounds["y"] - panel["y"]) * scale_y)
        width = round(bounds["width"] * scale_x)
        height = round(bounds["height"] * scale_y)
        prior.require(x >= 0 and y >= 0 and x + width <= image.shape[1] + 1 and
                      y + height <= image.shape[0] + 1, f"Out-of-panel element: {bounds}")
        return image[y : y + height, x : x + width]

    def contrast(frame, image, selector):
        control = next(row for row in frame["controls"] if row["name"] == selector)
        tile = crop(image, control["bounds"], frame["panel"])[4:-4, 6:-6]
        prior.require(tile.size > 0, f"Empty control bounds for {selector}")
        colors, counts = np.unique(tile.reshape(-1, 3), axis=0, return_counts=True)
        background = colors[counts.argmax()]
        bg = float(luminance(background))
        lum = luminance(colors)
        ratios = (np.maximum(lum, bg) + 0.05) / (np.minimum(lum, bg) + 0.05)
        # Compare actual rendered colors recurring in a label and its uniform backing.
        foreground = counts >= 5
        ratio = float(np.max(ratios[foreground]))
        return {"selector": selector, "enabled": control["enabled"], "focused": control["focused"],
                "background_rgb": background.tolist(),
                "foreground_rgb": colors[foreground][ratios[foreground].argmax()].tolist(),
                "contrast": round(ratio, 3)}

    controls = {
        "1280x720-welcome": ("research-load-example", "close-research"),
        "1280x720-focused": ("research-load-example",),
        "1280x720-dat0": ("research-previous-day", "research-play"),
        "1280x720-dat80": ("research-next-day", "research-play"),
        "1920x1080-dat80": ("research-next-day", "research-play"),
        "960x720-dat80": ("research-next-day", "research-play"),
    }
    names = [*controls, "1280x720-dat27", "1280x720-dat28", "1280x720-dat27-reverse",
             "1280x720-dat80-orbit-zoom", "1280x720-load-dat27", "1280x720-load-dat28", "1280x720-load-dat80"]
    results = {}
    for name in names:
        frame = prior.read_json(output / f"{name}.json")
        image = pixels(output / f"{name}.png")
        prior.require(image.shape[:2] == (frame["height"], frame["width"]), f"{name}: render target size")
        entry = {"vertices": frame["vertices"], "projected_minimum": frame["minimum"],
                 "projected_maximum": frame["maximum"], "controls": []}
        if frame["vertices"]:
            view = crop(image, frame["viewport"], frame["panel"])
            plant = pixels(output / f"{name}-plant.png")
            # Green surfaces must survive both camera rasterisation and UI composition.
            def leaf_count(rgb):
                values = rgb.astype(np.int16)
                r, g, b = np.moveaxis(values, -1, 0)
                return int(np.count_nonzero((g >= 45) & (g >= r + 12) & (g >= b + 12)))

            for channel, graphic in (("camera", plant), ("composited_ui", view)):
                count = leaf_count(graphic)
                prior.require(count >= 100, f"{name}: only {count} visible green pixels in {channel}")
                entry[f"{channel}_leaf_pixels"] = count
        for selector in controls.get(name, ()):
            result = contrast(frame, image, selector)
            if name == "1280x720-focused":
                prior.require(result["focused"], "Primary example control did not retain focus")
                active = next(item for item in frame["controls"] if item["name"] == selector)
                prior.require(active["borderWidth"] >= 2, "Primary example control has no 2px focus ring")
                normal = pixels(output / "1280x720-welcome.png")
                bounds = active["bounds"]
                focused_tile = crop(image, bounds, frame["panel"])
                normal_tile = crop(normal, bounds, frame["panel"])
                prior.require(np.count_nonzero(np.any(focused_tile != normal_tile, axis=2)) >= 30,
                              "Focus indicator did not change rendered pixels")
            if selector in ("research-next-day", "research-previous-day"):
                prior.require(not result["enabled"], f"{name}: endpoint control is enabled")
            # Keep disabled text readable too, even though WCAG exempts disabled controls.
            prior.require(result["contrast"] >= 4.5, f"{name}: {selector} contrast {result['contrast']}:1")
            entry["controls"].append(result)
        results[name] = entry
    before = results["1280x720-dat27"]
    reverse = results["1280x720-dat27-reverse"]
    prior.require(before["vertices"] == reverse["vertices"] and
                  before["projected_minimum"] == reverse["projected_minimum"] and
                  before["projected_maximum"] == reverse["projected_maximum"], "Reverse scrub geometry mismatch")
    prior.require(prior.file_sha256(output / "1280x720-dat27-plant.png") ==
                  prior.file_sha256(output / "1280x720-dat27-reverse-plant.png"), "Reverse scrub raster mismatch")
    prior.require(prior.file_sha256(output / "1280x720-load-dat27-plant.png") !=
                  prior.file_sha256(output / "1280x720-load-dat28-plant.png"), "Thinning transition raster did not change")
    prior.require(results["1280x720-dat0"]["vertices"] < results["1280x720-dat80"]["vertices"],
                  "Mature plant draw must contain more geometry than the transplant")
    prior.write_json(output / "rendered-acceptance.json", results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    package = actions.add_parser("package")
    package.add_argument("--package", type=Path, required=True)
    package.add_argument("--revision", required=True)
    player = actions.add_parser("smoke")
    for option in ("package", "inputs", "output"):
        player.add_argument(f"--{option}", type=Path, required=True)
    launch = actions.add_parser("startup")
    for option in ("package", "output"):
        launch.add_argument(f"--{option}", type=Path, required=True)
    visuals = actions.add_parser("frames")
    visuals.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "package":
        print(stage(args.package.resolve(), args.revision))
    elif args.action == "smoke":
        smoke(args.package.resolve(), args.inputs, args.output.resolve())
    elif args.action == "startup":
        startup(args.package.resolve(), args.output.resolve())
    else:
        rendered_frames(args.output)


if __name__ == "__main__":
    if os.name == "nt":
        ctypes.windll.kernel32.SetErrorMode(0x8003)
    main()
