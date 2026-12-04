// A5.2 part labels and A5.3 scanner/scene realism: part classes 16/17, the scale-aware spacing rule (D3), soil extent,
// pot rim and pole (D5), recorded randomisation (D6).
#include <algorithm>
#include <cmath>
#include <filesystem>
#include <map>
#include <set>
#include <string>

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include "cropsim/observe/scanner.hpp"

using cropsim::observe::Json;
using cropsim::sim::Mesh;
using cropsim::sim::Simulation;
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
Mesh scene() {
  Mesh m;
  quad(m, -.2, .2, -.2, .2, .30, 1, 2);
  quad(m, -.1, .1, -.1, .1, .45, 2, 2);
  m.bounds = {-.2f, -.2f, .30f, .2f, .2f, .45f};
  return m;
}
Mesh tomato_mesh(int day) {
  const auto root = std::filesystem::path(CROPSIM_GOLDEN_DIR).parent_path().parent_path();
  Simulation sim(Json{{"template", (root / "data/crops/tomato/tomato.yaml").string()}, {"seed", 42}, {"variant", "B"}});
  sim.run_to(day);
  return sim.mesh(day, 0, 0);
}
std::map<uint16_t, size_t> histogram(const cropsim::observe::ScanResult& r) {
  std::map<uint16_t, size_t> h;
  for (const auto& p : r.points) ++h[p.organ_class];
  return h;
}
}  // namespace

TEST_CASE("tomato leaf meshes carry petiole and rachis triangle tags", "[observe][a5]") {
  const Mesh mesh = tomato_mesh(45);
  REQUIRE_FALSE(mesh.part_spans.empty());
  const size_t triangles = mesh.indices.size() / 3;
  uint32_t previous_end = 0;
  size_t petioles = 0, rachises = 0;
  for (const auto& span : mesh.part_spans) {
    REQUIRE((span.part == 16 || span.part == 17));
    REQUIRE(span.triangle_count > 0);
    REQUIRE(span.first_triangle >= previous_end);  // ascending and disjoint
    previous_end = span.first_triangle + span.triangle_count;
    REQUIRE(previous_end <= triangles);
    (span.part == 16 ? petioles : rachises)++;
    // Every tagged triangle belongs to a leaf organ (class 2): the tag refines, it never changes, the organ.
    for (uint32_t t = span.first_triangle; t < previous_end; ++t)
      REQUIRE(mesh.organ_classes.at(mesh.vertices.at(mesh.indices[3 * t]).organ_id) == 2);
  }
  REQUIRE(petioles == rachises);
}

TEST_CASE("part_labels changes only the class of petiole and rachis returns", "[observe][a5]") {
  const Mesh mesh = tomato_mesh(45);
  const Json base{{"profile", "triangulation_pheno4d"}, {"profile_spacing_m", 0.004}, {"line_spacing_m", 0.003}};
  Json tagged = base;
  tagged["part_labels"] = true;
  const auto off = cropsim::observe::scan(mesh, base, 45, 77);
  const auto on = cropsim::observe::scan(mesh, tagged, 45, 77);
  REQUIRE(off.points.size() == on.points.size());
  const auto h_off = histogram(off), h_on = histogram(on);
  REQUIRE_FALSE(h_off.contains(16));
  REQUIRE_FALSE(h_off.contains(17));
  REQUIRE(h_on.contains(16));
  REQUIRE(h_on.contains(17));
  REQUIRE(h_on.at(16) + h_on.at(17) + h_on.at(2) == h_off.at(2));
  for (size_t i = 0; i < off.points.size(); ++i) {
    REQUIRE(off.points[i].x == on.points[i].x);
    REQUIRE(off.points[i].organ_id == on.points[i].organ_id);
    if (on.points[i].organ_class == 16 || on.points[i].organ_class == 17) {
      REQUIRE(off.points[i].organ_class == 2);
      REQUIRE(mesh.organ_classes.at(on.points[i].organ_id) == 2);  // same leaf instance
    } else {
      REQUIRE(off.points[i].organ_class == on.points[i].organ_class);
    }
  }
}

