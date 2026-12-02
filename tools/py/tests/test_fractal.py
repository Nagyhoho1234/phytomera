import itertools

import pytest

from cropsim_tools.fractal import descriptors, read_points


@pytest.mark.parametrize("dimension", [1, 2, 3])
def test_analytic_line_plane_cube_dimensions(dimension):
    points = [tuple(p) + (0,) * (3 - dimension) for p in itertools.product(range(33), repeat=dimension)]
    result = descriptors(points, (2, 4, 8, 16))
    assert result["dimension_estimate"] == pytest.approx(dimension)
    assert result["fit_r2"] == pytest.approx(1)


def test_translation_and_uniform_scale_leave_box_slope_unchanged():
    points = [(i, i * i, 0) for i in range(50)]
    first = descriptors(points)
    second = descriptors([(3 * x + 7, 3 * y - 10, 3 * z + 4) for x, y, z in points])
    assert first["dimension_estimate"] == pytest.approx(second["dimension_estimate"])
    assert [r["mass_lacunarity"] for r in first["scales"]] == [r["mass_lacunarity"] for r in second["scales"]]


def test_degenerate_points_have_zero_slope_and_undefined_fit():
    result = descriptors([(1, 1, 1)] * 5, (2, 4))
    assert result["dimension_estimate"] == 0 and result["fit_r2"] is None
    assert result["scales"][0]["mass_lacunarity"] == 8


@pytest.mark.parametrize("points,scales", [([], (2, 4)), ([(float("nan"), 0, 0)], (2, 4)), ([(0, 0)], (2, 4)), ([(0, 0, 0)], (4, 2)), ([(0, 0, 0)], (2, 2))])
def test_invalid_point_or_scale_input(points, scales):
    with pytest.raises(ValueError):
        descriptors(points, scales)


def test_ply_reader_preserves_property_order_and_ignores_faces(tmp_path):
    path = tmp_path / "sample.ply"
    path.write_text("ply\nformat ascii 1.0\nelement vertex 2\nproperty double z\nproperty double x\nproperty double y\nelement face 1\nproperty list uchar uint vertex_indices\nend_header\n3 1 2\n6 4 5\n3 0 1 0\n")
    assert list(read_points(path)) == [(1, 2, 3), (4, 5, 6)]


def test_ply_reader_rejects_missing_property_declaration(tmp_path):
    path = tmp_path / "invalid.ply"
    path.write_text("ply\nformat ascii 1.0\nelement vertex 1\nproperty double x\nproperty double y\nproperty double z\nend_header\n1 2 3 4\n")
    with pytest.raises(ValueError, match="field count"):
        list(read_points(path))
