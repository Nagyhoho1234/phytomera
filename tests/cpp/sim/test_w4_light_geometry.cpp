#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <limits>
#include <map>
#include <numbers>
#include <set>
#include <span>
#include <stdexcept>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "cropsim/sim/simulation.hpp"
#include "cropsim/sim/w4_light_geometry.hpp"
#include "cropsim/sim/w4_profile.hpp"

namespace {
using cropsim::sim::Json;
using cropsim::sim::Organ;
using cropsim::sim::Simulation;
using cropsim::sim::Vec;
using namespace cropsim::sim::w4_light_geometry_v1;
namespace profile = cropsim::sim::w4_profile_v1;

constexpr Beam overhead{{0, 0, 1}, 100};
constexpr double inf = std::numeric_limits<double>::infinity();
constexpr double largest = std::numeric_limits<double>::max();

LaminaFacet receiver(std::uint32_t leaf = 7, std::uint32_t facet = 2, double z = 0, double absorptance = .8) {
  return {leaf, facet, {0, 0, z}, {2, 0, z}, {0, 1, z}, absorptance};
}

std::vector<AbsorbedPatch> illuminate(const Scene& scene, std::span<const std::uint32_t> active,
                                      const std::vector<Beam>& beams = {overhead}) {
  const std::array intervals{beams};
  auto rows = resolve_day(scene, active, intervals);
  REQUIRE(rows.size() == 1);
  return rows.at(0);
}

void optical_near(double actual, double expected) {
  CAPTURE(actual, expected);
  CHECK(std::isfinite(actual));
  if (expected == 0) {
    CHECK(actual == 0);
  } else {
    CHECK(std::abs(actual / expected - 1) <= 2e-12);
  }
}

void ledger_near(double actual, double expected) {
  CAPTURE(actual, expected);
  CHECK(std::abs(actual - expected) <= 1e-10 + 1e-10 * std::abs(expected));
}

Json fixture(const char* name) {
  const auto root =
      std::filesystem::path(CROPSIM_GOLDEN_DIR).parent_path() / "data/single_plant/wave4/light_geometry";
  std::ifstream input(root / name);
  REQUIRE(input.is_open());
  return Json::parse(input);
}

// The radii and centres in these tests are used by an independent planar visibility oracle.
struct Rectangle {
  double xmin, xmax, ymin, ymax, z;
};

std::array<OpaqueFacet, 2> opaque_rectangle(const Rectangle& r, std::uint32_t first_id) {
  const Vec a{r.xmin, r.ymin, r.z};
  const Vec b{r.xmax, r.ymin, r.z};
  const Vec c{r.xmax, r.ymax, r.z};
  const Vec d{r.xmin, r.ymax, r.z};
  return {OpaqueFacet{first_id, a, b, c}, OpaqueFacet{first_id + 1, a, c, d}};
}

struct IntegratedLight {
  double lit_area_m2{};
  double absorbed_umol_s{};
};

IntegratedLight integrate(const Scene& scene, std::span<const AbsorbedPatch> rows) {
  REQUIRE(scene.patches().size() == rows.size());
  IntegratedLight result;
  for (std::size_t i = 0; i < rows.size(); ++i) {
    const auto& patch = scene.patches()[i];
    const auto& row = rows[i];
    CHECK(patch.leaf_id == row.leaf_id);
    CHECK(patch.patch_id == row.patch_id);
    const double absorbed = row.absorbed_par_umol_photons_m2_s;
    CHECK(absorbed >= 0);
    if (absorbed > 0) result.lit_area_m2 += patch.active_area_m2;
    result.absorbed_umol_s += patch.active_area_m2 * absorbed;
  }
  return result;
}

Json prescribed_from(const Json& geometry_bundle) {
  auto scenario = geometry_bundle.at("scenario");
  scenario.at("config").at("light_mode") = "prescribed-absorbed";
  scenario.erase("light_scene");
  scenario.at("provenance").erase("/light_scene");
  auto leaves = geometry_bundle.at("snapshots").at(0).at("source_leaves");
  for (auto& leaf : leaves) leaf.erase("active");
  scenario.at("initial")["source_leaves"] = leaves;
  REQUIRE(scenario.at("days").size() == geometry_bundle.at("days").size());
  for (std::size_t day = 0; day < scenario.at("days").size(); ++day) {
    auto intervals = Json::array();
    for (const auto& observed : geometry_bundle.at("days").at(day).at("intervals")) {
      auto patches = Json::array();
      for (const auto& patch : observed.at("patches")) {
        patches.push_back({{"leaf_id", patch.at("leaf_id")},
                           {"patch_id", patch.at("patch_id")},
                           {"absorbed_par_umol_photons_m2_s", patch.at("absorbed_par_umol_photons_m2_s")}});
      }
      intervals.push_back({{"start_hour", observed.at("start_hour")},
                           {"end_hour", observed.at("end_hour")},
                           {"patches", std::move(patches)}});
    }
    scenario.at("days").at(day).at("intervals") = std::move(intervals);
  }
  return scenario;
}
} // namespace

