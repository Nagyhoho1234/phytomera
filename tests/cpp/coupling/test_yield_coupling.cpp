// Track C3: coupling of yield model Y (Vanthoor 2011) to the botanical tomato architecture.
#include <algorithm>
#include <cmath>
#include <filesystem>
#include <map>
#include <optional>

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_string.hpp>

#include "cropsim/coupling/yield_coupler.hpp"
#include "cropsim/sim/simulation.hpp"

using Catch::Approx;
using cropsim::sim::Json;
using cropsim::sim::Simulation;
namespace K = cropsim::coupling;
namespace Y = cropsim::yield;

namespace {
const auto root = std::filesystem::path(__FILE__).parent_path().parent_path().parent_path().parent_path();
std::string str(const std::filesystem::path& p) {
  const auto u = p.lexically_normal().u8string();
  return std::string(u.begin(), u.end());
}

Json coupled_spec() {
  auto spec = cropsim::sim::read_document(str(root / "examples" / "yield" / "coupled_spring_greenhouse.json"));
  spec["template"] = str(root / "data" / "crops" / "tomato" / "tomato.yaml");
  spec["hourly_weather_file"] = str(root / "examples" / "yield" / "forcing" / "greenhouse_spring.csv");
  spec["yield"]["params"] = str(root / "data" / "params" / "yield" / "tomato" / "vanthoor2011.yaml");
  return spec;
}

K::YieldArchitectureCoupler make_coupler(int start_day = 1, std::optional<double> tsum = std::nullopt) {
  auto loaded = Y::load_params(str(root / "data" / "params" / "yield" / "tomato" / "vanthoor2011.yaml"));
  auto forcing = Y::read_forcing_csv(str(root / "examples" / "yield" / "forcing" / "greenhouse_spring.csv"));
  K::Options o;
  o.start_day = start_day;
  o.days = 60;
  o.n_plants = 2.5;
  o.lai_max = 3.0;
  o.t_can_sum = tsum;
  return K::YieldArchitectureCoupler(std::move(loaded), std::move(forcing), o);
}

std::vector<K::OrganIn> toy_organs(int day, int fruits_born_every = 7) {
  std::vector<K::OrganIn> v;
  std::uint32_t id = 1;
  v.push_back({id++, K::OrganKind::stem_root, 0, 5.0, 0, 0});
  v.push_back({id++, K::OrganKind::stem_root, 0, 3.0, 0, 0});
  for (int l = 0; l < 6; ++l) v.push_back({id++, K::OrganKind::leaf, l, 0.02 + 0.005 * l, 0.036, 1.0});
  for (int born = 0; born <= day; born += fruits_born_every)
    for (int f = 0; f < 9; ++f) v.push_back({id++, K::OrganKind::fruit, born, 0, 0, 0});
  return v;
}

double sum_dry(const K::DayResult& r, std::initializer_list<K::OrganKind> kinds, const std::vector<K::OrganIn>& in) {
  double s = 0;
  for (const auto& o : r.organs)
    for (const auto& i : in)
      if (i.id == o.id && std::find(kinds.begin(), kinds.end(), i.kind) != kinds.end()) s += o.dry_g;
  return s;
}

Json run_coupled(const Json& spec) {
  Simulation s(spec);
  s.run_to(s.last_day());
  return s.bundle();
}

std::string first_diff(const Json& a, const Json& b, const std::string& path = "") {
  if (a.type() != b.type()) return path + " (type)";
  if (a.is_object()) {
    for (auto it = a.begin(); it != a.end(); ++it) {
      if (!b.contains(it.key())) return path + "/" + it.key() + " (missing)";
      auto d = first_diff(it.value(), b.at(it.key()), path + "/" + it.key());
      if (!d.empty()) return d;
    }
    for (auto it = b.begin(); it != b.end(); ++it)
      if (!a.contains(it.key())) return path + "/" + it.key() + " (extra)";
    return {};
  }
  if (a.is_array()) {
    if (a.size() != b.size()) return path + " (size)";
    for (std::size_t i = 0; i < a.size(); ++i) {
      auto d = first_diff(a[i], b[i], path + "/" + std::to_string(i));
      if (!d.empty()) return d;
    }
    return {};
  }
  return a == b ? std::string{} : path + ": " + a.dump() + " vs " + b.dump();
}

bool alive(const Json& o) { return !o.at("harvested").get<bool>() && !o.at("removed").get<bool>(); }
}  // namespace

