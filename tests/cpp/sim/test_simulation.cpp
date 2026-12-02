#include <cstring>
#include <filesystem>
#include <fstream>
#include <limits>
#include <set>
#include <sstream>

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include "cropsim/sim/simulation.hpp"
using namespace cropsim::sim;
namespace {
std::filesystem::path root() {
  return std::filesystem::path(__FILE__).parent_path().parent_path().parent_path().parent_path();
}
std::filesystem::path output() {
  auto path = std::filesystem::current_path() / "native-test-output";
  std::filesystem::create_directories(path);
  return path;
}
Json spec(const std::string& crop, const std::string& variant = "B") {
  return {{"template", (root() / "data" / "crops" / crop / (crop + ".yaml")).string()},
          {"seed", 42},
          {"variant", variant}};
}
} // namespace
TEST_CASE("Philox4x32-10 matches published zero-vector known answer", "[rng]") {
  auto r = philox(0, 0, 0);
  REQUIRE(r[0] == 0x6627e8d5u);
  REQUIRE(r[1] == 0xe169c58du);
  REQUIRE(r[2] == 0xbc57ac4cu);
  REQUIRE(r[3] == 0x9b00dbd8u);
  REQUIRE(uniform(5, 1, 7) != uniform(5, 2, 7));
}
TEST_CASE("Run specifications preserve the full unsigned 64-bit seed range", "[rng]") {
  auto selected = spec("tomato", "F");
  selected["seed"] = std::numeric_limits<uint64_t>::max();
  Simulation first(selected), replay(selected);
  first.run_to(30);
  replay.run_to(15);
  replay.run_to(30);
  REQUIRE(first.diagnostics()["seed"].get<uint64_t>() == std::numeric_limits<uint64_t>::max());
  REQUIRE(first.diagnostics()["software"]["git_hash"].is_string());
  REQUIRE(first.diagnostics()["software"]["abi"] == "0.1");
  REQUIRE(first.snapshot(30) == replay.snapshot(30));
  auto json_path = output() / "unsigned-seed.json";
  write_json(json_path, selected);
  auto from_json = read_document(json_path.string());
  REQUIRE(from_json["seed"].is_number_unsigned());
  REQUIRE(from_json["seed"].get<uint64_t>() == std::numeric_limits<uint64_t>::max());
  Simulation file_replay(from_json);
  file_replay.run_to(30);
  REQUIRE(file_replay.snapshot(30) == first.snapshot(30));
  auto yaml_path = output() / "unsigned-seed.yaml";
  { std::ofstream yaml(yaml_path); yaml << "seed: 18446744073709551615\n"; }
  REQUIRE(read_document(yaml_path.string())["seed"].get<uint64_t>() == std::numeric_limits<uint64_t>::max());
  selected["seed"] = -1;
  REQUIRE_THROWS(Simulation(selected));
}
TEST_CASE("Unit conversions and development clocks remain physically explicit", "[clock]") {
  REQUIRE(unit_scale("cm") == .01);
  REQUIRE_THROWS(unit_scale("furlong"));
  Json c{{"form", "log_rate"},
         {"parameters", {{"a", {{"v", -.296}}}, {"b", {{"v", .1454}}}, {"c", {{"v", -.001}}}}}};
  REQUIRE(clock_rate(c, 20, 1) == Catch::Approx(.138579472574));
  REQUIRE(clock_rate(c, -1) == 0);
  Json beta{{"form", "beta"},
            {"parameters", {{"base", {{"v", 0}}}, {"optimum", {{"v", 28}}}, {"maximum", {{"v", 40}}}}}};
  REQUIRE(clock_rate(beta, 28) == Catch::Approx(1));
  REQUIRE(clock_rate(beta, 40) == 0);
}
TEST_CASE("Crop templates schema and evidence records validate", "[template]") {
  for (const auto* crop : {"tomato", "maize", "potato"}) {
    auto j = read_document(spec(crop)["template"].get<std::string>());
    auto result = validate_template(j);
    INFO(result.dump(2));
    REQUIRE(result["valid"] == true);
    j["crop"]["scientific_name"]["conf"] = "sourced-ish";
    REQUIRE(validate_template(j)["valid"] == false);
  }
}
TEST_CASE("Unknown inputs and malformed scenario settings fail before simulation", "[validation]") {
  auto s = spec("tomato");
  s["variant"] = "X";
  REQUIRE_THROWS(Simulation(s));
  s = spec("tomato");
  s["typo"] = true;
  REQUIRE_THROWS(Simulation(s));
  s = spec("tomato");
  s["environment"] = {{"water_stress", 1.1}};
  REQUIRE_THROWS(Simulation(s));
  s = spec("tomato");
  s["max_days"] = 0;
  REQUIRE_THROWS(Simulation(s));
  s = spec("tomato");
  s["overrides"] = {{"/missing", {{"v", 1}, {"conf", "D"}}}};
  REQUIRE_THROWS(Simulation(s));
}
TEST_CASE("Daily state remains immutable and deterministic across incremental runs", "[determinism]") {
  Simulation a(spec("tomato")), b(spec("tomato"));
  a.run_to(50);
  auto old = a.snapshot(50);
  a.run_to(120);
  b.run_to(120);
  REQUIRE(a.snapshot(50) == old);
  REQUIRE(a.snapshot(120) == b.snapshot(120));
  REQUIRE(hash128(a.snapshot(120).dump()) == hash128(b.snapshot(120).dump()));
  REQUIRE_THROWS(a.at(121));
  REQUIRE_THROWS(a.run_to(5001));
}
TEST_CASE("Crop-specific maturity and harvest are not universal plant death", "[lifecycle]") {
  std::set<int> ends;
  for (const auto* crop : {"tomato", "maize", "potato"}) {
    Simulation s(spec(crop));
    s.run_to(s.last_day());
    auto j = s.snapshot(s.current_day());
    INFO(j["lifecycle"].dump());
    ends.insert(s.current_day());
    REQUIRE(j["lifecycle"]["terminal"] == true);
    REQUIRE(j["lifecycle"]["stop_reason"] == "management_termination");
    REQUIRE(s.current_day() != 200);
    int first = j["lifecycle"]["first_harvest_day"];
    REQUIRE(s.snapshot(first)["lifecycle"]["terminal"] == false);
    if (crop == std::string("tomato")) {
      REQUIRE(j["lifecycle"]["physiological_maturity_day"].is_null());
      REQUIRE(j["metrics"]["harvest_g"].get<double>() > 0);
      int harvests = 0;
      for (int d = 0; d <= s.current_day(); ++d)
        for (const auto& e : s.at(d).events)
          if (e["kind"] == "harvest") ++harvests;
      REQUIRE(harvests > 1);
    } else {
      int m = j["lifecycle"]["physiological_maturity_day"];
      REQUIRE(s.snapshot(m)["lifecycle"]["terminal"] == false);
    }
  }
  REQUIRE(ends.size() == 3);
}
TEST_CASE("Run safety limit is reported independently from biology", "[lifecycle]") {
  auto p = spec("tomato");
  p["max_days"] = 30;
  Simulation s(p);
  s.run_to(30);
  REQUIRE(s.snapshot(30)["lifecycle"]["stop_reason"] == "safety_limit");
  REQUIRE(s.snapshot(30)["lifecycle"]["physiological_maturity_day"].is_null());
}
TEST_CASE("Selected physiological maturity endpoint follows actual temperature-sensitive events", "[lifecycle]") {
  auto selected = spec("maize");
  selected["overrides"] = {{"/phenology/lifecycle/endpoint_kind", {{"v", "physiological_maturity"}, {"conf", "D"}}}};
  Simulation reference(selected);
  reference.run_to(reference.last_day());
  REQUIRE(reference.current_day() == 120);
  auto snapshot = reference.snapshot(reference.current_day());
  REQUIRE(snapshot["lifecycle"]["stop_reason"] == "physiological_maturity");
  REQUIRE(snapshot["lifecycle"]["last_day"] == 120);
  REQUIRE(snapshot["lifecycle"]["planned_terminal_day"].is_null());
  REQUIRE(snapshot["lifecycle"]["physiological_maturity_day"] == 120);
  REQUIRE(reference.at(120).events.back()["plant_terminated"] == false);
  selected["environment"] = {{"temperature", 25}};
  Simulation warm(selected);
  warm.run_to(warm.last_day());
  REQUIRE(warm.current_day() < reference.current_day());
  selected["environment"] = {{"temperature", 12}};
  Simulation cold(selected);
  cold.run_to(cold.last_day());
  REQUIRE(cold.current_day() == 150);
  REQUIRE(cold.snapshot(150)["lifecycle"]["physiological_maturity_day"].is_null());
  REQUIRE(cold.snapshot(150)["lifecycle"]["stop_reason"] == "management_termination");
  auto tomato = spec("tomato");
  tomato["overrides"] = selected["overrides"];
  REQUIRE_THROWS(Simulation(tomato));
}
TEST_CASE("Botanical yield anchors hold for all crops", "[architecture]") {
  for (const auto* crop : {"tomato", "maize", "potato"}) {
    Simulation s(spec(crop));
    s.run_to(110);
    const auto& organs = s.at(110).organs;
    bool found = false;
    for (const auto& o : organs) {
      if (crop == std::string("tomato") && o.type == "fruit") {
        found = true;
        REQUIRE(o.a.z > 0);
        REQUIRE(organs.at(o.parent - 1).type == "inflorescence");
      }
      if (crop == std::string("potato") && o.type == "tuber") {
        found = true;
        REQUIRE(o.a.z < 0);
        const auto& stolon = organs.at(o.parent - 1);
        REQUIRE(stolon.type == "stolon");
        REQUIRE(stolon.b.x == o.a.x);
        REQUIRE(stolon.b.z == o.a.z);
      }
      if (crop == std::string("maize") && o.type == "ear") {
        found = true;
        REQUIRE(o.a.z > 0);
        REQUIRE(organs.at(o.parent - 1).type == "stem");
        double tassel = 0;
        for (const auto& p : organs)
          if (p.type == "tassel") tassel = p.a.z;
        REQUIRE(tassel > o.a.z);
      }
    }
    REQUIRE(found);
  }
}
TEST_CASE("Named cultivar overrides retain sourced clocks and lifecycle differences", "[paramset]") {
  for (const auto* name : {"calypso", "counter", "merlice", "determinate_reference"}) {
    auto p = spec("tomato");
    p["paramset"] = name;
    Simulation s(p);
    s.run_to(50);
    REQUIRE(s.at(50).leaf_count > 0);
    if (name == std::string("determinate_reference")) {
      s.run_to(s.last_day());
      REQUIRE(s.current_day() < 250);
    }
  }
}
TEST_CASE("Environment stress and clock temperature affect development", "[environment]") {
  auto p = spec("tomato");
  p["environment"] = {{"temperature", 20}, {"water_stress", 1}};
  Simulation a(p);
  p["environment"]["water_stress"] = .25;
  Simulation b(p);
  a.run_to(60);
  b.run_to(60);
  REQUIRE(a.at(60).leaf_count > b.at(60).leaf_count);
  p["environment"] = {{"temperature", 15}};
  Simulation c(p);
  c.run_to(60);
  REQUIRE(a.at(60).leaf_count > c.at(60).leaf_count);
}
TEST_CASE("F B S variants expose deterministic distinct model behavior", "[variant]") {
  Simulation f(spec("tomato", "F")), b(spec("tomato", "B")), s(spec("tomato", "S"));
  f.run_to(90);
  b.run_to(90);
  s.run_to(90);
  REQUIRE(f.snapshot(90) != b.snapshot(90));
  REQUIRE(s.at(90).carbon_g > 0);
  REQUIRE(s.at(90).biomass_g <= b.at(90).biomass_g);
  REQUIRE(s.diagnostics()["limits"].get<std::string>().find("No validated yield") != std::string::npos);
}
TEST_CASE("Meshes preserve coordinates winding labels and valid bounds", "[mesh]") {
  Simulation s(spec("tomato"));
  s.run_to(80);
  auto core = s.mesh(80), unity = s.mesh(80, 1);
  REQUIRE(core.vertices.size() > 500);
  REQUIRE(core.vertices.size() == unity.vertices.size());
  REQUIRE(core.indices.size() % 3 == 0);
  for (size_t i = 0; i < core.vertices.size(); ++i) {
    auto a = core.vertices[i], b = unity.vertices[i];
    REQUIRE(a.x == b.x);
    REQUIRE(a.y == b.z);
    REQUIRE(a.z == b.y);
    REQUIRE(a.organ_id > 0);
    REQUIRE(std::isfinite(a.x));
  }
  for (size_t i = 0; i < core.indices.size(); i += 3) {
    REQUIRE(core.indices[i] < core.vertices.size());
    REQUIRE(core.indices[i + 1] == unity.indices[i + 2]);
  }
  REQUIRE(core.bounds[2] < 0);
  REQUIRE(core.bounds[5] > 0);
  REQUIRE_THROWS(s.mesh(80, 9));
}
TEST_CASE("Analytic triangle target has exact distance normal and occlusion", "[lidar]") {
  Mesh m;
  m.vertices = {{-1, -1, 0, 0, 0, 1, 0, 8}, {1, -1, 0, 0, 0, 1, 0, 8}, {0, 1, 0, 0, 0, 1, 0, 8}};
  m.indices = {0, 1, 2};
  auto h = intersect(m, {0, 0, 2}, {0, 0, -1});
  REQUIRE(h.distance == Catch::Approx(2));
  REQUIRE(h.organ_id == 8);
  REQUIRE(h.normal.z == Catch::Approx(1));
  REQUIRE(intersect(m, {3, 0, 2}, {0, 0, -1}).distance == 0);
  REQUIRE(intersect(m, {0, 0, 2}, {0, 0, -1}, 1).distance == 0);
}
TEST_CASE("TLS returns geometry hits and reproducible seeded noise", "[lidar]") {
  Mesh m;
  m.vertices = {{-10, -10, 0, 0, 0, 1, 0, 1}, {10, -10, 0, 0, 0, 1, 0, 1}, {0, 10, 0, 0, 0, 1, 0, 1}};
  m.indices = {0, 1, 2};
  Json scanner{{"positions", {{0, 0, 2}}},
               {"target", {0, 0, 0}},
               {"angular_step_deg", 5},
               {"fov_deg", 20},
               {"range_noise_m", .001}};
  auto a = scan(m, scanner, 5, 42), b = scan(m, scanner, 5, 42);
  REQUIRE(a.size() == 25);
  REQUIRE(b.size() == a.size());
  for (size_t i = 0; i < a.size(); ++i) {
    REQUIRE(a[i].z == b[i].z);
    REQUIRE(std::abs(a[i].z) < .01);
    REQUIRE(a[i].organ_id == 1);
  }
  scanner["angular_step_deg"] = 0;
  REQUIRE_THROWS(scan(m, scanner, 5, 42));
}
TEST_CASE("Mesh and point export produce independently readable records", "[export]") {
  auto dir = output() / "test-export";
  std::filesystem::create_directories(dir);
  Simulation s(spec("potato"));
  s.run_to(80);
  auto m = s.mesh(80);
  export_mesh(m, dir / "plant.obj", "obj");
  export_mesh(m, dir / "plant.ply", "ply");
  std::ifstream f(dir / "plant.obj");
  std::string line;
  size_t vertices = 0, faces = 0;
  while (std::getline(f, line)) {
    if (line.rfind("v ", 0) == 0) ++vertices;
    if (line.rfind("f ", 0) == 0) ++faces;
  }
  REQUIRE(vertices == m.vertices.size());
  REQUIRE(faces == m.indices.size() / 3);
  export_points({{1, 2, 3, .5, 7, 2, 80}}, dir / "points.csv", "csv");
  std::ifstream p(dir / "points.csv");
  std::getline(p, line);
  REQUIRE(line == "x,y,z,intensity,organ_id,organ_class,day");
  std::getline(p, line);
  REQUIRE(line == "1,2,3,0.5,7,2,80");
  export_points({{1.23456789012345, 2, 3, .5, 70001, 2, 80}}, dir / "points.ply", "ply");
  std::ifstream cloud(dir / "points.ply");
  std::vector<std::string> properties;
  while (std::getline(cloud, line) && line != "end_header") {
    std::istringstream declaration(line);
    std::string kind, type, name;
    if (declaration >> kind >> type >> name && kind == "property") properties.push_back(name);
  }
  const std::vector<std::string> expected_properties{"x", "y", "z", "intensity", "organ_id", "organ_class", "day"};
  REQUIRE(properties == expected_properties);
  REQUIRE(std::getline(cloud, line));
  std::istringstream values(line);
  std::vector<double> record;
  double value;
  while (values >> value) record.push_back(value);
  REQUIRE(record.size() == properties.size());
  REQUIRE(record[0] == 1.23456789012345);
  REQUIRE(record[4] == 70001);
  REQUIRE(record[5] == 2);
  REQUIRE(record[6] == 80);
  export_mesh(m, dir / "plant.gltf", "gltf");
  auto gltf = read_document((dir / "plant.gltf").string());
  REQUIRE(gltf["asset"]["version"] == "2.0");
  REQUIRE(gltf["accessors"][0]["count"] == m.vertices.size());
  REQUIRE(std::filesystem::file_size(dir / "plant.bin") == gltf["buffers"][0]["byteLength"].get<uint64_t>());
  REQUIRE_THROWS(export_mesh(m, dir / "plant.bad", "bad"));
}