TEST_CASE("W4 light geometry uses one-sided area, normal beam flux and cosine incidence", "[w4-light]") {
  const std::array active{std::uint32_t{7}};
  const std::array intervals{std::vector<Beam>{overhead}, std::vector<Beam>{{{std::sqrt(3.0), 0, 1}, 100}},
                             std::vector<Beam>{{{1, 0, 0}, 100}}, std::vector<Beam>{{{0, 0, -4}, 100}},
                             std::vector<Beam>{}};
  for (const bool reverse : {false, true}) {
    auto facet = receiver();
    if (reverse) std::swap(facet.b_m, facet.c_m);
    for (const double a : {0.0, .8, 1.0}) {
      CAPTURE(reverse, a);
      facet.par_absorptance = a;
      const auto scene = build_scene(std::array{facet}, {}, 0);
      REQUIRE(scene.patches().size() == 1);
      CHECK(scene.patches().front().patch_id == 1);
      CHECK(scene.patches().front().facet_id == 2);
      CHECK(scene.patches().front().child_path == 0);
      optical_near(scene.patches().front().active_area_m2, 1);
      optical_near(scene.hit_resolution_m(), 128 * std::numeric_limits<double>::epsilon());
      const auto rows = resolve_day(scene, active, intervals);
      const std::array expected{100 * a, 50 * a, 0.0, 100 * a, 0.0};
      REQUIRE(rows.size() == expected.size());
      for (std::size_t j = 0; j < expected.size(); ++j) {
        CAPTURE(j);
        REQUIRE(rows.at(j).size() == 1);
        optical_near(rows.at(j).front().absorbed_par_umol_photons_m2_s, expected.at(j));
        optical_near(integrate(scene, rows.at(j)).absorbed_umol_s * 3600, expected.at(j) * 3600);
      }
    }
  }
}

