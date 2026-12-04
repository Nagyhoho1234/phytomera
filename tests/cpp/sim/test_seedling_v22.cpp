// Model version 2.2 tomato S seedling (docs/science/V2_2_SEEDLING_DESIGN.md section 5.2, acceptance tests A1-A9).
//
// Runs: tomato S with leaf initiation from emergence (the shipped template), the same S run with the switch overridden
// off (= version 2 behaviour) and the B run, in constant chambers at 16, 20 and 24 degC, PAR 3 and 6 MJ m-2 d-1, for all
// five tomato parameter sets, plus the nominal managed season run. A5 (F/B, maize and potato bit-identical) is the
// pytest golden-hash test test_model_version_2_golden_hashes; it is not repeated here.
#include <cmath>
#include <filesystem>
#include <map>
#include <string>
#include <vector>

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include "cropsim/sim/simulation.hpp"

using cropsim::sim::Json;
using cropsim::sim::Simulation;

namespace {
const auto root = std::filesystem::path(__FILE__).parent_path().parent_path().parent_path().parent_path();
constexpr double kPi = 3.14159265358979323846;
constexpr int kDays = 130;
constexpr double kTemplatePairCm2 = 3.9;  // 2 x 2.5 x 1.2 cm x 0.65, the template full blade of the cotyledon pair

const std::vector<std::string> kSets{"rx958_managed_reference", "calypso", "calypso_long_cycle", "counter", "merlice"};

using Frames = std::vector<Json>;

Json chamber_spec(const std::string& paramset, const std::string& variant, double temperature, double par,
                  bool initiation) {
  Json spec = {{"run_spec_version", 2},
               {"template", (root / "data" / "crops" / "tomato" / "tomato.yaml").string()},
               {"paramset", paramset},
               {"model_profile", {{"id", variant == "S" ? "reduced-dm" : "botanical"}, {"version", 2}}},
               {"seed", 42},
               {"environment",
                {{"mode", "chamber"},
                 {"temperature", temperature},
                 {"par_mj_m2_day", par},
                 {"ground_area_m2", 0.4},
                 {"water_stress", 1.0},
                 {"nitrogen_stress", 1.0}}}};
  if (!initiation)
    spec["overrides"] = {{"/phenology/simulation/leaf_initiation_from_emergence",
                          {{"v", 0}, {"conf", "D"}, {"note", "test override: version 2 behaviour"}}}};
  return spec;
}

Frames run_frames(const Json& spec, int days) {
  Simulation sim(spec);
  sim.run_to(std::min(days, sim.last_day()));
  Frames frames;
  for (int d = 0; d <= sim.current_day(); ++d) frames.push_back(sim.snapshot(d));
  return frames;
}

const Frames& chamber(const std::string& paramset, const std::string& variant, double temperature, double par,
                      bool initiation = true) {
  static std::map<std::string, Frames> cache;
  const std::string key = paramset + "/" + variant + "/" + std::to_string(temperature) + "/" + std::to_string(par) +
                          (initiation ? "/on" : "/off");
  auto found = cache.find(key);
  if (found == cache.end())
    found = cache.emplace(key, run_frames(chamber_spec(paramset, variant, temperature, par, initiation), kDays)).first;
  return found->second;
}

const Frames& nominal() {
  static const Frames frames = [] {
    Json spec = {{"run_spec_version", 2},
                 {"template", (root / "data" / "crops" / "tomato" / "tomato.yaml").string()},
                 {"paramset", "rx958_managed_reference"},
                 {"variant", "S"},
                 {"seed", 18446744073709551615ULL},
                 {"model_profile", {{"id", "reduced-dm"}, {"version", 2}}}};
    Simulation sim(spec);
    sim.run_to(sim.last_day());
    Frames out;
    for (int d = 0; d <= sim.current_day(); ++d) out.push_back(sim.snapshot(d));
    return out;
  }();
  return frames;
}

double metric(const Json& frame, const char* name) { return frame.at("metrics").at(name).get<double>(); }
int emergence(const Frames& frames) { return frames.back().at("lifecycle").at("actual_emergence_day").get<int>(); }
double full_blade(const Json& organ) {
  const auto& a = organ.at("start");
  const auto& b = organ.at("end");
  return std::hypot(b[0].get<double>() - a[0].get<double>(), b[1].get<double>() - a[1].get<double>()) *
         organ.at("width_m").get<double>() * .65;
}
double cotyledon_area(const Json& frame) {
  double sum = 0;
  for (const auto& o : frame.at("organs"))
    if (o.at("type") == "cotyledon" && !o.at("removed").get<bool>()) sum += o.at("leaf_area_m2").get<double>();
  return sum;
}
double true_leaf_area(const Json& frame) {
  double sum = 0;
  for (const auto& o : frame.at("organs"))
    if (o.at("type") == "leaf" && !o.at("removed").get<bool>()) sum += o.at("leaf_area_m2").get<double>();
  return sum;
}
double dry_of(const Json& frame, const std::vector<std::string>& types) {
  double sum = 0;
  for (const auto& o : frame.at("organs")) {
    if (o.at("removed").get<bool>() || o.at("harvested").get<bool>()) continue;
    for (const auto& t : types)
      if (o.at("type") == t) sum += o.at("dry_mass_g").get<double>();
  }
  return sum;
}

struct Case {
  const char* set;
  double temperature, par;
};
// calypso and merlice at the three temperatures and both light levels (the seedling matrix of the memo)
std::vector<Case> seedling_matrix() {
  std::vector<Case> cases;
  for (const char* set : {"calypso", "merlice"})
    for (double t : {16., 20., 24.})
      for (double par : {3., 6.}) cases.push_back({set, t, par});
  return cases;
}
}  // namespace

