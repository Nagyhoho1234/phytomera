"""Finite-scale point-cloud box counts and mass lacunarity, with explicit grid conventions."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path


def descriptors(points, scales=(2, 4, 8, 16, 32, 64)):
    """Fixed enclosing cube; empty boxes included in mass lacunarity.

    Regression is a finite-sample descriptor, not proof of mathematical fractality.
    The result depends on sampling density, scale range and grid origin.
    """
    points = [tuple(float(v) for v in point) for point in points]
    if not points or any(len(p) != 3 or not all(math.isfinite(v) for v in p) for p in points):
        raise ValueError("Provide nonempty finite 3D points")
    scales = tuple(scales)
    if len(scales) < 2 or any(type(n) is not int or n < 2 or n > 1_000_000 for n in scales) or sorted(set(scales)) != list(scales):
        raise ValueError("Provide at least two strictly increasing integer grid resolutions in [2,1000000]")
    origin = tuple(min(p[d] for p in points) for d in range(3))
    side = max(max(p[d] for p in points) - origin[d] for d in range(3))
    if not math.isfinite(side):
        raise ValueError("Coordinate extent overflows finite precision")
    rows = []
    for n in scales:
        counts = Counter(tuple(min(n - 1, max(0, int((p[d] - origin[d]) / side * n))) if side else 0 for d in range(3)) for p in points)
        rows.append({"resolution": n, "box_size": side / n, "occupied": len(counts), "total_boxes": n**3,
                     "mass_lacunarity": n**3 * sum(c * c for c in counts.values()) / len(points)**2})
    x, y = [math.log(n) for n in scales], [math.log(r["occupied"]) for r in rows]
    xm, ym = sum(x) / len(x), sum(y) / len(y)
    slope = sum((a - xm) * (b - ym) for a, b in zip(x, y, strict=True)) / sum((a - xm)**2 for a in x)
    residual = sum((b - ym - slope * (a - xm))**2 for a, b in zip(x, y, strict=True))
    total = sum((b - ym)**2 for b in y)
    return {"format": "cropsim-point-descriptors-1", "point_count": len(points), "origin": origin, "cube_side": side,
            "dimension_estimate": slope, "fit_r2": 1 - residual / total if total else None, "scales": rows,
            "limits": "Finite-scale occupied-box slope; not proof of fractality. Cubic grid at coordinate minima, one common axis scale. Mass lacunarity includes empty boxes and depends on point sampling and grid origin."}


def read_points(path: Path, exclude_soil=False):
    if path.suffix.lower() in {".las", ".laz"}:
        import laspy
        data = laspy.read(path)
        if exclude_soil:
            if "organ_id" not in data.point_format.extra_dimension_names:
                raise ValueError("Soil exclusion requires CropSim organ_id labels")
            mask = data.organ_id != 0
            yield from zip(data.x[mask], data.y[mask], data.z[mask], strict=True)
        else:
            yield from zip(data.x, data.y, data.z, strict=True)
        return
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if path.suffix.lower() == ".csv":
            for row in csv.DictReader(stream):
                if exclude_soil and int(row["organ_id"]) == 0:
                    continue
                yield float(row["x"]), float(row["y"]), float(row["z"])
        elif path.suffix.lower() == ".ply":
            if stream.readline().strip() != "ply" or stream.readline().strip() != "format ascii 1.0":
                raise ValueError("Only ASCII PLY supported by this reader; use LAS/LAZ for binary point sets")
            count, names, vertex = None, [], False
            for line in stream:
                fields = line.split()
                if fields[:2] == ["element", "vertex"]:
                    count, vertex = int(fields[2]), True
                elif fields[:1] == ["element"]:
                    vertex = False
                elif fields[:1] == ["property"] and vertex:
                    if fields[1] == "list":
                        raise ValueError("Vertex list properties unsupported")
                    names.append(fields[-1])
                elif fields == ["end_header"]:
                    break
            if count is None:
                raise ValueError("Missing vertex declaration")
            indices = [names.index(axis) for axis in ("x", "y", "z")]
            organ_index = names.index("organ_id") if exclude_soil else None
            for _ in range(count):
                values = stream.readline().split()
                if len(values) != len(names):
                    raise ValueError("PLY vertex field count does not match its property declarations")
                if organ_index is not None and int(values[organ_index]) == 0:
                    continue
                yield tuple(float(values[i]) for i in indices)
        else:
            raise ValueError("Point input requires CSV, ASCII PLY, LAS or LAZ")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scales", nargs="+", type=int, default=[2, 4, 8, 16, 32, 64])
    parser.add_argument("--exclude-soil", action="store_true", help="Exclude CropSim organ_id=0 soil returns; requires labels")
    args = parser.parse_args()
    try:
        result = descriptors(read_points(args.input, args.exclude_soil), args.scales)
        result["input"] = str(args.input.resolve())
        with args.input.open("rb") as source:
            result["input_sha256"] = hashlib.file_digest(source, "sha256").hexdigest()
        result["exclude_soil"] = args.exclude_soil
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    except (OSError, ValueError, KeyError, IndexError, ImportError) as error:
        parser.exit(2, f"descriptors: {error}\n")
    print(json.dumps({"ok": True, "points": result["point_count"], "dimension_estimate": result["dimension_estimate"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