TEST_CASE("W4 light geometry excludes only the receiver and resolves close layers and edges", "[w4-light]") {
  const std::array active{std::uint32_t{7}};
  for (double spacing : {.1, 0x1p-35}) {
    CAPTURE(spacing);
    const auto lower = receiver();
    const auto upper = receiver(7, 8, spacing);
    const auto stacked = build_scene(std::array{upper, lower}, {}, 0);
    CHECK(stacked.hit_resolution_m() < spacing);
    const auto rows = illuminate(stacked, active);
    REQUIRE(rows.size() == 2);
    CHECK(stacked.patches()[0].facet_id == 2);
    CHECK(stacked.patches()[1].facet_id == 8);
    CHECK(rows.at(0).absorbed_par_umol_photons_m2_s == 0);
    optical_near(rows.at(1).absorbed_par_umol_photons_m2_s, 80);

    auto shifted = upper;
    for (auto* p : {&shifted.a_m, &shifted.b_m, &shifted.c_m}) p->x += 3;
    const auto unobstructed = illuminate(build_scene(std::array{shifted, lower}, {}, 0), active);
    optical_near(unobstructed.at(0).absorbed_par_umol_photons_m2_s, 80);
    optical_near(unobstructed.at(1).absorbed_par_umol_photons_m2_s, 80);
  }

  const auto lower = receiver();
  const auto other_leaf = receiver(8, 8, .1, 0);
  const auto canopy = build_scene(std::array{other_leaf, lower}, {}, 0);
  const std::array both{std::uint32_t{8}, std::uint32_t{7}};
  const auto shade = illuminate(canopy, both);
  REQUIRE(shade.size() == 2);
  CHECK(shade.at(0).absorbed_par_umol_photons_m2_s == 0);
  CHECK(shade.at(1).absorbed_par_umol_photons_m2_s == 0);
  const auto after_event = illuminate(canopy, active);
  REQUIRE(after_event.size() == 1);
  CHECK(after_event.at(0).leaf_id == 7);
  optical_near(after_event.at(0).absorbed_par_umol_photons_m2_s, 80);
  CHECK(illuminate(canopy, {}).empty());

  const std::array back{OpaqueFacet{1, {0, 0, -.1}, {2, 0, -.1}, {0, 1, -.1}}};
  const auto behind = build_scene(std::array{lower}, back, 0);
  optical_near(illuminate(behind, active).at(0).absorbed_par_umol_photons_m2_s, 80);
  CHECK(illuminate(behind, active, {{{0, 0, -1}, 100}}).at(0).absorbed_par_umol_photons_m2_s == 0);

  // Its centroid (1/4,1/4) is exactly on the opaque triangle's diagonal edge.
  const std::array edge_receiver{LaminaFacet{7, 1, {0, 0, 0}, {.75, 0, 0}, {0, .75, 0}, .8}};
  const std::array edge_blocker{OpaqueFacet{1, {0, 0, .1}, {.5, 0, .1}, {0, .5, .1}}};
  const auto edge = illuminate(build_scene(edge_receiver, edge_blocker, 0), active);
  CHECK(edge.at(0).absorbed_par_umol_photons_m2_s == 0);

  // A non-axis-aligned edge passes exactly through the origin. Its third vertex lies on the
  // positive cross-product side of that line, so a small positive shift in receiver x is outside.
  const LaminaFacet origin_receiver{7, 1, {-1, -1, 0}, {1, 0, 0}, {0, 1, 0}, 1};
  const std::array oblique_blocker{
      OpaqueFacet{1, {-.8, -.66, 1}, {.8, .66, 1}, {.5999847412109376, .4950152587890625, 1}}};
  for (const double x : {-0x1p-22, 0.0, 0x1p-22}) {
    CAPTURE(x);
    auto sample = origin_receiver;
    for (auto* p : {&sample.a_m, &sample.b_m, &sample.c_m}) p->x += x;
    const auto on_edge = illuminate(build_scene(std::array{sample}, oblique_blocker, 0), active);
    optical_near(on_edge.at(0).absorbed_par_umol_photons_m2_s, x > 0 ? 100 : 0);
  }

  // Although its direction is almost parallel to the blocker plane, the positive ray hits
  // (1,0,h) well inside the blocker, one metre along the ray from the receiver's centroid.
  constexpr double h = 0x1p-47;
  const LaminaFacet near_parallel{7, 1, {0, -1, -1}, {0, 1, 0}, {0, 0, 1}, 1};
  const std::array grazing_blocker{OpaqueFacet{21, {.5, -.5, h}, {1.5, -.5, h}, {1, .5, h}}};
  const auto grazing_scene = build_scene(std::array{near_parallel}, grazing_blocker, 0);
  CHECK(illuminate(grazing_scene, active, {{{1, 0, h}, 100}}).at(0).absorbed_par_umol_photons_m2_s == 0);
  optical_near(illuminate(grazing_scene, active, {{{1, 0, -h}, 100}}).at(0).absorbed_par_umol_photons_m2_s,
               100);
}

TEST_CASE("W4 light geometry BVH agrees with independent planar brute traversal", "[w4-light]") {
  const std::array boxes{Rectangle{.13, 1.38, .77, 3.46, .35}, Rectangle{1.27, 3.43, -.15, 2.43, 1.24},
                         Rectangle{-1.25, 3.33, 2.57, 4.93, .93}};
  std::vector<OpaqueFacet> blockers;
  std::uint32_t blocker_id = 1;
  for (const auto& box : boxes) {
    const auto faces = opaque_rectangle(box, blocker_id);
    blockers.insert(blockers.end(), faces.begin(), faces.end());
    blocker_id += 2;
  }
  std::vector<LaminaFacet> receivers;
  std::vector<Vec> centres;
  for (double x : {0.0, 1.0, 2.0, 3.0}) {
    for (double y : {0.0, 1.0, 2.0, 3.0}) {
      centres.push_back({x, y, 0});
      const auto id = static_cast<std::uint32_t>(centres.size());
      receivers.push_back(
          {7, id, {x - .125, y - .125, 0}, {x + .25, y - .125, 0}, {x - .125, y + .25, 0}, .8});
    }
  }
  std::reverse(receivers.begin(), receivers.end());
  const auto scene = build_scene(receivers, blockers, 0);
  const std::array active{std::uint32_t{7}};
  for (const Vec d : {Vec{0, 0, 1}, Vec{3, -1, 4}, Vec{-2, 3, 7}, Vec{-1, 2, -3}}) {
    const auto rows = illuminate(scene, active, {{d, 100}});
    REQUIRE(rows.size() == centres.size());
    std::size_t unlit = 0;
    for (std::size_t i = 0; i < centres.size(); ++i) {
      CAPTURE(i, d.x, d.y, d.z);
      // Each occluder is a complete rectangle in its horizontal plane. The independent oracle
      // intersects that plane directly, then checks its axis-aligned x and y ranges.
      const auto centre = centres.at(i);
      const bool blocked = std::any_of(boxes.begin(), boxes.end(), [&](const Rectangle& box) {
        const double t = (box.z - centre.z) / d.z;
        if (t <= 0) return false;
        const double x = centre.x + t * d.x;
        const double y = centre.y + t * d.y;
        return x >= box.xmin && x <= box.xmax && y >= box.ymin && y <= box.ymax;
      });
      CHECK(rows.at(i).patch_id == i + 1);
      const double direct = 80 * std::abs(d.z) / std::hypot(d.x, d.y, d.z);
      optical_near(rows.at(i).absorbed_par_umol_photons_m2_s, blocked ? 0 : direct);
      if (blocked) ++unlit;
    }
    if (d.z > 0) {
      CHECK(unlit > 0);
    } else {
      CHECK(unlit == 0);
    }
    CHECK(unlit < centres.size());
  }
}