TEST_CASE("v2.2 A1 liveness: at most one zero-assimilation day after emergence", "[seedling-v22]") {
  for (const auto& c : seedling_matrix()) {
    CAPTURE(c.set, c.temperature, c.par);
    const auto& f = chamber(c.set, "S", c.temperature, c.par);
    // Window: emergence to 60 days after it (seedling and early canopy). A later zero day exists in version 2 as well
    // (the day-113 leaf-management event of the reference scenario at 16 degC) and is not a seedling effect.
    int zero_days = 0;
    for (int d = emergence(f); d < static_cast<int>(f.size()) && d <= emergence(f) + 60; ++d)
      if (metric(f[static_cast<size_t>(d)], "assimilated_dry_g") - metric(f[static_cast<size_t>(d - 1)], "assimilated_dry_g") <= 0) ++zero_days;
    CHECK(zero_days <= 1);
  }
  const auto& f = nominal();
  int zero_days = 0;
  for (int d = emergence(f); d < static_cast<int>(f.size()) && d <= emergence(f) + 70; ++d)
    if (metric(f[static_cast<size_t>(d)], "assimilated_dry_g") - metric(f[static_cast<size_t>(d - 1)], "assimilated_dry_g") <= 0) ++zero_days;
  CHECK(zero_days <= 1);
}

TEST_CASE("v2.2 A2 finite cotyledons: pair area <= template blade, no growth after the expansion", "[seedling-v22]") {
  for (const auto& c : seedling_matrix()) {
    CAPTURE(c.set, c.temperature, c.par);
    const auto& f = chamber(c.set, "S", c.temperature, c.par);
    double previous_mass = 0;
    int ended_day = -1;
    for (size_t d = 0; d < f.size(); ++d) {
      CHECK(cotyledon_area(f[d]) <= kTemplatePairCm2 * 1e-4 * (1 + 1e-12));
      double mass = 0, age = 0;
      for (const auto& o : f[d].at("organs"))
        if (o.at("type") == "cotyledon") {
          mass += o.at("dry_mass_g").get<double>();
          age = o.at("thermal_age").get<double>();
        }
      if (age > 64. + 1e-9 && ended_day < 0) ended_day = static_cast<int>(d);
      if (d > 0) {
        if (ended_day < 0) CHECK(mass >= previous_mass - 1e-15);
        // the expansion ends at 4 reference days = 64 degCd; one further day is allowed for the discrete step
        if (ended_day >= 0 && static_cast<int>(d) > ended_day) CHECK(mass == Catch::Approx(previous_mass).margin(1e-15));
      }
      previous_mass = mass;
    }
    CHECK(ended_day > 0);
  }
}