TEST_CASE("voxel_fraction spacing follows 0.5 x 0.012 x 1.2 x height and the sensor floor", "[observe][a5]") {
  const Mesh mesh = scene();  // plant height 0.45 m
  const Json cfg{{"profile", "triangulation_pheno4d"}, {"spacing_rule", "voxel_fraction"}};
  const auto r = cropsim::observe::scan(mesh, cfg, 1, 5);
  const auto& sp = r.report.at("spacing");
  REQUIRE(sp.at("plant_height_m").get<double>() == Catch::Approx(0.45));
  REQUIRE(sp.at("profile_spacing_m").get<double>() == Catch::Approx(0.0072 * 0.45));
  REQUIRE(sp.at("line_spacing_m").get<double>() == Catch::Approx(0.0072 * 0.45));
  // Spacing scales with height: a half-height plant gets half the spacing.
  Mesh small = scene();
  small.vertices.erase(small.vertices.begin() + 4, small.vertices.end());
  small.indices.resize(6);
  const auto r2 = cropsim::observe::scan(small, cfg, 1, 5);
  REQUIRE(r2.report.at("spacing").at("plant_height_m").get<double>() == Catch::Approx(0.30));
  REQUIRE(r2.report.at("spacing").at("profile_spacing_m").get<double>() == Catch::Approx(0.0072 * 0.30));
  // The rule never goes below the sensor floor.
  const Json floor_cfg{{"profile", "triangulation_pheno4d"}, {"spacing_rule", "voxel_fraction"}, {"spacing_min_m", 0.01}};
  const auto r3 = cropsim::observe::scan(mesh, floor_cfg, 1, 5);
  REQUIRE(r3.report.at("spacing").at("profile_spacing_m").get<double>() == Catch::Approx(0.01));
  // The fixed rule is untouched and reproduces the profile spacing.
  const auto r4 = cropsim::observe::scan(mesh, Json{{"profile", "triangulation_pheno4d"}}, 1, 5);
  REQUIRE(r4.report.at("spacing").at("profile_spacing_m").get<double>() == Catch::Approx(0.006));
  REQUIRE(r4.report.at("randomisation").at("enabled").get<bool>() == false);
}

TEST_CASE("randomisation is deterministic per seed, in range, and recorded", "[observe][a5]") {
  const Mesh mesh = scene();
  const Json cfg{{"profile", "triangulation_pheno4d"}, {"spacing_rule", "voxel_fraction"}, {"randomise", true},
                 {"pole_probability", 0.5}, {"pot_rim_probability", 0.5}};
  const auto a = cropsim::observe::scan(mesh, cfg, 3, 1001);
  const auto b = cropsim::observe::scan(mesh, cfg, 3, 1001);
  REQUIRE(a.report.at("randomisation") == b.report.at("randomisation"));
  REQUIRE(a.points.size() == b.points.size());
  for (size_t i = 0; i < a.points.size(); ++i) REQUIRE(a.points[i].x == b.points[i].x);
  std::set<double> spacing_scales;
  for (uint64_t seed = 1; seed <= 12; ++seed) {
    const auto r = cropsim::observe::scan(mesh, cfg, 3, seed);
    const auto& rec = r.report.at("randomisation");
    REQUIRE(rec.at("enabled").get<bool>());
    const auto& d = rec.at("draws");
    for (const char* key : {"spacing_scale", "range_noise_scale", "pose_error_scale"}) {
      REQUIRE(d.at(key).get<double>() >= 0.5 - 1e-12);
      REQUIRE(d.at(key).get<double>() <= 2.0 + 1e-12);
    }
    REQUIRE(d.at("dropout").get<double>() >= 0);
    REQUIRE(d.at("dropout").get<double>() <= 0.05);
    REQUIRE(d.at("grazing_start_deg").get<double>() >= 65);
    REQUIRE(d.at("grazing_end_deg").get<double>() > d.at("grazing_start_deg").get<double>());
    const int views = d.at("view_count").get<int>();
    REQUIRE(views >= 2);
    REQUIRE(views <= 4);
    REQUIRE(r.report.at("views").get<size_t>() == static_cast<size_t>(views));
    // Effective values follow the draws.
    const auto& eff = r.report.at("effective_params");
    REQUIRE(eff.at("dropout").get<double>() == d.at("dropout").get<double>());
    REQUIRE(eff.at("range_noise_m").get<double>() == Catch::Approx(0.000012 * d.at("range_noise_scale").get<double>()));
    REQUIRE(r.report.at("spacing").at("profile_spacing_m").get<double>() ==
            Catch::Approx(0.0072 * 0.45 * d.at("spacing_scale").get<double>()));
    spacing_scales.insert(d.at("spacing_scale").get<double>());
    REQUIRE(rec.at("scene").at("pole").contains("present"));
    REQUIRE(rec.at("scene").at("pot_rim").contains("present"));
  }
  REQUIRE(spacing_scales.size() == 12);  // seeds give distinct draws
}