TEST_CASE("W4 light geometry preserves area and resolves the declared partial-shadow refinement",
          "[w4-light]") {
  const auto expected = fixture("analytic-expected.json").at("strip");
  const std::array active{std::uint32_t{7}};
  const std::array square{LaminaFacet{7, 1, {0, 0, 0}, {1, 0, 0}, {1, 1, 0}, .8},
                          LaminaFacet{7, 2, {0, 0, 0}, {1, 1, 0}, {0, 1, 0}, .8}};
  const std::array half_shadow{OpaqueFacet{1, {0, 0, .1}, {1, 0, .1}, {1, 1, .1}}};
  const auto half = build_scene(square, half_shadow, 0);
  const auto half_light = integrate(half, illuminate(half, active));
  optical_near(half_light.lit_area_m2, .5);
  optical_near(half_light.absorbed_umol_s, 40);

  const auto blockers = opaque_rectangle({0, .3, 0, 1, .1}, 1);
  double previous_error = 1;
  for (const unsigned depth : {3U, 5U}) {
    CAPTURE(depth);
    const auto scene = build_scene(square, blockers, depth);
    const unsigned per_facet = 1U << (2U * depth);
    REQUIRE(scene.patches().size() == 2 * per_facet);
    double area = 0;
    for (std::size_t i = 0; i < scene.patches().size(); ++i) {
      const auto& patch = scene.patches()[i];
      CHECK(patch.facet_id == 1 + i / per_facet);
      CHECK(patch.child_path == i % per_facet);
      CHECK(patch.patch_id == i + 1);
      area += patch.active_area_m2;
    }
    optical_near(area, 1);
    const auto light = integrate(scene, illuminate(scene, active));
    optical_near(light.lit_area_m2, expected.at(depth == 3 ? "depth_3_lit_area_m2" : "depth_5_lit_area_m2"));
    optical_near(light.absorbed_umol_s, 80 * light.lit_area_m2);
    const double error = std::abs(light.lit_area_m2 - expected.at("true_lit_area_m2").get<double>());
    CHECK(error < previous_error);
    previous_error = error;
  }
  CHECK(previous_error < .004);
}

TEST_CASE("W4 light geometry rejects ambiguous or invalid inputs and preflights resource counts",
          "[w4-light]") {
  const auto facet = receiver();
  const std::array valid{facet};
  auto invalid = facet;
  invalid.c_m = invalid.b_m;
  CHECK_THROWS_AS(build_scene(std::array{invalid}, {}, 0), std::invalid_argument);
  invalid = facet;
  invalid.a_m.z = inf;
  CHECK_THROWS_AS(build_scene(std::array{invalid}, {}, 0), std::invalid_argument);
  invalid = facet;
  invalid.par_absorptance = 1.1;
  CHECK_THROWS_AS(build_scene(std::array{invalid}, {}, 0), std::invalid_argument);
  CHECK_THROWS_AS(build_scene(std::array{facet, receiver(7, 2, .1)}, {}, 0), std::invalid_argument);
  invalid = receiver(8, 9);
  std::swap(invalid.a_m, invalid.b_m);
  CHECK_THROWS_AS(build_scene(std::array{facet, invalid}, {}, 0), std::invalid_argument);
  invalid = receiver(8, 9);
  invalid.a_m.x += .25;
  invalid.b_m.x += .25;
  invalid.c_m.x += .25;
  CHECK_THROWS_AS(build_scene(std::array{facet, invalid}, {}, 0), std::invalid_argument);
  const std::array duplicate_blocker_ids{OpaqueFacet{1, {0, 0, .1}, {2, 0, .1}, {0, 1, .1}},
                                         OpaqueFacet{1, {0, 0, .2}, {2, 0, .2}, {0, 1, .2}}};
  CHECK_THROWS_AS(build_scene(valid, duplicate_blocker_ids, 0), std::invalid_argument);
  CHECK_THROWS(build_scene(valid, {}, max_subdivision_depth + 1));
  std::vector<LaminaFacet> disjoint;
  for (std::size_t i = 0; i <= max_primitives; ++i) {
    auto separate = receiver(7, static_cast<std::uint32_t>(i + 1));
    for (auto* p : {&separate.a_m, &separate.b_m, &separate.c_m}) p->x += 4 * static_cast<double>(i);
    disjoint.push_back(separate);
  }
  CHECK_THROWS(build_scene(disjoint, {}, 0));
  const auto per_facet = std::size_t{1} << (2U * max_subdivision_depth);
  CHECK_THROWS(
      build_scene(std::span(disjoint).first(max_patches / per_facet + 1), {}, max_subdivision_depth));
  const std::array<std::uint32_t, 1> active{7};
  const auto scene = build_scene(valid, {}, 0);
  CHECK_THROWS_AS(illuminate(scene, std::array<std::uint32_t, 1>{42}), std::invalid_argument);
  CHECK_THROWS_AS(illuminate(scene, std::array<std::uint32_t, 2>{7, 7}), std::invalid_argument);
  for (const Beam bad :
       {Beam{{0, 0, 0}, 1}, Beam{{0, 0, inf}, 1}, Beam{{0, 0, 1}, -1}, Beam{{0, 0, 1}, inf}}) {
    CHECK_THROWS_AS(illuminate(scene, active, {bad}), std::invalid_argument);
  }
  const auto fine = build_scene(valid, {}, max_subdivision_depth);
  const std::vector<Beam> too_many(max_rays / fine.patches().size() + 1, overhead);
  CHECK_THROWS(illuminate(fine, active, too_many));
}

