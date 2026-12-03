#include <cmath>
#include <set>
#include <string>

#include <catch2/catch_test_macros.hpp>

#include "cropsim/observe/scanner.hpp"

using cropsim::observe::Json;
using cropsim::sim::Mesh;
using cropsim::sim::Vertex;

namespace {
void quad(Mesh& m, double x0, double x1, double y0, double y1, double z, uint32_t id, uint16_t cls) {
  const auto base = static_cast<uint32_t>(m.vertices.size());
  const auto v = [&](double x, double y) {
    m.vertices.push_back({static_cast<float>(x), static_cast<float>(y), static_cast<float>(z), 0, 0, 1, 0, id});
  };
  v(x0, y0);
  v(x1, y0);
  v(x1, y1);
  v(x0, y1);
  m.indices.insert(m.indices.end(), {base, base + 1, base + 2, base, base + 2, base + 3});
  m.organ_classes[id] = cls;
}
// Two horizontal leaves at different heights over a small stem box so bounds and extents are non-trivial.
Mesh scene() {
  Mesh m;
  quad(m, -.2, .2, -.2, .2, .30, 1, 2);
  quad(m, -.1, .1, -.1, .1, .45, 2, 2);
  m.bounds = {-.2f, -.2f, .30f, .2f, .2f, .45f};
  return m;
}
}  // namespace