TEST_CASE("v2.2 A2 at 16 degC and 20 degC the cotyledon pair is at most the template size", "[seedling-v22]") {
  for (double t : {16., 20.}) {
    CAPTURE(t);
    const auto& f = chamber("calypso", "S", t, 6.);
    double peak = 0;
    for (const auto& frame : f) peak = std::max(peak, cotyledon_area(frame));
    CHECK(peak <= kTemplatePairCm2 * 1e-4 * (1 + 1e-12));
    CHECK(peak > 0);
    if (t == 20.) CHECK(peak >= 0.9e-4);  // fallback F1 [D]: the reserve-fed pair is not below the 0.9 cm2 trigger (A2-006 p20 range 0.91-2.17)
  }
}

TEST_CASE("v2.2 height does not include the undrawn template tip of an uncounted leaf", "[seedling-v22]") {
  for (double t : {16., 20., 24.}) {
    CAPTURE(t);
    const auto& f = chamber("calypso", "S", t, 6.);
    for (const auto& frame : f) {
      double expected = 0;
      for (const auto& o : frame.at("organs")) {
        const auto& a = o.at("start");
        const auto& b = o.at("end");
        const double az = a[2].get<double>(), bz = b[2].get<double>();
        const bool uncounted = o.at("type") == "leaf" && !o.at("counted").get<bool>();
        const double end_z = uncounted ? az + (bz - az) * o.at("growth").get<double>() : bz;
        expected = std::max(expected, std::max(az, end_z));
      }
      REQUIRE(metric(frame, "height_m") == Catch::Approx(expected).margin(1e-12));
    }
  }
}

TEST_CASE("v2.2 A3 drawn equals exported area for every leaf and cotyledon", "[seedling-v22]") {
  auto check = [](const Frames& f) {
    for (const auto& frame : f) {
      double sum = 0;
      for (const auto& o : frame.at("organs")) {
        const auto& type = o.at("type");
        if ((type != "leaf" && type != "cotyledon") || o.at("removed").get<bool>()) continue;
        const double growth = o.at("growth").get<double>(), area = o.at("leaf_area_m2").get<double>();
        const double drawn = growth * growth * full_blade(o);
        REQUIRE(std::abs(drawn - area) <= 1e-9 * std::max(area, 1e-12));
        sum += area;
      }
      REQUIRE(std::abs(sum - metric(frame, "leaf_area_m2")) <= 1e-9 * std::max(sum, 1e-12));
    }
  };
  for (double t : {16., 20., 24.}) {
    CAPTURE(t);
    check(chamber("calypso", "S", t, 6.));
  }
  check(chamber("merlice", "S", 20., 3.));
  check(nominal());
}

namespace {
std::vector<std::string> event_signature(const Json& frame) {
  std::vector<std::string> out;
  for (const auto& e : frame.at("events")) {
    const auto kind = e.at("kind").get<std::string>();
    if (kind == "truss_initiation") out.push_back(kind + ":" + std::to_string(e.at("node").get<int>()));
    if (kind == "anthesis" || kind == "flowering_threshold") out.push_back(kind);
  }
  return out;
}
}  // namespace

TEST_CASE("v2.2 A4 timing identity with the version 2 S run and the B run", "[seedling-v22]") {
  for (const auto& set : kSets)
    for (double t : {16., 20., 24.}) {
      CAPTURE(set, t);
      const auto& on = chamber(set, "S", t, 6.);
      const auto& off = chamber(set, "S", t, 6., false);
      const auto& b = chamber(set, "B", t, 6.);
      REQUIRE(on.size() == off.size());
      REQUIRE(on.size() == b.size());
      // the switch really toggles the mechanism
      REQUIRE(off[60].at("organs")[3].count("counted") == 0);
      for (size_t d = 0; d < on.size(); ++d) {
        REQUIRE(metric(on[d], "leaf_count") == metric(off[d], "leaf_count"));
        REQUIRE(metric(on[d], "leaf_count") == metric(b[d], "leaf_count"));
        REQUIRE(event_signature(on[d]) == event_signature(off[d]));
        REQUIRE(event_signature(on[d]) == event_signature(b[d]));
      }
      CHECK(on.back().at("lifecycle").at("actual_flowering_day") == off.back().at("lifecycle").at("actual_flowering_day"));
      CHECK(on.back().at("lifecycle").at("actual_flowering_day") == b.back().at("lifecycle").at("actual_flowering_day"));
      bool anthesis = false;
      for (const auto& frame : on)
        for (const auto& s : event_signature(frame)) anthesis = anthesis || s == "anthesis";
      CHECK(anthesis);
    }
}

