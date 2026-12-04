// Track C6b + E5: WOFOST 7.2 coupled to the v2 potato and maize architectures, and the one-leaf-area decision (tomato too).
#include <algorithm>
#include <cmath>
#include <filesystem>
#include <map>
#include <numeric>
#include <set>

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include "cropsim/coupling/field_yield_coupler.hpp"
#include "cropsim/coupling/leaf_area.hpp"
#include "cropsim/sim/simulation.hpp"
#include "cropsim/yield/wofost/io.hpp"

using Catch::Approx;
using cropsim::sim::Json;
using cropsim::sim::Simulation;
namespace K = cropsim::coupling;
namespace W = cropsim::yield::wofost;

namespace {
const auto root = std::filesystem::path(__FILE__).parent_path().parent_path().parent_path().parent_path();
std::string str(const std::filesystem::path& p) {
  const auto u = p.lexically_normal().u8string();
  return std::string(u.begin(), u.end());
}

Json field_spec(const std::string& crop) {  // crop: potato | maize
  const bool potato = crop == "potato";
  auto spec = cropsim::sim::read_document(
      str(root / "examples" / "yield" / (potato ? "coupled_potato_pcse40.json" : "coupled_maize_pcse13.json")));
  spec["template"] = str(root / "data" / "crops" / crop / (crop + ".yaml"));
  spec["daily_field_weather_file"] =
      str(root / "examples" / "yield" / "wofost" / "pcse" / "forcing" / (potato ? "potato_40_pp.csv" : "maize_13_pp.csv"));
  spec["yield"]["params"] =
      str(root / "examples" / "yield" / "wofost" / "pcse" / "params" / (potato ? "potato_40_pp.yaml" : "maize_13_pp.yaml"));
  return spec;
}

Json run_bundle(const Json& spec) {
  Simulation s(spec);
  s.run_to(s.last_day());
  return s.bundle();
}

// Cached runs: each takes a few seconds.
const Json& potato_run() {
  static const Json b = run_bundle(field_spec("potato"));
  return b;
}
const Json& maize_run() {
  static const Json b = run_bundle(field_spec("maize"));
  return b;
}

bool alive(const Json& o) { return !o.at("harvested").get<bool>() && !o.at("removed").get<bool>(); }

int event_day(const Json& bundle, const std::string& kind) {
  const auto& frames = bundle.at("frames");
  for (std::size_t d = 0; d < frames.size(); ++d)
    for (const auto& e : frames[d].at("events"))
      if (e.at("kind") == kind) return static_cast<int>(d);
  return 0;
}

Json plan_event(const Json& bundle, const std::string& name) {
  for (const auto& e : bundle.at("manifest").at("yield_coupling").at("timing").at("events"))
    if (e.at("event") == name) return e;
  return Json();
}

// The same architecture alone: botanical v2, the daily temperatures of the forcing, and the very template overrides the
// coupled run derived from Y (so that only the coupling differs).
Json architecture_only(const Json& spec, const Json& coupled) {
  const auto& tpl = coupled.at("resolved_template").at("phenology");
  Json overrides = Json::object();
  for (const char* key : {"emergence_day", "physiological_maturity_day", "management_termination_day", "safety_max_days"})
    overrides[std::string("/phenology/lifecycle/") + key] = tpl.at("lifecycle").at(key);
  const bool potato = spec.at("model_profile").at("id") == "yield-wofost-potato-architecture";
  for (const char* key : {"tuber_initiation_day", "flowering_day", "kernel_count"})
    if (potato == (std::string(key) == "tuber_initiation_day"))
      overrides[std::string("/phenology/simulation/") + key] = tpl.at("simulation").at(key);
  auto prep = W::prepare_run(spec, std::string{}, std::nullopt, true);
  Json temps = Json::array();
  const int last = coupled.at("last_day").get<int>();
  for (int d = 1; d <= last; ++d) temps.push_back(prep.rows[static_cast<std::size_t>(d - 1)].temp());
  Json plain = spec;
  plain.erase("yield");
  plain.erase("daily_field_weather_file");
  plain["scenario_info"] = {{"id", "architecture-only"}};
  plain["model_profile"] = {{"id", "botanical"}, {"version", 2}};
  plain["environment"] = {{"mode", "chamber"}, {"temperature", 20}, {"daily_temperature", temps}};
  plain["overrides"] = overrides;
  return plain;
}

double sum_dry(const Json& frame, const std::string& type, bool include_inactive) {
  double s = 0;
  for (const auto& o : frame.at("organs"))
    if (o.at("type") == type && (include_inactive || alive(o))) s += o.at("dry_mass_g").get<double>();
  return s;
}
}  // namespace

