#include <algorithm>
#include <cmath>
#include <limits>
#include <tuple>

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_string.hpp>

#include "cropsim/sim/simulation.hpp"

namespace {
using namespace cropsim::sim;

Mesh reference_plane() {
  Mesh mesh;
  mesh.vertices = {{-10, -10, 0, 0, 0, 1, 0, 17}, {10, -10, 0, 0, 0, 1, 0, 17}, {0, 10, 0, 0, 0, 1, 0, 17}};
  mesh.indices = {0, 1, 2};
  mesh.organ_classes.emplace(17, 2);
  return mesh;
}

bool same_points(const std::vector<Point>& left, const std::vector<Point>& right) {
  const auto point_fields = [](const Point& point) {
    return std::tie(point.x, point.y, point.z, point.intensity, point.organ_id, point.organ_class, point.day);
  };
  return std::ranges::equal(left, right, std::ranges::equal_to{}, point_fields, point_fields);
}
} // namespace

TEST_CASE("TLS observation seed affects noise and dropout independently of the caller seed",
          "[lidar][observation-seed]") {
  const auto mesh = reference_plane();
  Json scanner{{"positions", {{0, 0, 2}}}, {"target", {0, 0, 0}}, {"angular_step_deg", 5}, {"fov_deg", 20}};
  constexpr auto maximum = (std::numeric_limits<uint64_t>::max)();

  const auto plane_hits = scan(mesh, scanner, 7, 42);
  REQUIRE(plane_hits.size() == 25);
  CHECK(plane_hits[12].x == 0);
  CHECK(plane_hits[12].y == 0);
  CHECK(plane_hits[12].z == 0);
  CHECK(plane_hits[12].intensity == Catch::Approx(.45 / 4));
  CHECK(std::abs(plane_hits[0].x) == Catch::Approx(0.35265396141693));
  CHECK(std::abs(plane_hits[0].y) == Catch::Approx(0.35265396141693));
  for (const auto& point : plane_hits) {
    CHECK(point.z == Catch::Approx(0).margin(1e-12));
    CHECK(point.organ_id == 17);
    CHECK(point.organ_class == 2);
    CHECK(point.day == 7);
  }
  for (uint64_t seed : {uint64_t{0}, maximum}) {
    scanner["observation_seed"] = seed;
    CHECK(same_points(plane_hits, scan(mesh, scanner, 7, 73)));
  }

  scanner.erase("observation_seed");
  scanner["range_noise_m"] = .01;
  const auto legacy_noisy = scan(mesh, scanner, 7, maximum);
  scanner["observation_seed"] = maximum;
  const auto max_noisy = scan(mesh, scanner, 7, 42);
  REQUIRE(max_noisy.size() == plane_hits.size());
  CHECK(same_points(legacy_noisy, max_noisy));
  CHECK(same_points(max_noisy, scan(mesh, scanner, 7, 73)));
  CHECK(max_noisy[12].z != plane_hits[12].z);
  CHECK(max_noisy[12].organ_id == plane_hits[12].organ_id);
  CHECK(max_noisy[12].organ_class == plane_hits[12].organ_class);
  scanner["observation_seed"] = 0;
  const auto zero_noisy = scan(mesh, scanner, 7, 42);
  CHECK_FALSE(same_points(max_noisy, zero_noisy));
  scanner["observation_seed"] = uint64_t{1} << 63;
  CHECK_FALSE(same_points(zero_noisy, scan(mesh, scanner, 7, 42)));

  scanner["observation_seed"] = 0;
  scanner["range_noise_m"] = 0;
  scanner["dropout"] = .35;
  const auto zero_dropout = scan(mesh, scanner, 7, 42);
  REQUIRE_FALSE(zero_dropout.empty());
  CHECK(zero_dropout.size() < plane_hits.size());
  CHECK(same_points(zero_dropout, scan(mesh, scanner, 7, 73)));
  scanner["observation_seed"] = maximum;
  CHECK_FALSE(same_points(zero_dropout, scan(mesh, scanner, 7, 42)));
}

TEST_CASE("TLS observation seed rejects lossy or nonnumeric inputs", "[lidar][observation-seed]") {
  const auto mesh = reference_plane();
  for (const auto& seed : {Json(true), Json(-1), Json(0.), Json(1.5), Json("17"), Json(nullptr),
                           Json::parse("18446744073709551616"), Json(std::numeric_limits<double>::infinity()),
                           Json(std::numeric_limits<double>::quiet_NaN())}) {
    CAPTURE(seed);
    const Json scanner{{"observation_seed", seed}};
    CHECK_THROWS_WITH(scan(mesh, scanner, 7, 42), Catch::Matchers::ContainsSubstring("/observation_seed"));
  }
}