TEST_CASE("sha256 matches FIPS 180-4 vectors", "[observe]") {
  REQUIRE(cropsim::observe::sha256_hex("", 0) == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  REQUIRE(cropsim::observe::sha256_hex("abc", 3) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  const std::string long_message = "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";
  REQUIRE(cropsim::observe::sha256_hex(long_message.data(), long_message.size()) ==
          "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
}

TEST_CASE("profiles resolve with provenance for every parameter", "[observe]") {
  for (const auto& name : cropsim::observe::profile_names()) {
    const auto r = cropsim::observe::resolve_scanner(Json{{"profile", name}});
    for (const auto& [key, value] : r.at("params").items()) {
      REQUIRE(r.at("provenance").contains(key));
      const auto flag = r.at("provenance").at(key).get<std::string>();
      REQUIRE((flag.rfind("[M]", 0) == 0 || flag.rfind("[E]", 0) == 0 || flag.rfind("[D]", 0) == 0 || flag.rfind("[?]", 0) == 0));
    }
  }
  REQUIRE_THROWS(cropsim::observe::resolve_scanner(Json{{"profile", "nope"}}));
  REQUIRE_THROWS(cropsim::observe::resolve_scanner(Json{{"profile", "tls_reference"}, {"not_a_parameter", 1}}));
}

TEST_CASE("ideal scanner returns labelled soil and organ points deterministically", "[observe]") {
  const auto mesh = scene();
  const Json cfg{{"profile", "tls_reference"}, {"angular_step_deg", 0.5}};
  const auto a = cropsim::observe::scan(mesh, cfg, 7, 42);
  const auto b = cropsim::observe::scan(mesh, cfg, 7, 42);
  REQUIRE(a.points.size() > 500);
  REQUIRE(a.points.size() == b.points.size());
  std::set<uint32_t> ids;
  for (size_t i = 0; i < a.points.size(); ++i) {
    REQUIRE(a.points[i].x == b.points[i].x);
    REQUIRE(a.points[i].day == 7);
    ids.insert(a.points[i].organ_id);
  }
  REQUIRE(ids.contains(0));  // soil
  REQUIRE(ids.contains(1));
  REQUIRE(ids.contains(2));
}

TEST_CASE("range noise follows the configured sigma and is seed dependent", "[observe]") {
  const auto mesh = scene();
  Json cfg{{"profile", "tls_reference"}, {"angular_step_deg", 0.5}, {"range_noise_m", 0.002}};
  const auto clean = cropsim::observe::scan(mesh, Json{{"profile", "tls_reference"}, {"angular_step_deg", 0.5}}, 1, 1);
  const auto noisy = cropsim::observe::scan(mesh, cfg, 1, 1);
  const auto other = cropsim::observe::scan(mesh, cfg, 1, 2);
  REQUIRE(clean.points.size() == noisy.points.size());
  double sum = 0;
  size_t n = 0;
  for (size_t i = 0; i < clean.points.size(); ++i) {
    const double dz = noisy.points[i].z - clean.points[i].z, dx = noisy.points[i].x - clean.points[i].x,
                 dy = noisy.points[i].y - clean.points[i].y;
    sum += dx * dx + dy * dy + dz * dz;
    ++n;
  }
  const double rms = std::sqrt(sum / static_cast<double>(n));
  REQUIRE(rms > 0.0012);
  REQUIRE(rms < 0.0035);
  REQUIRE(other.points[0].x != noisy.points[0].x);
}

TEST_CASE("dropout removes the requested fraction of rays", "[observe]") {
  const auto mesh = scene();
  const auto full = cropsim::observe::scan(mesh, Json{{"profile", "tls_reference"}, {"angular_step_deg", 0.4}}, 1, 5);
  const auto cut = cropsim::observe::scan(mesh, Json{{"profile", "tls_reference"}, {"angular_step_deg", 0.4}, {"dropout", 0.3}}, 1, 5);
  const double kept = static_cast<double>(cut.points.size()) / static_cast<double>(full.points.size());
  REQUIRE(kept > 0.62);
  REQUIRE(kept < 0.78);
}

TEST_CASE("footprint produces mixed pixels only where ranges jump", "[observe]") {
  const auto mesh = scene();
  const Json on{{"profile", "tls_reference"}, {"angular_step_deg", 0.2}, {"beam_exit_diameter_m", 0.02}, {"mixed_pixel_gap_m", 0.05}};
  const auto mixed = cropsim::observe::scan(mesh, on, 1, 9);
  REQUIRE(mixed.report.at("mixed_pixels").get<uint64_t>() > 0);
  const auto off = cropsim::observe::scan(mesh, Json{{"profile", "tls_reference"}, {"angular_step_deg", 0.2}}, 1, 9);
  REQUIRE(off.report.at("mixed_pixels").get<uint64_t>() == 0);
}

TEST_CASE("ICP registration reduces an injected multi-view pose error", "[observe]") {
  const auto mesh = scene();
  const Json cfg{{"profile", "tls_field_registered"}, {"ground_plane", false}, {"angular_step_deg", 0.15},
                 {"range_noise_m", 0.0}, {"dropout", 0.0}, {"pose_error_translation_m", 0.012},
                 {"pose_error_rotation_deg", 0.2}, {"min_intensity", 0.0}, {"view_count", 2},
                 {"view_elevation_deg", 40.0}, {"view_azimuth_offset_deg", 0.0}};
  const auto r = cropsim::observe::scan(mesh, cfg, 1, 11);
  const auto& reg = r.report.at("registration");
  REQUIRE(reg.size() == 2);
  const double initial = reg[1].at("initial_pose_error_mm").get<double>();
  const double residual = reg[1].at("residual_pose_error_mm").get<double>();
  REQUIRE(initial > 1.0);
  REQUIRE(residual < initial);
}

TEST_CASE("triangulation profile stays close to the surface and carries per-point labels", "[observe]") {
  const auto mesh = scene();
  const Json cfg{{"profile", "triangulation_pheno4d"}, {"profile_spacing_m", 0.01}, {"line_spacing_m", 0.01}};
  const auto r = cropsim::observe::scan(mesh, cfg, 3, 21);
  REQUIRE(r.points.size() > 300);
  for (const auto& p : r.points) REQUIRE((p.organ_id <= 2));
  REQUIRE(r.report.at("views").get<size_t>() == 3);
  // Sub-millimetre range error: top leaf points lie within 1 mm of z = 0.45.
  size_t on_top = 0, near_plane = 0;
  for (const auto& p : r.points)
    if (p.organ_id == 2 && std::abs(p.x) < 0.08 && std::abs(p.y) < 0.08 && std::abs(p.z - 0.45) < 0.01) {
      ++on_top;
      if (std::abs(p.z - 0.45) < 0.001) ++near_plane;
    }
  REQUIRE(on_top > 20);
  REQUIRE(near_plane == on_top);
}