TEST_CASE("Leaf area allocation: water-filling conserves the total and honours the caps", "[field-coupling][e5]") {
  double unplaced = -1;
  auto a = K::allocate_leaf_area(1.0, {1, 1, 2}, {0, 0, 0}, &unplaced);
  CHECK(unplaced == 0);
  CHECK(a[0] == Approx(0.25));
  CHECK(a[2] == Approx(0.5));
  // the capped leaf passes its excess to the others in proportion to their weights
  a = K::allocate_leaf_area(1.0, {1, 1, 2}, {0.1, 0, 0}, &unplaced);
  CHECK(a[0] == Approx(0.1));
  CHECK(a[1] == Approx(0.3));
  CHECK(a[2] == Approx(0.6));
  CHECK(unplaced == 0);
  // everything capped: the rest is unplaced, never lost
  a = K::allocate_leaf_area(1.0, {1, 1}, {0.2, 0.3}, &unplaced);
  CHECK(a[0] + a[1] + unplaced == Approx(1.0).epsilon(1e-12));
  CHECK(unplaced == Approx(0.5));
  // zero weights fall back to equal shares; empty set leaves everything unplaced
  a = K::allocate_leaf_area(0.6, {0, 0, 0}, {0, 0, 0}, &unplaced);
  CHECK(a[1] == Approx(0.2));
  a = K::allocate_leaf_area(0.6, {}, {}, &unplaced);
  CHECK(unplaced == Approx(0.6));
}