TEST_CASE("Coupler closure: organ dry matter equals the Y pools every day", "[yield-coupling]") {
  auto c = make_coupler(1, -50.0);  // early generative onset so that fruit exist within 60 days
  for (int d = 1; d <= 60; ++d) {
    const auto in = toy_organs(d);
    K::InitHint hint{0.2, 1.0};
    const auto r = c.advance(d, in, hint);
    c.commit();
    const double fruit = sum_dry(r, {K::OrganKind::fruit}, in);
    CHECK(fruit + r.fruit_dm_unplaced_g == Approx(r.y_fruit_dm_g_plant).epsilon(1e-12).margin(1e-12));
    CHECK(sum_dry(r, {K::OrganKind::leaf}, in) == Approx(r.y_leaf_dm_g_plant).epsilon(1e-12));
    CHECK(sum_dry(r, {K::OrganKind::stem_root}, in) == Approx(r.y_stem_dm_g_plant).epsilon(1e-12));
    CHECK(r.closure.carbon < 1e-9);
  }
}

TEST_CASE("Coupler: older fruit carry more dry matter than younger fruit, ripe only at stage >= 1", "[yield-coupling]") {
  auto c = make_coupler(1, 200.0);
  K::DayResult last;
  std::vector<K::OrganIn> in;
  for (int d = 1; d <= 60; ++d) {
    in = toy_organs(d, 20);
    last = c.advance(d, in, {0.2, 1.0});
    c.commit();
  }
  // fruit born on day 0 vs day 20 vs day 40: strictly ordered masses, same truss => same stage within a truss
  std::vector<double> by_birth;
  for (int born : {0, 20, 40}) {
    for (const auto& i : in)
      if (i.kind == K::OrganKind::fruit && i.birth_day == born)
        for (const auto& o : last.organs)
          if (o.id == i.id) {
            by_birth.push_back(o.dry_g);
            break;
          }
  }
  REQUIRE(by_birth.size() >= 27);
  CHECK(by_birth[0] > by_birth[9]);
  CHECK(by_birth[9] > by_birth[18]);
  for (const auto& o : last.organs) CHECK(o.ripe == (o.stage >= 1.0 - 1e-12));
  // fresh mass uses the cited dry-matter content (M02 p. 126 Table 5.1, eta_DMFM 15.95e-6 kg/mg)
  for (const auto& i : in)
    if (i.kind == K::OrganKind::fruit)
      for (const auto& o : last.organs)
        if (o.id == i.id) CHECK(o.fresh_g == Approx(o.dry_g * 15.95).epsilon(1e-9));
}

TEST_CASE("Coupler: no fruit in the architecture leaves the Y fruit pool unplaced, never lost", "[yield-coupling]") {
  auto c = make_coupler(1, 100.0);
  K::DayResult r;
  for (int d = 1; d <= 40; ++d) {
    std::vector<K::OrganIn> in;
    in.push_back({1, K::OrganKind::stem_root, 0, 5.0, 0, 0});
    in.push_back({2, K::OrganKind::leaf, 0, 0.03, 0.036, 1.0});
    r = c.advance(d, in, {0.2, 1.0});
    c.commit();
  }
  REQUIRE(r.y_fruit_dm_g_plant > 0);
  CHECK(r.fruit_dm_placed_g == 0);
  CHECK(r.fruit_dm_unplaced_g == Approx(r.y_fruit_dm_g_plant));
}

TEST_CASE("Coupler: an uncommitted day is discarded (transactional)", "[yield-coupling]") {
  auto a = make_coupler(1, -50.0), b = make_coupler(1, -50.0);
  for (int d = 1; d <= 10; ++d) {
    const auto in = toy_organs(d);
    (void)a.advance(d, in, {0.2, 1.0});  // computed and thrown away
    const auto ra = a.advance(d, in, {0.2, 1.0});
    a.commit();
    const auto rb = b.advance(d, in, {0.2, 1.0});
    b.commit();
    CHECK(ra.dm_har_g_plant == rb.dm_har_g_plant);
    CHECK(ra.y_leaf_dm_g_plant == rb.y_leaf_dm_g_plant);
  }
}

TEST_CASE("Coupler: leaf pruning never removes more leaves than were produced since Y started", "[yield-coupling]") {
  auto c = make_coupler(1, 0.0);
  int removed = 0, born = 0;
  std::vector<K::OrganIn> leaves;
  std::uint32_t next = 10;
  leaves.push_back({next++, K::OrganKind::leaf, 0, 0.03, 0.036, 0.5});
  for (int d = 1; d <= 60; ++d) {
    if (d % 4 == 0 && d <= 20) {  // the plant is topped after day 20: no new leaves
      leaves.push_back({next++, K::OrganKind::leaf, d, 0.03, 0.036, 0.5});
      ++born;
    }
    std::vector<K::OrganIn> in = leaves;
    in.push_back({1, K::OrganKind::stem_root, 0, 5.0, 0, 0});
    for (auto& l : in) l.prev_dry_g = 0.5;
    const auto r = c.advance(d, in, {0.01, 1.0});
    c.commit();
    removed += static_cast<int>(r.prune_leaves.size());
    for (auto id : r.prune_leaves)
      leaves.erase(std::remove_if(leaves.begin(), leaves.end(), [&](const K::OrganIn& l) { return l.id == id; }),
                   leaves.end());
    CHECK(removed <= born);
    CHECK(!leaves.empty());
  }
}