TEST_CASE("Scenario topping and harvest modify management without inventing mortality", "[scenario]") {
  auto p = spec("tomato");
  p["scenario"] = {{"topping", true}, {"truss_limit", 2}, {"harvest", "keep_ripe"}};
  Simulation s(p);
  s.run_to(150);
  int trusses = 0;
  for (const auto& o : s.at(150).organs)
    if (o.type == "inflorescence") ++trusses;
  REQUIRE(trusses == 2);
  REQUIRE(s.at(150).harvest_g == 0);
  REQUIRE(s.snapshot(150)["lifecycle"]["terminal"] == false);
  p["scenario"] = {{"truss_limit", 1000}};
  REQUIRE_THROWS(Simulation(p));
}
#include "cropsim/lsystem/lsystem.hpp"
TEST_CASE("Parametric L-system preserves branch parentage scaling and deterministic lineage", "[lsystem]") {
  using namespace cropsim::lsystem;
  Rules rules{{'F',
               {{1,
                 {{'F', .5, .7, 1},
                  {'[', 1, 1, 1},
                  {'+', 1, 1, 1},
                  {'F', .5, .7, 1},
                  {']', 1, 1, 1},
                  {'F', .5, .7, 1}}}}}};
  auto a = derive({{'F', 1, .01, 1}}, rules, 2, 42), b = derive({{'F', 1, .01, 1}}, rules, 2, 42);
  REQUIRE(a.size() == b.size());
  for (size_t i = 0; i < a.size(); ++i) REQUIRE(a[i].lineage == b[i].lineage);
  auto segments = interpret(a, {0, 0, 0}, {0, 0, 1}, .5);
  REQUIRE(segments.size() == 9);
  REQUIRE(segments[0].end.z == Catch::Approx(.25));
  REQUIRE(segments[0].radius == Catch::Approx(.0049));
  REQUIRE(segments[1].parent == 1);
  REQUIRE_THROWS(derive({{'F', 1, 1, 1}}, rules, 5, 42, 10));
  REQUIRE_THROWS(interpret({{']', 1, 1, 1}}, {0, 0, 0}, {0, 0, 1}, .5));
}
TEST_CASE("S dry matter balance closes and explicit PAR equals half global radiation", "[carbon]") {
  for (const auto* crop : {"tomato", "maize", "potato"}) {
    auto p = spec(crop, "S");
    Simulation s(p);
    s.run_to(140);
    for (int day = 0; day <= s.current_day(); ++day) {
      const auto& d = s.at(day);
      REQUIRE(d.seed_source_dry_g + d.assimilated_dry_g ==
              Catch::Approx(d.dry_biomass_g + d.harvest_dry_g + d.removed_dry_g + d.reserve_dry_g +
                            d.respired_dry_g)
                  .margin(1e-7));
    }
    p["environment"] = {{"radiation_mj_m2_day", 15}};
    Simulation a(p);
    p["environment"] = {{"par_mj_m2_day", 7.5}};
    Simulation b(p);
    a.run_to(50);
    b.run_to(50);
    REQUIRE(a.at(50).assimilated_dry_g == b.at(50).assimilated_dry_g);
  }
}
TEST_CASE("Thermal lifecycle shifts emergence and maturity but never management endpoint",
          "[lifecycle][temperature]") {
  auto p = spec("maize");
  p["environment"] = {{"temperature", 25}};
  Simulation warm(p);
  p["environment"]["temperature"] = 15;
  Simulation cool(p);
  warm.run_to(warm.last_day());
  cool.run_to(cool.last_day());
  auto a = warm.snapshot(warm.current_day()), b = cool.snapshot(cool.current_day());
  REQUIRE(warm.current_day() == cool.current_day());
  REQUIRE(a["lifecycle"]["actual_emergence_day"].get<int>() <
          b["lifecycle"]["actual_emergence_day"].get<int>());
  REQUIRE(a["lifecycle"]["physiological_maturity_day"].is_number());
  REQUIRE(b["lifecycle"]["physiological_maturity_day"].is_null());
  REQUIRE(a["lifecycle"]["reference_physiological_maturity_day"] ==
          b["lifecycle"]["reference_physiological_maturity_day"]);
}
TEST_CASE("Standalone bundles retain history and resume without external templates", "[bundle]") {
  Simulation a(spec("tomato", "S"));
  a.run_to(90);
  auto bundle = a.bundle();
  bundle["run_spec"]["template"] = "Z:/missing/moved/template.yaml";
  auto b = Simulation::from_bundle(bundle);
  for (int d = 0; d <= 90; ++d) REQUIRE(a.snapshot(d) == b.snapshot(d));
  a.run_to(120);
  b.run_to(120);
  REQUIRE(a.snapshot(120) == b.snapshot(120));
  bundle["frames"][0]["day"] = 7;
  REQUIRE_THROWS(Simulation::from_bundle(bundle));
}
TEST_CASE("Fractional mesh changes geometry while stored daily states remain immutable",
          "[mesh][interpolation]") {
  Simulation s(spec("tomato"));
  s.run_to(41);
  auto before = s.snapshot(40);
  auto a = s.mesh(40), half = s.mesh(40, 0, 1, 0, .5), b = s.mesh(41, 0, 1);
  REQUIRE(half.vertices.size() == b.vertices.size());
  REQUIRE(s.snapshot(40) == before);
  REQUIRE(half.bounds[5] >= a.bounds[5]);
  for (const auto& v : half.vertices) {
    REQUIRE(std::isfinite(v.x));
    REQUIRE(std::isfinite(v.y));
    REQUIRE(std::isfinite(v.z));
  }
  REQUIRE_THROWS(s.mesh(41, 0, 1, 0, .5));
  REQUIRE_THROWS(s.mesh(40, 0, 1, 0, -.1));
}
TEST_CASE("Day memory budget fails transactionally while retained days remain available", "[memory]") {
  auto p = spec("tomato");
  p["memory_budget_bytes"] = 10000;
  Simulation s(p);
  REQUIRE_THROWS(s.run_to(100));
  int day = s.current_day();
  auto snapshot = s.snapshot(day);
  REQUIRE(day < 100);
  REQUIRE_THROWS(s.run_to(100));
  REQUIRE(s.current_day() == day);
  REQUIRE(s.snapshot(day) == snapshot);
  REQUIRE(s.state_bytes() <= 10000);
}
TEST_CASE("Per-organ variants compose geometry and whole-plant carbon without shifting RNG streams",
          "[variant][mixing]") {
  auto p = spec("tomato");
  p["variants"] = {{"roots", "F"}, {"leaves", "B"}, {"fruit", "S"}};
  Simulation mixed(p), repeat(p);
  mixed.run_to(90);
  repeat.run_to(90);
  REQUIRE(mixed.snapshot(90) == repeat.snapshot(90));
  REQUIRE(mixed.snapshot(90)["variants"]["roots"] == "F");
  REQUIRE(mixed.at(90).assimilated_dry_g > 0);
  int roots = 0;
  for (const auto& o : mixed.at(90).organs)
    if (o.type == "root") ++roots;
  REQUIRE(roots > 20);
  const auto& d = mixed.at(90);
  REQUIRE(
      d.seed_source_dry_g + d.assimilated_dry_g ==
      Catch::Approx(d.dry_biomass_g + d.harvest_dry_g + d.removed_dry_g + d.reserve_dry_g + d.respired_dry_g)
          .margin(1e-8));
  p["variants"] = {{"alien", "F"}};
  REQUIRE_THROWS(Simulation(p));
}
TEST_CASE("UTF8 template paths and named parameter sets load without locale conversion", "[unicode]") {
  auto dir = output() / std::filesystem::path(u8"native_árvíztűrő_测试");
  std::filesystem::create_directories(dir);
  std::filesystem::copy(root() / "data/crops/tomato", dir / "tomato",
                        std::filesystem::copy_options::recursive |
                            std::filesystem::copy_options::overwrite_existing);
  auto path = (dir / "tomato/tomato.yaml").u8string();
  Json p{{"template", std::string(path.begin(), path.end())}, {"paramset", "calypso"}};
  Simulation s(p);
  s.run_to(30);
  REQUIRE(s.at(30).leaf_count > 0);
  p.erase("paramset");
  Simulation automatic(p);
  automatic.run_to(30);
  REQUIRE(automatic.at(30).leaf_count > 0);
}
TEST_CASE("Reference BVH agrees with independent brute triangle traversal", "[lidar][bvh]") {
  Simulation s(spec("tomato"));
  s.run_to(50);
  auto mesh = s.mesh(50, 0, 2);
  for (uint64_t i = 0; i < 80; ++i) {
    Vec origin{2 * uniform(42, 1, i) - 1, 2 * uniform(42, 2, i) - 1, 2 * uniform(42, 3, i)};
    Vec direction{-origin.x, -origin.y, .5 - origin.z};
    auto a = intersect(mesh, origin, direction), b = intersect_accelerated(mesh, origin, direction);
    REQUIRE(a.distance == Catch::Approx(b.distance).margin(1e-9));
    REQUIRE(a.organ_id == b.organ_id);
  }
}
#ifdef CROPSIM_LASZIP_ENABLED
TEST_CASE("LAS14 point format6 and compressed LAZ retain labelled records", "[export][las]") {
  auto dir = output() / "test-export";
  std::filesystem::create_directories(dir);
  std::vector<Point> points{{1.25, 2.5, -.125, .5, 123456, 3, 140}, {1.5, 2.75, .25, .25, 42, 2, 141}};
  export_points(points, dir / "points.las", "las");
  export_points(points, dir / "points.laz", "laz");
  std::ifstream file(dir / "points.las", std::ios::binary);
  std::array<char, 375> header{};
  file.read(header.data(), 375);
  REQUIRE(std::string(header.data(), 4) == "LASF");
  REQUIRE(static_cast<unsigned char>(header[24]) == 1);
  REQUIRE(static_cast<unsigned char>(header[25]) == 4);
  REQUIRE(static_cast<unsigned char>(header[104]) == 6);
  uint64_t count = 0;
  std::memcpy(&count, header.data() + 247, 8);
  REQUIRE(count == 2);
  uint32_t offset = 0;
  std::memcpy(&offset, header.data() + 96, 4);
  file.seekg(offset);
  std::array<char, 38> record{};
  file.read(record.data(), 38);
  uint32_t id = 0;
  std::memcpy(&id, record.data() + 30, 4);
  REQUIRE(id == 123456);
  REQUIRE(std::filesystem::file_size(dir / "points.laz") > 375);
}
#endif