TEST_CASE("Potato coupling: key dates, anchors, closure and yield agree with Y", "[field-coupling][potato]") {
  const auto& b = potato_run();
  const auto& frames = b.at("frames");
  const int last = b.at("last_day").get<int>();
  const auto& yc = b.at("manifest").at("yield_coupling");
  CHECK(yc.at("model") == "WOFOST 7.2 (potato)");

  // event alignment: the architecture's own events fall on the Y days (within the integer clock resolution)
  for (const char* name : {"emergence", "tuber_initiation", "physiological_maturity"}) {
    const auto e = plan_event(b, name);
    REQUIRE(!e.is_null());
    CHECK(std::abs(e.at("offset_days").get<int>()) <= 1);
  }
  const int ti = event_day(b, "tuber_initiation");
  CHECK(std::abs(ti - plan_event(b, "tuber_initiation").at("y_day").get<int>()) <= 1);
  const int mat = event_day(b, "physiological_maturity");
  CHECK(std::abs(mat - plan_event(b, "physiological_maturity").at("y_day").get<int>()) <= 1);
  CHECK(event_day(b, "emergence") > 0);

  // hard anchor (CLAUDE.md rule 4): tubers on stolon tips below ground, count from the template
  const auto& organs = frames.back().at("organs");
  std::map<int, const Json*> by_id;
  for (const auto& o : organs) by_id[o.at("id").get<int>()] = &o;
  int tubers = 0;
  for (const auto& o : organs)
    if (o.at("type") == "tuber") {
      ++tubers;
      const auto& parent = *by_id.at(o.at("parent").get<int>());
      CHECK(parent.at("type") == "stolon");
      CHECK(o.at("start").at(2).get<double>() < 0);
      CHECK(o.at("end").at(2).get<double>() < 0);
      CHECK(parent.at("end").at(2).get<double>() < 0);
    }
  CHECK(tubers == static_cast<int>(b.at("resolved_template").at("phenology").at("simulation").at("tuber_count").at("v").get<double>()));

  // closure on every day and the yield equals the standalone WOFOST run
  const double n = yc.at("n_plants_m2").get<double>();
  double max_res = 0;
  int active = 0;
  for (std::size_t d = 1; d < frames.size(); ++d) {
    const auto& y = frames[d].at("yield");
    if (!y.value("active", false)) continue;
    ++active;
    for (const auto& kv : y.at("closure").items()) max_res = std::max(max_res, kv.value().get<double>());
    const auto& pp = y.at("per_plant");
    const double tuber_dm = sum_dry(frames[d], "tuber", true) + y.at("display").at("storage_dm_unplaced_g").get<double>();
    CHECK(std::abs(tuber_dm - pp.at("dm_har_g").get<double>()) < 1e-9 * std::max(1.0, tuber_dm));
    CHECK(frames[d].at("metrics").at("yield_dm_har_g_plant").get<double>() == pp.at("dm_har_g").get<double>());
  }
  CHECK(active == last);
  CHECK(max_res < 1e-9);

  Json standalone = field_spec("potato");
  standalone["model_profile"] = {{"id", "yield-wofost-potato"}, {"version", 1}};
  standalone["yield"]["coupling"] = "standalone";
  const auto alone = W::run_spec(standalone, std::string{}, std::nullopt);
  const double twso_kg_ha = alone.bundle.at("summary").at("twso_kg_ha").get<double>();
  CHECK(frames.back().at("yield").at("per_plant").at("dm_har_g").get<double>() * n * 10.0 ==
        Approx(twso_kg_ha).epsilon(1e-12));
  CHECK(static_cast<int>(alone.result.frames.size()) == last);

  // one harvest on the last Y day, taking the tubers
  CHECK(event_day(b, "harvest") == last);
  CHECK(frames.back().at("metrics").at("harvest_g").get<double>() > 0);
  // tuber fresh mass uses Tdmc = 11 % + a HI, capped at 26 %
  const auto& ly = frames.back().at("yield");
  CHECK(ly.at("storage_dmc").get<double>() ==
        Approx(std::min(0.26, 0.11 + 0.15 * ly.at("harvest_index").get<double>())).epsilon(1e-12));
}