TEST_CASE("Coupled run: dry-matter closure holds on every committed day (independent recomputation)",
          "[yield-coupling]") {
  const auto bundle = run_coupled(coupled_spec());
  REQUIRE(bundle.at("format") == "cropsim-run-3");
  REQUIRE(bundle.contains("manifest"));
  CHECK(bundle.at("manifest").contains("yield_coupling"));
  double prev_harvest_dry = 0;
  int active_days = 0;
  double max_res = 0;
  for (const auto& f : bundle.at("frames")) {
    const double harvest_dry = f.at("metrics").at("harvest_dry_g").get<double>();
    if (!f.contains("yield")) {
      prev_harvest_dry = harvest_dry;
      continue;
    }
    ++active_days;
    const auto& y = f.at("yield");
    double fruit = 0, leaf = 0, stem = 0;
    for (const auto& o : f.at("organs")) {
      if (!alive(o)) continue;
      const auto& t = o.at("type").get<std::string>();
      const double dm = o.at("dry_mass_g").get<double>();
      if (t == "fruit") fruit += dm;
      if (t == "leaf" || t == "cotyledon") leaf += dm;
      if (t == "stem" || t == "root" || t == "stolon") stem += dm;
    }
    const double picked_today = harvest_dry - prev_harvest_dry;
    prev_harvest_dry = harvest_dry;
    const auto& pp = y.at("per_plant");
    const double y_fruit = pp.at("standing_fruit_dm_g").get<double>();
    // fruit picked today were alive when Y was allocated
    const double tol = 1e-9 * std::max(1.0, y_fruit);
    CHECK(std::abs(fruit + picked_today + y.at("display").at("fruit_dm_unplaced_g").get<double>() - y_fruit) < tol);
    CHECK(std::abs(leaf - pp.at("leaf_dm_g").get<double>()) < 1e-9 * std::max(1.0, leaf));
    CHECK(std::abs(stem - pp.at("stem_dm_g").get<double>()) < 1e-9 * std::max(1.0, stem));
    for (const auto& kv : y.at("closure").items()) max_res = std::max(max_res, kv.value().get<double>());
    // per m2 and per plant are the same numbers scaled by the density
    CHECK(y.at("per_m2").at("dm_har_g").get<double>() ==
          Approx(pp.at("dm_har_g").get<double>() * y.at("n_plants_m2").get<double>()).epsilon(1e-12));
    // metrics for the app mirror the yield block
    CHECK(f.at("metrics").at("yield_dm_har_g_plant").get<double>() == pp.at("dm_har_g").get<double>());
  }
  CHECK(active_days == 120);
  CHECK(max_res < 1e-8);
  // yield is reported from Y: cumulative harvest is positive, fresh/dry ratio is the cited factor
  const auto& last = bundle.at("frames").back().at("yield");
  CHECK(last.at("per_plant").at("dm_har_g").get<double>() > 100);
  CHECK(last.at("per_plant").at("fw_har_g").get<double>() ==
        Approx(last.at("per_plant").at("dm_har_g").get<double>() * 15.95).epsilon(1e-9));
  // display harvest agrees with Y's harvest flux at the end of the season (boxcar dispersion is the difference)
  const double disp = last.at("display").at("harvested_dm_g_cum").get<double>();
  CHECK(std::abs(disp - last.at("per_plant").at("dm_har_g").get<double>()) <
        0.15 * last.at("per_plant").at("dm_har_g").get<double>());
}