TEST_CASE("W4 light geometry distinguishes exact degeneracy and tangent incidence from nearby positives",
          "[w4-light]") {
  const LaminaFacet collinear{7, 1, {0, 0, 0}, {1, 2, 3}, {3, 6, 9}, 1};
  CHECK_THROWS_AS(build_scene(std::array{collinear}, {}, 0), std::invalid_argument);
  const OpaqueFacet opaque_line{1, collinear.a_m, collinear.b_m, collinear.c_m};
  CHECK_THROWS_AS(build_scene(std::array{receiver()}, std::array{opaque_line}, 0), std::invalid_argument);
  // Every point satisfies x=3y exactly. Raw edge subtraction itself can round when centred at a.
  LaminaFacet translated{
      7, 1, {-3, -1, 0}, {303 * 0x1p-52, 101 * 0x1p-52, 0}, {3009 * 0x1p-52, 1003 * 0x1p-52, 0}, 1};
  CHECK_THROWS_AS(build_scene(std::array{translated}, {}, 0), std::invalid_argument);
  std::swap(translated.a_m, translated.b_m);
  CHECK_THROWS_AS(build_scene(std::array{translated}, {}, 0), std::invalid_argument);
  auto shallow = collinear;
  shallow.c_m.z += 0x1p-10;
  // Replacing 9 by 9+d produces cross product (2d,-d,0).
  const auto shallow_scene = build_scene(std::array{shallow}, {}, 0);
  optical_near(shallow_scene.patches().front().active_area_m2, std::sqrt(5.0) * 0x1p-11);

  const LaminaFacet tilted{7, 1, {0, 0, 0}, {4, 7, 9}, {-3, 4, 8}, 1};
  const auto tilted_scene = build_scene(std::array{tilted}, {}, 0);
  const std::array<std::uint32_t, 1> active{7};
  const auto incident = [&](double z) {
    return illuminate(tilted_scene, active, {{{4, 7, z}, 100}}).at(0).absorbed_par_umol_photons_m2_s;
  };
  CHECK(incident(9) == 0);
  // The exact normal numerator is (20,-59,37). An axial one-ULP perturbation yields dot = 37*dz.
  for (const double dz : {-0x1p-49, 0x1p-49}) {
    CAPTURE(dz);
    const double z = 9 + dz;
    const double expected =
        100 * 37 * std::abs(dz) / (std::hypot(20.0, -59.0, 37.0) * std::hypot(4.0, 7.0, z));
    optical_near(incident(z), expected);
  }

  // A beam offset from the same edge by more than one ULP still needs accurate small projected PAR.
  const Vec c{2.500001, 1.3, 1.00001029};
  const LaminaFacet fractional{7, 1, {0, 0, 0}, {4, 7, 9}, c, 1};
  const auto fractional_scene = build_scene(std::array{fractional}, {}, 0);
  const double nx = 7 * c.z - 9 * c.y;
  const double ny = 9 * c.x - 4 * c.z;
  const double nz = 4 * c.y - 7 * c.x;
  for (const double dz : {-0x1p-10, 0x1p-10, -0x1p-30, 0x1p-30, -0x1p-40, 0x1p-40}) {
    CAPTURE(dz);
    const double z = 9 + dz;
    const auto rows = illuminate(fractional_scene, active, {{{4, 7, z}, 100}});
    const double expected = 100 * std::abs(nz * dz) / (std::hypot(nx, ny, nz) * std::hypot(4.0, 7.0, z));
    optical_near(rows.at(0).absorbed_par_umol_photons_m2_s, expected);
  }
}