TEST_CASE("Maize coupling: key dates, ear and kernel anchors, kernel-number rule", "[field-coupling][maize]") {
  const auto& b = maize_run();
  const auto& frames = b.at("frames");
  const auto& yc = b.at("manifest").at("yield_coupling");
  const auto& timing = yc.at("timing");
  for (const char* name : {"emergence", "silking", "physiological_maturity"}) {
    const auto e = plan_event(b, name);
    REQUIRE(!e.is_null());
    CHECK(std::abs(e.at("offset_days").get<int>()) <= 1);
  }
  const int silking = event_day(b, "silking_and_kernel_set");
  CHECK(std::abs(silking - plan_event(b, "silking").at("y_day").get<int>()) <= 1);

  // hard anchor: one ear in a mid-stem leaf axil, ear_node_offset_from_top leaves below the tassel; kernels on the ear
  const auto& organs = frames.back().at("organs");
  std::vector<int> main_stems;
  int ear = 0, tassel = 0, kernels = 0, ears = 0;
  std::map<int, int> parent_of;
  for (const auto& o : organs) {
    parent_of[o.at("id").get<int>()] = o.at("parent").get<int>();
    if (o.at("type") == "stem" && o.at("parent").get<int>() == 0) main_stems.push_back(o.at("id").get<int>());
    if (o.at("type") == "ear") {
      ear = o.at("id").get<int>();
      ++ears;
    }
    if (o.at("type") == "tassel") tassel = o.at("id").get<int>();
  }
  REQUIRE(ears == 1);
  for (const auto& o : organs)
    if (o.at("type") == "kernel" && o.at("parent").get<int>() == ear) ++kernels;
  CHECK(kernels == timing.at("kernel_count").get<int>());
  const auto rank = [&](int stem) {
    return static_cast<int>(std::find(main_stems.begin(), main_stems.end(), stem) - main_stems.begin());
  };
  const int offset = static_cast<int>(
      b.at("resolved_template").at("phenology").at("simulation").at("ear_node_offset_from_top").at("v").get<double>());
  CHECK(rank(parent_of.at(tassel)) - rank(parent_of.at(ear)) == offset);

  // the kernel-number rule is the sourced CERES-Maize stage-4 rule [M maize-095 p. 86], evaluated on Y's growth rate
  const auto& kr = timing.at("kernel_rule");
  CHECK(kr.at("rule") == "ceres_maize");
  const double g2 = kr.at("g2_kernels_plant").get<double>(), psker = kr.at("psker_mg_plant_d").get<double>();
  CHECK(kr.at("ceres_gpp_kernels_plant").get<double>() == Approx(g2 * (psker - 195.0) / (1213.2 + psker - 195.0)).epsilon(1e-12));
  CHECK(kr.at("window_complete").get<bool>());
  CHECK(kr.at("sum_dtt_degC_d").get<double>() >= 170.0);
  CHECK(timing.at("kernel_count").get<int>() == std::lround(kr.at("ceres_gpp_kernels_plant").get<double>()));
  CHECK(kr.at("ceres_ears_per_plant").get<double>() == Approx(1.0));
  // plausibility window of the rule (not a gate on the model): between the barrenness limit and the cultivar potential
  CHECK(timing.at("kernel_count").get<int>() > 0.55 * g2);
  CHECK(timing.at("kernel_count").get<int>() <= g2);

  // closure and yield identity
  const double n = yc.at("n_plants_m2").get<double>();
  double max_res = 0;
  for (std::size_t d = 1; d < frames.size(); ++d) {
    const auto& y = frames[d].at("yield");
    for (const auto& kv : y.at("closure").items()) max_res = std::max(max_res, kv.value().get<double>());
    const double kernel_dm = sum_dry(frames[d], "kernel", true) + y.at("display").at("storage_dm_unplaced_g").get<double>();
    CHECK(std::abs(kernel_dm - y.at("per_plant").at("dm_har_g").get<double>()) < 1e-9 * std::max(1.0, kernel_dm));
  }
  CHECK(max_res < 1e-9);
  Json standalone = field_spec("maize");
  standalone["model_profile"] = {{"id", "yield-wofost-maize"}, {"version", 1}};
  standalone["yield"]["coupling"] = "standalone";
  const auto alone = W::run_spec(standalone, std::string{}, std::nullopt);
  CHECK(frames.back().at("yield").at("per_plant").at("dm_har_g").get<double>() * n * 10.0 ==
        Approx(alone.bundle.at("summary").at("twso_kg_ha").get<double>()).epsilon(1e-12));
  // kernel mass: equal share of the ear's grain
  const double each = frames.back().at("yield").at("per_plant").at("dm_har_g").get<double>() / kernels;
  for (const auto& o : organs)
    if (o.at("type") == "kernel") CHECK(o.at("dry_mass_g").get<double>() == Approx(each).epsilon(1e-9));
}

TEST_CASE("Maize kernel rule alternative (Andrade et al. 1999) is selectable and reported beside CERES", "[field-coupling][maize]") {
  auto spec = field_spec("maize");
  spec["yield"]["kernel_rule"] = "andrade1999";
  Simulation s(spec);
  s.run_to(60);  // past silking: kernels exist
  const auto b = s.bundle();
  const auto& kr = b.at("manifest").at("yield_coupling").at("timing").at("kernel_rule");
  CHECK(kr.at("rule") == "andrade1999");
  CHECK(b.at("manifest").at("yield_coupling").at("timing").at("kernel_count").get<int>() ==
        std::lround(kr.at("andrade_kernels_plant").get<double>()));
  const auto& base = maize_run().at("manifest").at("yield_coupling").at("timing").at("kernel_rule");
  CHECK(kr.at("ceres_gpp_kernels_plant") == base.at("ceres_gpp_kernels_plant"));  // both rules are always computed
}