TEST_CASE("TLS labels preserve botanical organ class and unique organ id", "[lidar][labels]") {
  Simulation s(spec("tomato"));
  s.run_to(90);
  auto mesh = s.mesh(90, 0, 2);
  Json scanner{{"positions", {{2, 0, 1}, {0, 2, 1}, {-2, 0, 1}}},
               {"target", {0, 0, .7}},
               {"angular_step_deg", 1},
               {"fov_deg", 45}};
  auto points = scan(mesh, scanner, 90, 42);
  REQUIRE(points.size() > 10);
  bool leaf = false;
  for (const auto& p : points) {
    REQUIRE(p.organ_id > 0);
    REQUIRE(p.organ_class > 0);
    REQUIRE(p.organ_class <= 15);
    REQUIRE(p.organ_class == mesh.organ_classes.at(p.organ_id));
    if (p.organ_class == 2) leaf = true;
  }
  REQUIRE(leaf);
}
TEST_CASE("Invalid physical dimensions fail explicitly and centimetres convert to metres",
          "[validation][units]") {
  auto p = spec("tomato");
  p["overrides"] = {{"/phenology/simulation/leaf_length_m", {{"v", 0}, {"unit", "m"}, {"conf", "D"}}}};
  Simulation bad(p);
  REQUIRE_THROWS(bad.run_to(30));
  p["overrides"]["/phenology/simulation/leaf_length_m"] = {{"v", 40}, {"unit", "cm"}, {"conf", "D"}};
  Simulation reference(spec("tomato"));
  p["overrides"]["/phenology/simulation/leaf_length_m"]["v"] =
      reference.crop_template()["phenology"]["simulation"]["leaf_length_m"]["v"].get<double>() * 100;
  Simulation converted(p);
  converted.run_to(30);
  reference.run_to(30);
  REQUIRE(converted.snapshot(30)["metrics"]["leaf_area_m2"] ==
          Catch::Approx(reference.snapshot(30)["metrics"]["leaf_area_m2"].get<double>()).margin(1e-12));
}
TEST_CASE("Weather CSV drives daily temperature radiation stress and survives bundle relocation",
          "[weather]") {
  auto path = output() / "test-weather.csv";
  {
    std::ofstream f(path);
    f << "day,temperature_degC,radiation_mj_m2_day,water_stress,nitrogen_stress\n";
    for (int d = 1; d <= 40; ++d) f << d << "," << (d < 20 ? 15 : 25) << ",12,0.5,0.8\n";
  }
  auto utf8 = path.u8string();
  auto p = spec("tomato", "S");
  p["environment"] = {{"mode", "weather_file"}, {"weather_file", std::string(utf8.begin(), utf8.end())}};
  Simulation s(p);
  s.run_to(30);
  REQUIRE(s.at(10).temperature == 15);
  REQUIRE(s.at(30).temperature == 25);
  auto j = s.bundle();
  j["run_spec"]["environment"]["weather_file"] = "Z:/missing.csv";
  auto loaded = Simulation::from_bundle(j);
  loaded.run_to(40);
  s.run_to(40);
  REQUIRE(loaded.snapshot(40) == s.snapshot(40));
  REQUIRE_THROWS(s.run_to(41));
  {
    std::ofstream f(path);
    f << "day,temperature_degC\n2,20\n";
  }
  REQUIRE_THROWS(read_weather_csv(std::string(utf8.begin(), utf8.end())));
}
TEST_CASE("S seedlings establish a photosynthetic source and darkness cannot create carbon",
          "[carbon][seedling]") {
  auto p = spec("tomato", "S");
  Simulation light(p);
  light.run_to(200);
  REQUIRE(light.at(90).assimilated_dry_g > 1);
  REQUIRE(light.at(200).harvest_g > 0);
  p["environment"] = {{"par_mj_m2_day", 0}};
  Simulation dark(p);
  dark.run_to(90);
  REQUIRE(dark.at(90).assimilated_dry_g == 0);
  REQUIRE(dark.at(90).dry_biomass_g <= dark.at(90).seed_source_dry_g + 1e-10);
  REQUIRE(light.snapshot(90)["metrics"]["leaf_area_m2"].get<double>() >
          dark.snapshot(90)["metrics"]["leaf_area_m2"].get<double>());
  auto illuminated = light.mesh(90, 0, 1, uint64_t{1} << 1), unlit = dark.mesh(90, 0, 1, uint64_t{1} << 1);
  REQUIRE(illuminated.bounds[3] - illuminated.bounds[0] > unlit.bounds[3] - unlit.bounds[0]);
  double light_fruit_radius = 0, dark_fruit_radius = 0;
  for (const auto& o : light.at(90).organs)
    if (o.type == "fruit") light_fruit_radius = std::max(light_fruit_radius, o.radius);
  for (const auto& o : dark.at(90).organs)
    if (o.type == "fruit") dark_fruit_radius = std::max(dark_fruit_radius, o.radius);
  REQUIRE(light_fruit_radius > dark_fruit_radius);
  REQUIRE(dark_fruit_radius == 0);
}
TEST_CASE("TLS angular raster always includes exact target ray for uneven requested spacing",
          "[lidar][raster]") {
  Mesh m;
  m.vertices = {{-.0001f, -.0001f, 0, 0, 0, 1, 0, 1},
                {.0001f, -.0001f, 0, 0, 0, 1, 0, 1},
                {0, .0001f, 0, 0, 0, 1, 0, 1}};
  m.indices = {0, 1, 2};
  m.organ_classes[1] = 2;
  Json scanner{{"positions", {{2, 0, 1}}}, {"target", {0, 0, 0}}, {"angular_step_deg", .75}, {"fov_deg", 65}};
  auto points = scan(m, scanner, 1, 42);
  REQUIRE(points.size() == 1);
  REQUIRE(points[0].organ_id == 1);
  REQUIRE(points[0].organ_class == 2);
}