TEST_CASE("W4 light geometry preserves finite irradiance through large intermediate scales", "[w4-light]") {
  const std::array<std::uint32_t, 1> active{7};
  const auto scene = build_scene(std::array{receiver(7, 2, 0, .25)}, {}, 0);
  const Beam extreme{{0, 0, 1}, largest};
  const auto two = illuminate(scene, active, {extreme, extreme});
  optical_near(two.at(0).absorbed_par_umol_photons_m2_s / largest, .5);
  const auto dark = build_scene(std::array{receiver(7, 2, 0, 0)}, {}, 0);
  CHECK(illuminate(dark, active, {extreme, extreme}).at(0).absorbed_par_umol_photons_m2_s == 0);
  const auto full = build_scene(std::array{receiver(7, 2, 0, 1)}, {}, 0);
  CHECK_THROWS_AS(illuminate(full, active, {extreme, extreme}), std::overflow_error);
  const auto oblique = illuminate(full, active, {{{largest, 0, largest}, 100}});
  optical_near(oblique.at(0).absorbed_par_umol_photons_m2_s, 100 / std::numbers::sqrt2);

  // Each half-ULP beam is small relative to 1, but 2^15 simultaneous contributions total 2^-38.
  const Beam unit{{0, 0, 1}, 1};
  const Beam faint{{0, 0, 1}, 0x1p-53};
  std::vector<Beam> mixed(32769, faint);
  mixed.front() = unit;
  optical_near(illuminate(full, active, mixed).at(0).absorbed_par_umol_photons_m2_s, 1 + 0x1p-38);
  std::swap(mixed.front(), mixed.back());
  optical_near(illuminate(full, active, mixed).at(0).absorbed_par_umol_photons_m2_s, 1 + 0x1p-38);

  // The normalized z component is below binary64 range, but the specified final PAR is 2^-80.
  // An explicit range failure is acceptable if the provider cannot represent the intermediate direction.
  try {
    const auto grazing = illuminate(full, active, {{{0x1p550, 0, 0x1p-550}, 0x1p1020}});
    optical_near(grazing.at(0).absorbed_par_umol_photons_m2_s, 0x1p-80);
  } catch (const std::overflow_error&) {
    SUCCEED("unrepresentable direction failed before returning a false dark patch");
  }
}

TEST_CASE("W4 light geometry reads one physical tomato lamina from admitted native poses", "[w4-light]") {
  const auto root = std::filesystem::path(CROPSIM_GOLDEN_DIR).parent_path().parent_path();
  const auto tomato = root / "data/crops/tomato/tomato.yaml";
  Simulation simulation(Json{{"template", tomato.string()}, {"seed", 42}, {"variant", "B"}});
  simulation.run_to(50);
  std::vector<Organ> chosen;
  for (const auto& organ : simulation.at(50).organs) {
    if (organ.type == "leaf" && !organ.removed && organ.area > 0 && chosen.size() < 2)
      chosen.push_back(organ);
  }
  REQUIRE(chosen.size() == 2);
  const auto facets = make_tomato_laminae(chosen, .73);
  REQUIRE_FALSE(facets.empty());
  std::reverse(chosen.begin(), chosen.end());
  const auto repeated = make_tomato_laminae(chosen, .73);
  REQUIRE(repeated.size() == facets.size());
  const auto coordinates = [](Vec v) { return std::array{v.x, v.y, v.z}; };
  const auto shape = [&](const auto& face) {
    return std::array{coordinates(face.a_m), coordinates(face.b_m), coordinates(face.c_m)};
  };
  std::map<std::uint32_t, double> areas;
  std::set<std::tuple<std::uint32_t, std::uint32_t>> ids;
  std::set<std::array<std::array<double, 3>, 3>> triangles;
  const auto stable_sort = [](const auto& a, const auto& b) {
    return std::tie(a.leaf_id, a.facet_id) < std::tie(b.leaf_id, b.facet_id);
  };
  auto first = facets;
  auto second = repeated;
  std::sort(first.begin(), first.end(), stable_sort);
  std::sort(second.begin(), second.end(), stable_sort);
  for (std::size_t i = 0; i < first.size(); ++i) {
    const auto& face = first.at(i);
    const auto& replay = second.at(i);
    CHECK(face.leaf_id == replay.leaf_id);
    CHECK(face.facet_id == replay.facet_id);
    CHECK(shape(face) == shape(replay));
    CHECK(face.par_absorptance == .73);
    CHECK(ids.emplace(face.leaf_id, face.facet_id).second);
    auto unordered = shape(face);
    std::sort(unordered.begin(), unordered.end());
    CHECK(triangles.insert(unordered).second);
    const auto [a, b, c] = shape(face);
    const std::array ab{b[0] - a[0], b[1] - a[1], b[2] - a[2]};
    const std::array ac{c[0] - a[0], c[1] - a[1], c[2] - a[2]};
    const double area = .5 * std::hypot(ab[1] * ac[2] - ab[2] * ac[1], ab[2] * ac[0] - ab[0] * ac[2],
                                        ab[0] * ac[1] - ab[1] * ac[0]);
    CHECK(area > 0);
    areas[face.leaf_id] += area;
  }
  REQUIRE(areas.size() == chosen.size());
  for (const auto& organ : chosen) optical_near(areas.at(organ.id), organ.area);
}