namespace {
// leaf rank = creation ordinal of the main-axis stem that carries it
std::map<uint32_t, int> stem_ranks(const Json& frame) {
  std::map<uint32_t, int> ranks;
  int ordinal = 0;
  for (const auto& o : frame.at("organs"))
    if (o.at("type") == "stem" && o.at("parent").get<uint32_t>() == 0) ranks[o.at("id").get<uint32_t>()] = ++ordinal;
  return ranks;
}
}  // namespace

TEST_CASE("v2.2 A6 every counted S leaf has the pose of the B leaf of the same rank", "[seedling-v22]") {
  for (double t : {16., 20., 24.}) {
    CAPTURE(t);
    const auto& s = chamber("calypso", "S", t, 6.);
    const auto& b = chamber("calypso", "B", t, 6.);
    for (size_t day : {30u, 60u, 120u}) {
      const auto s_ranks = stem_ranks(s[day]);
      const auto b_ranks = stem_ranks(b[day]);
      std::map<int, const Json*> b_leaf;
      for (const auto& o : b[day].at("organs"))
        if (o.at("type") == "leaf" && b_ranks.count(o.at("parent").get<uint32_t>()))
          b_leaf[b_ranks.at(o.at("parent").get<uint32_t>())] = &o;
      int compared = 0;
      for (const auto& o : s[day].at("organs")) {
        if (o.at("type") != "leaf" || !o.at("counted").get<bool>() || !s_ranks.count(o.at("parent").get<uint32_t>())) continue;
        const int rank = s_ranks.at(o.at("parent").get<uint32_t>());
        REQUIRE(b_leaf.count(rank) == 1);
        const auto& other = *b_leaf.at(rank);
        for (const char* key : {"start", "end"})
          for (int k = 0; k < 3; ++k)
            REQUIRE(std::abs(o.at(key)[static_cast<size_t>(k)].get<double>() - other.at(key)[static_cast<size_t>(k)].get<double>()) <= 1e-9);
        ++compared;
      }
      CHECK(compared == static_cast<int>(metric(s[day], "leaf_count")));
    }
  }
}

TEST_CASE("v2.2 A7 uncounted organs: zero-length internodes, 270 degCd to the count, stage 0 at the count",
          "[seedling-v22]") {
  for (const char* set : {"calypso", "merlice"})  // merlice selects the thermal-time phyllochron leaf clock
   for (double t : {16., 20., 24.}) {
    CAPTURE(set, t);
    const auto& f = chamber(set, "S", t, 6.);
    const double day_tt = t - 4.;  // one day of leaf thermal time
    std::map<uint32_t, bool> was_counted;
    int observed = 0;
    for (size_t d = 0; d < f.size(); ++d)
      for (const auto& o : f[d].at("organs")) {
        const uint32_t id = o.at("id").get<uint32_t>();
        if (o.at("type") == "stem" && !o.at("counted").get<bool>() && o.at("parent").get<uint32_t>() == 0) {
          const auto& a = o.at("start");
          const auto& e = o.at("end");
          REQUIRE(std::hypot(std::hypot(e[0].get<double>() - a[0].get<double>(), e[1].get<double>() - a[1].get<double>()),
                             e[2].get<double>() - a[2].get<double>()) == 0.0);
        }
        REQUIRE(o.at("maturity").get<double>() >= 0.);  // the frame contract keeps maturity inside 0-1
        REQUIRE(o.at("maturity").get<double>() <= 1.);
        if (o.at("type") != "leaf") continue;
        const bool counted = o.at("counted").get<bool>();
        if (counted && !was_counted[id] && o.at("birth_day").get<int>() > 0) {
          // a leaf that has just been counted: tomato-038 270 degCd from initiation to the count, stage near 0
          CHECK(std::abs(o.at("count_tt").get<double>() - 270.) <= 1.5 * day_tt);
          CHECK(std::abs(o.at("unit_stage").get<double>()) <= 0.05);
          ++observed;
        }
        was_counted[id] = counted;
      }
    CHECK(observed >= 20);
  }
}