TEST_CASE("Field coupling: Y never creates, moves or removes architecture topology", "[field-coupling]") {
  for (const std::string crop : {"potato", "maize"}) {
    CAPTURE(crop);
    const auto spec = field_spec(crop);
    const auto& coupled = crop == "potato" ? potato_run() : maize_run();
    Simulation s(architecture_only(spec, coupled));
    s.run_to(coupled.at("last_day").get<int>());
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
  }
}

TEST_CASE("Field coupling: the run is deterministic and a coupled bundle replays", "[field-coupling]") {
  auto spec = field_spec("potato");
  spec["yield"]["crop_end"] = {{"type", "maturity"}, {"max_duration", 70}};  // weather window stays; shorter run
  Simulation a(spec), b(spec);
  a.run_to(60);
  b.run_to(60);
  CHECK(a.bundle().dump() == b.bundle().dump());
  const auto bundle = a.bundle();
  auto replay = Simulation::from_bundle(bundle);
  CHECK(replay.bundle().at("frames") == bundle.at("frames"));
  CHECK_THROWS(replay.run_to(replay.current_day() + 1));
}

TEST_CASE("E5: one consistent leaf area in every coupled profile", "[field-coupling][e5]") {
  // cap_ratio: the reported cap (4 = [D] ratio on [E]-sized leaves, 1 = sourced [M] leaf sizes are never enlarged)
  const auto check_area = [](const Json& b, bool allow_unplaced, double cap_ratio) {
    const auto& cap = b.at("frames").back().at("yield").at("leaf_area").at("cap_enlargement_area_ratio");
    CHECK(cap.get<double>() == cap_ratio);
    int days = 0;
    double max_unplaced_share = 0;
    for (std::size_t d = 1; d < b.at("frames").size(); ++d) {
      const auto& f = b.at("frames")[d];
      if (!f.contains("yield") || f.at("yield").is_null() || !f.at("yield").value("active", false)) continue;
      const auto& y = f.at("yield");
      const auto& la = y.at("leaf_area");
      const double drawn = la.at("value_m2_plant").get<double>(), ya = la.at("y_m2_plant").get<double>(),
                   unplaced = la.at("unplaced_m2_plant").get<double>();
      // the same number everywhere: the reported canopy metric, the display block and the leaf-area block
      CHECK(f.at("metrics").at("leaf_area_m2").get<double>() == Approx(drawn).epsilon(1e-9).margin(1e-12));
      CHECK(y.at("display").at("leaf_area_m2").get<double>() == Approx(drawn).epsilon(1e-12).margin(1e-15));
      // drawn + unplaced = Y (after emergence); unplaced is zero unless every leaf is at the enlargement cap
      // days before the first leaf exists carry all of Y's area as unplaced (no organ yet): not part of the check
      if (!la.value("pre_emergence", false) && y.at("display").at("leaf_count").get<int>() > 0) {
        CHECK(drawn + unplaced == Approx(ya).epsilon(1e-9).margin(1e-12));
        if (unplaced > 1e-12) {
          CHECK(allow_unplaced);
        }
        if (ya > 0) max_unplaced_share = std::max(max_unplaced_share, unplaced / ya);
      }
      CHECK(la.at("max_enlargement_area_ratio").get<double>() <= cap_ratio + 1e-9);
      CHECK(f.at("metrics").at("yield_leaf_area_unplaced_m2_plant").get<double>() == Approx(unplaced).epsilon(1e-12).margin(1e-15));
      ++days;
    }
    CHECK(days > 50);
    return max_unplaced_share;
  };
  SECTION("potato") { CHECK(check_area(potato_run(), false, 4.0) == 0.0); }
  SECTION("maize") {
    // maize leaf sizes are sourced [M] (maize-052 p7, maize-057 p3): no leaf is drawn beyond its sourced size at its
    // current age, so Y's larger early LAI is reported as unplaced, never rescaled into the leaves (B1 of the review)
    const double share = check_area(maize_run(), true, 1.0);
    CHECK(share <= 1.0);
    CHECK(share > 0.0);
  }
  SECTION("a drawn leaf never exceeds its sourced size at its current age (maize), nor 4 x the template (potato)") {
    for (const std::string crop : {"maize", "potato"}) {
      CAPTURE(crop);
      const auto spec = field_spec(crop);
      const auto& coupled = crop == "potato" ? potato_run() : maize_run();
      Simulation s(architecture_only(spec, coupled));
      s.run_to(coupled.at("last_day").get<int>());
      const auto plain = s.bundle();
      const double limit = crop == "maize" ? 1.0 : 2.0;  // growth is the linear scale = sqrt(area ratio)
      std::size_t checked = 0;
      for (std::size_t d = 0; d < plain.at("frames").size(); ++d) {
        const auto& oa = plain.at("frames")[d].at("organs");
        const auto& ob = coupled.at("frames")[d].at("organs");
        for (std::size_t i = 0; i < ob.size() && i < oa.size(); ++i) {
          if (ob[i].at("type") != "leaf" || !alive(ob[i]) || !alive(oa[i])) continue;
          const double g_plain = oa[i].at("growth").get<double>(), g_coupled = ob[i].at("growth").get<double>();
          if (crop == "maize") CHECK(g_coupled <= g_plain * (1 + 1e-9) + 1e-12);
          CHECK(g_coupled <= limit + 1e-9);
          ++checked;
        }
      }
      CHECK(checked > 500);
    }
  }
  SECTION("tomato (C3 profile): the drawn leaf area is Y's leaf area, 1.2 m2 per plant, not 0.6") {
    auto spec = cropsim::sim::read_document(str(root / "examples" / "yield" / "coupled_spring_greenhouse.json"));
    spec["template"] = str(root / "data" / "crops" / "tomato" / "tomato.yaml");
    spec["hourly_weather_file"] = str(root / "examples" / "yield" / "forcing" / "greenhouse_spring.csv");
    spec["yield"]["params"] = str(root / "data" / "params" / "yield" / "tomato" / "vanthoor2011.yaml");
    const auto b = run_bundle(spec);
    CHECK(check_area(b, false, 4.0) == 0.0);
    const auto& last = b.at("frames").back();
    CHECK(last.at("yield").at("leaf_area").at("value_m2_plant").get<double>() == Approx(1.2).epsilon(1e-6));
    CHECK(last.at("metrics").at("leaf_area_m2").get<double>() == Approx(1.2).epsilon(1e-6));
  }
}

TEST_CASE("Field coupling input errors are reported, not swallowed", "[field-coupling]") {
  auto spec = field_spec("potato");
  SECTION("wrong crop template") {
    auto bad = field_spec("maize");
    bad["template"] = spec.at("template");
    CHECK_THROWS(Simulation(bad));
  }
  SECTION("variant S is not combined") {
    auto bad = spec;
    bad["variant"] = "S";
    CHECK_THROWS(Simulation(bad));
  }
  SECTION("profile version 1 does not exist") {
    auto bad = spec;
    bad["model_profile"]["version"] = 1;
    CHECK_THROWS(Simulation(bad));
  }
  SECTION("missing weather file") {
    auto bad = spec;
    bad["daily_field_weather_file"] = "does_not_exist.csv";
    CHECK_THROWS(Simulation(bad));
  }
  SECTION("unknown kernel rule") {
    auto bad = field_spec("maize");
    bad["yield"]["kernel_rule"] = "nonsense";
    CHECK_THROWS(Simulation(bad));
  }
}