TEST_CASE("Coupled run: Y never creates, moves or removes architecture topology", "[yield-coupling]") {
  const auto spec = coupled_spec();
  const auto coupled = run_coupled(spec);
  // The same architecture alone: botanical profile, daily temperatures taken from the Y forcing, same fruits per truss.
  Json temps = Json::array();
  const int last = coupled.at("last_day").get<int>();
  for (int d = 1; d <= last; ++d) temps.push_back(d < 28 ? 22.0 : 0.0);
  {
    auto loaded = Y::load_params(spec.at("yield").at("params").get<std::string>());
    auto forcing = Y::read_forcing_csv(spec.at("hourly_weather_file").get<std::string>());
    K::Options o;
    o.start_day = 28;
    o.days = 120;
    o.n_plants = 2.5;
    K::YieldArchitectureCoupler cc(std::move(loaded), std::move(forcing), o);
    for (int d = 28; d <= last; ++d) temps[static_cast<std::size_t>(d - 1)] = cc.mean_temperature(d);
  }
  Json plain = spec;
  plain.erase("yield");
  plain.erase("hourly_weather_file");
  plain["scenario_info"] = {{"id", "architecture-only"}};
  plain["model_profile"] = {{"id", "botanical"}, {"version", 1}};
  plain["environment"] = {{"mode", "chamber"}, {"temperature", 22}, {"daily_temperature", temps}};
  plain["overrides"] = {{"/phenology/simulation/fruit_per_truss",
                         {{"v", 9}, {"conf", "D"}, {"note", "same fruits per truss as the coupled profile default"}}}};
  plain["management"] = {{"termination_day", last}};
  Simulation s(plain);
  s.run_to(last);
  const auto b = s.bundle();
  REQUIRE(b.at("frames").size() == coupled.at("frames").size());
  std::size_t checked = 0;
  for (std::size_t d = 0; d < b.at("frames").size(); ++d) {
    const auto& oa = b.at("frames")[d].at("organs");
    const auto& ob = coupled.at("frames")[d].at("organs");
    REQUIRE(oa.size() == ob.size());
    for (std::size_t i = 0; i < oa.size(); ++i) {
      for (const char* key : {"id", "parent", "type", "birth_day", "start", "end"}) CHECK(oa[i].at(key) == ob[i].at(key));
      ++checked;
    }
  }
  CHECK(checked > 1000);
  // hard anchor: 9 fruit on every truss that has flowered; trusses start at node 9 and recur every third leaf
  const auto& organs = coupled.at("frames").back().at("organs");
  std::map<int, int> fruit_per_truss;
  int trusses = 0;
  for (const auto& o : organs) {
    if (o.at("type") == "inflorescence") ++trusses;
    if (o.at("type") == "fruit") ++fruit_per_truss[o.at("parent").get<int>()];
  }
  CHECK(trusses >= 8);
  for (const auto& [truss, n] : fruit_per_truss) CHECK(n == 9);
}

TEST_CASE("Coupled run: fruit radius follows the coupled fresh mass and the run is deterministic", "[yield-coupling]") {
  const auto spec = coupled_spec();
  const auto a = run_coupled(spec), b = run_coupled(spec);
  CHECK(a.dump() == b.dump());
  const auto& frame = a.at("frames")[100];
  const double r0 = a.at("resolved_template").at("phenology").at("simulation").at("fruit_radius_m").at("v").get<double>(),
               m0 = a.at("resolved_template").at("phenology").at("simulation").at("fruit_mass_g").at("v").get<double>();
  int n = 0;
  for (const auto& o : frame.at("organs"))
    if (o.at("type") == "fruit" && alive(o)) {
      CHECK(o.at("radius_m").get<double>() ==
            Approx(r0 * std::cbrt(o.at("mass_g").get<double>() / m0)).epsilon(1e-9));
      ++n;
    }
  CHECK(n > 20);
}

TEST_CASE("Coupled bundle replays exactly but cannot be extended", "[yield-coupling]") {
  Simulation live(coupled_spec());
  live.run_to(70);  // mid-season: not terminal
  const auto bundle = live.bundle();
  auto replay = Simulation::from_bundle(bundle);
  CHECK(first_diff(replay.bundle().at("frames"), bundle.at("frames")) == "");
  CHECK(replay.snapshot(replay.current_day())["yield"] == bundle.at("frames").back().at("yield"));
  CHECK(replay.bundle().at("manifest").at("yield_coupling") == bundle.at("manifest").at("yield_coupling"));
  CHECK_THROWS(replay.run_to(replay.current_day() + 1));
  live.run_to(71);  // the live run continues
}

TEST_CASE("Coupled run input errors are reported, not swallowed", "[yield-coupling]") {
  auto spec = coupled_spec();
  spec["yield"]["start_day"] = 2;  // before emergence: no leaf area to initialise Y
  spec["yield"].erase("initial");
  spec["scenario_info"]["evidence"].erase(spec["scenario_info"]["evidence"].size() - 1);
  CHECK_THROWS_WITH(Simulation(spec).run_to(5), Catch::Matchers::ContainsSubstring("leaf"));
  spec = coupled_spec();
  spec["hourly_weather_file"] = "does_not_exist.csv";
  CHECK_THROWS(Simulation(spec));
}