TEST_CASE("v2.2 A8 closure identity and determinism", "[seedling-v22]") {
  auto closure = [](const Frames& f) {
    for (const auto& frame : f) {
      const double lhs = metric(frame, "seed_source_dry_g") + metric(frame, "assimilated_dry_g");
      const double rhs = metric(frame, "dry_biomass_g") + metric(frame, "harvest_dry_g") + metric(frame, "removed_dry_g") +
                         metric(frame, "respired_dry_g") + metric(frame, "reserve_dry_g");
      REQUIRE(std::abs(lhs - rhs) <= 1e-12 * std::max(1., lhs));
    }
  };
  for (const auto& c : seedling_matrix()) closure(chamber(c.set, "S", c.temperature, c.par));
  closure(nominal());
  const auto repeat = run_frames(chamber_spec("calypso", "S", 20., 6., true), 60);
  const auto& first = chamber("calypso", "S", 20., 6.);
  for (size_t d = 0; d < repeat.size(); ++d) REQUIRE(repeat[d].dump() == first[d].dump());
}

TEST_CASE("v2.2 A9 root to shoot ratio from day 10 after emergence to first anthesis stays inside 0.10-0.20", "[seedling-v22]") {
  for (const auto& c : seedling_matrix()) {
    CAPTURE(c.set, c.temperature, c.par);
    const auto& f = chamber(c.set, "S", c.temperature, c.par);
    int flowering = f.back().at("lifecycle").at("actual_flowering_day").get<int>();
    REQUIRE(flowering > 0);
    // The primary root has no sink on the emergence day (its length fraction is 0) and builds its 15% share of the
    // pool-fed growth from zero (version 2 behaviour). With fallback F1 the reserve-fed cotyledon expansion is served before
    // the common pool, so the transient is a few days longer (the share first reaches 0.10 on day 8 after emergence at 16 C
    // PAR 3, day 6 at 20 C, day 7 at 24 C) and the band is checked from day 10 after emergence.
    for (int d = emergence(f) + 10; d <= flowering; ++d) {
      const double shoot = dry_of(f[static_cast<size_t>(d)], {"leaf", "cotyledon", "stem"});
      const double rootdm = dry_of(f[static_cast<size_t>(d)], {"root"});
      if (shoot <= 0) continue;
      CAPTURE(d, shoot, rootdm);
      CHECK(rootdm / shoot >= 0.10);
      CHECK(rootdm / shoot <= 0.20);
    }
  }
}

TEST_CASE("v2.2 true-leaf area exceeds the cotyledon area by 270 degCd at 20 degC, PAR 6", "[seedling-v22]") {
  const auto& f = chamber("calypso", "S", 20., 6.);
  const int day = emergence(f) + static_cast<int>(std::ceil(270. / 16.));
  CHECK(true_leaf_area(f[static_cast<size_t>(day)]) > cotyledon_area(f[static_cast<size_t>(day)]));
  CHECK(metric(f[static_cast<size_t>(day)], "initiated_leaf_count") >= 3);
  CHECK(metric(f[static_cast<size_t>(day)], "leaf_count") <= 1);
}

TEST_CASE("v2.2 bundle round trip keeps the initiation state", "[seedling-v22]") {
  Simulation source(chamber_spec("calypso", "S", 20., 6., true));
  source.run_to(40);
  auto restored = Simulation::from_bundle(source.bundle());
  source.run_to(60);
  restored.run_to(60);
  CHECK(source.snapshot(60) == restored.snapshot(60));
  (void)kPi;
}