TEST_CASE("W4 light geometry resolves spatial and temporal exposure before nonlinear assimilation",
          "[w4-light]") {
  constexpr auto triangle = "[{\"leaf_id\":41,\"facet_id\":1,\"a_m\":[0,0,0],\"b_m\":[2,0,0],"
                            "\"c_m\":[0,1,0],\"par_absorptance\":1}]";
  const Json beam{{"toward_light", {0, 0, 1}}, {"normal_par_umol_photons_m2_s", 100}};
  auto bright = beam;
  bright.at("normal_par_umol_photons_m2_s") = 200;
  auto scenario = fixture("stacked-three-day.json");
  scenario.at("initial").at("internodes") = Json::array();
  scenario.at("initial").at("reserve_ch2o_mg") = 0;
  scenario.at("days").erase(2);
  scenario.at("days").erase(1);
  auto& day = scenario.at("days").at(0);
  day.at("maintenance_requested_ch2o_mg") = 0;
  auto& scene = scenario.at("light_scene");
  const auto interval = [](double start, double end, const Json& beams) {
    return Json{{"start_hour", start}, {"end_hour", end}, {"beams", beams}};
  };
  const auto ledger = [](const Json& doc) {
    return profile::run_to(profile::parse_scenario(doc), 1).days.at(0);
  };
  constexpr auto square = R"([
    {"leaf_id":41,"facet_id":1,"a_m":[0,0,0],"b_m":[1,0,0],"c_m":[1,1,0],"par_absorptance":1},
    {"leaf_id":41,"facet_id":2,"a_m":[0,0,0],"b_m":[1,1,0],"c_m":[0,1,0],"par_absorptance":1}
  ])";
  scene.at("laminae") = Json::parse(square);
  scene.at("blockers") = Json::parse(R"([{"blocker_id":1,"a_m":[0,0,0.1],"b_m":[1,0,0.1],"c_m":[1,1,0.1]}])");
  day.at("intervals") = Json::array({interval(0, 1, Json::array({bright}))});
  const auto spatial = ledger(scenario);

  scene.at("laminae") = Json::parse(triangle);
  scene.at("blockers") = Json::array();
  day.at("intervals") = Json::array({interval(0, .5, Json::array()), interval(.5, 1, Json::array({bright}))});
  const auto temporal = ledger(scenario);
  day.at("intervals") = Json::array({interval(0, 1, Json::array({beam}))});
  const auto uniform = ledger(scenario);
  day.at("intervals") = Json::array({interval(0, 1, Json::array({beam, beam}))});
  const auto simultaneous = ledger(scenario);

  const auto known = fixture("analytic-expected.json").at("leaf_conversion");
  const auto reference = [&](const char* ir) {
    return std::stod(known.at(ir).at("one_m2_one_hour_gross_ch2o_mg").get<std::string>());
  };
  optical_near(spatial.gross_ch2o_mg, reference("200") / 2);
  optical_near(temporal.gross_ch2o_mg, reference("200") / 2);
  optical_near(uniform.gross_ch2o_mg, reference("100"));
  optical_near(simultaneous.gross_ch2o_mg, reference("200"));
  CHECK(uniform.gross_ch2o_mg > spatial.gross_ch2o_mg);
  const auto absorbed_photons = [](const profile::DayDiagnostics& row) {
    double amount = 0;
    for (const auto& interval : row.intervals) {
      for (const auto& patch : interval.patches) {
        amount +=
            patch.absorbed_par_umol_photons_m2_s * patch.active_area_m2 * interval.duration_hours * 3600;
      }
    }
    return amount;
  };
  for (const auto* row : {&spatial, &temporal, &uniform}) optical_near(absorbed_photons(*row), 360000);
  optical_near(absorbed_photons(simultaneous), 720000);
}