TEST_CASE("scene objects: soil extent, pot rim and pole are labelled and recorded", "[observe][a5]") {
  const Mesh mesh = scene();
  const Json cfg{{"profile", "triangulation_pheno4d"}, {"spacing_rule", "voxel_fraction"}, {"ground_radius_h", 1.8},
                 {"ground_sweep_radius_h", 1.2}, {"pot_rim_probability", 1.0}, {"pole_probability", 1.0},
                 {"part_labels", true}};
  const auto r = cropsim::observe::scan(mesh, cfg, 3, 31);
  const auto h = histogram(r);
  REQUIRE(h.contains(0));
  REQUIRE(h.contains(18));
  REQUIRE(h.contains(19));
  const auto& scene_record = r.report.at("randomisation").at("scene");
  REQUIRE(scene_record.at("soil_radius_m").get<double>() == Catch::Approx(1.8 * 0.45));
  REQUIRE(scene_record.at("pole").at("present").get<bool>());
  REQUIRE(scene_record.at("pot_rim").at("present").get<bool>());
  double soil_far = 0;
  for (const auto& p : r.points) {
    if (p.organ_class == 18) REQUIRE(p.organ_id == 4000000002u);
    if (p.organ_class == 19) REQUIRE(p.organ_id == 4000000001u);
    if (p.organ_class == 0) {
      REQUIRE(p.organ_id == 0);
      soil_far = std::max(soil_far, std::hypot(p.x, p.y));
    }
  }
  // The soil pass reaches out to the sweep radius (1.2 H = 0.54 m), well past the 0.2 m plant footprint.
  REQUIRE(soil_far > 0.45);
  REQUIRE(soil_far < 1.8 * 0.45 + 0.01);
  // Pole points lie within the recorded pole radius of its axis.
  const auto& pole = scene_record.at("pole");
  const double px = pole.at("offset_m").get<double>() * std::cos(pole.at("azimuth_deg").get<double>() * 3.141592653589793 / 180),
               py = pole.at("offset_m").get<double>() * std::sin(pole.at("azimuth_deg").get<double>() * 3.141592653589793 / 180);
  for (const auto& p : r.points)
    if (p.organ_class == 18) REQUIRE(std::hypot(p.x - px, p.y - py) < pole.at("radius_m").get<double>() + 0.005);  // mixed pixels at the thin edge
  // Defaults leave the scene untouched (v1 behaviour).
  const auto plain = cropsim::observe::scan(mesh, Json{{"profile", "triangulation_pheno4d"}}, 3, 31);
  for (const auto& p : plain.points) REQUIRE(p.organ_class <= 2);
}