TEST_CASE("W4 light geometry profile closes its ledger and replays as prescribed patches", "[w4-light]") {
  const auto doc = fixture("stacked-three-day.json");
  const auto expected = fixture("analytic-expected.json").at("stacked");
  const auto scenario = profile::parse_scenario(doc);
  const auto run = profile::run_to(scenario, 3);
  REQUIRE(run.days.size() == 3);
  REQUIRE(run.snapshots.size() == 4);
  const auto& first = run.days.at(0);
  const auto& second = run.days.at(1);
  const auto& third = run.days.at(2);
  CHECK(first.gross_ch2o_mg == 0);
  CHECK(first.maintenance_paid_ch2o_mg == 0);
  CHECK(first.maintenance_unpaid_ch2o_mg == 5);
  optical_near(first.total_allocation_ch2o_mg, 3);
  CHECK(first.closing_reserve_ch2o_mg == 0);
  REQUIRE(first.intervals.at(0).patches.size() == 2);
  for (const auto& patch : first.intervals.at(0).patches) CHECK(patch.absorbed_par_umol_photons_m2_s == 0);
  const auto expected_gross = std::stod(expected.at("day_2_gross_ch2o_mg").get<std::string>());
  const auto expected_reserve = std::stod(expected.at("day_2_and_3_reserve_ch2o_mg").get<std::string>());
  optical_near(second.gross_ch2o_mg, expected_gross);
  optical_near(second.maintenance_paid_ch2o_mg, 200);
  optical_near(second.total_allocation_ch2o_mg, 2);
  optical_near(second.closing_reserve_ch2o_mg, expected_reserve);
  REQUIRE(second.intervals.at(0).patches.size() == 1);
  CHECK(second.intervals.at(0).patches.at(0).leaf_id == 41);
  optical_near(second.intervals.at(0).patches.at(0).absorbed_par_umol_photons_m2_s, 80);
  CHECK(third.intervals.at(0).patches.empty());
  CHECK(third.gross_ch2o_mg == 0);
  CHECK(third.total_allocation_ch2o_mg == 0);
  CHECK(third.maintenance_unpaid_ch2o_mg == 7);
  optical_near(third.closing_reserve_ch2o_mg, expected_reserve);
  optical_near(run.snapshots.back().internodes.at(0).structural_dm_mg,
               expected.at("day_2_and_3_structural_dm_mg"));
  for (const auto& day : run.days) {
    ledger_near(day.opening_reserve_ch2o_mg + day.gross_ch2o_mg,
                day.closing_reserve_ch2o_mg + day.maintenance_paid_ch2o_mg + day.total_allocation_ch2o_mg);
    ledger_near(day.maintenance_requested_ch2o_mg,
                day.maintenance_paid_ch2o_mg + day.maintenance_unpaid_ch2o_mg);
  }
  const auto& closing = run.snapshots.back();
  ledger_near(3 + closing.cumulative_gross_ch2o_mg, closing.reserve_ch2o_mg +
                                                        closing.cumulative_maintenance_paid_ch2o_mg +
                                                        closing.cumulative_allocation_ch2o_mg);

  const auto bundle = profile::make_bundle(scenario, run);
  REQUIRE(bundle.at("light_geometry").at("patches").size() == 2);
  CHECK(bundle.at("light_geometry").at("patches").at(0).at("leaf_id") == 41);
  CHECK(bundle.at("light_geometry").at("patches").at(1).at("leaf_id") == 82);
  const auto prescribed = profile::parse_scenario(prescribed_from(bundle));
  const auto replay = profile::make_bundle(prescribed, profile::run_to(prescribed, 3));
  CHECK(replay.at("snapshots").dump() == bundle.at("snapshots").dump());
  CHECK(replay.at("days").dump() == bundle.at("days").dump());
  CHECK(replay.at("closing_state").dump() == bundle.at("closing_state").dump());
  CHECK_FALSE(replay.contains("light_geometry"));

  const auto prefix = profile::make_bundle(scenario, profile::run_to(scenario, 1));
  const auto resumed = profile::make_bundle(scenario, profile::resume_to(Json::parse(prefix.dump()), 3));
  CHECK(resumed.dump() == bundle.dump());
  auto tampered = prefix;
  tampered.at("light_geometry").at("patches").at(0).at("facet_id") = 17;
  CHECK_THROWS_AS(profile::resume_to(tampered, 3), std::invalid_argument);
}
