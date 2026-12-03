#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <limits>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "cropsim/sim/w4_controlled.hpp"

namespace {
using namespace cropsim::sim::w4_controlled_v1;
using cropsim::sim::Json;
constexpr double seedling_mass = 148.715 + 148.715 / 9;
constexpr double photons = 13.248;
constexpr double chl_conversion = .044010 * .682;
constexpr auto source0 = SourceRule::linear_beer_quantum_slope;
constexpr auto source1 = SourceRule::patch_leaf_response;
constexpr auto demand0 = DemandRule::absolute_headroom;
constexpr auto demand1 = DemandRule::daily_increment;

Json load(const std::filesystem::path& path) {
  std::ifstream input(path);
  REQUIRE(input.is_open());
  return Json::parse(input);
}

const std::filesystem::path tests = std::filesystem::path(CROPSIM_GOLDEN_DIR).parent_path();
const auto project = tests.parent_path();

const Json& base_document() {
  static const auto base = load(project / "examples/research/w4_plant_v1.json");
  return base;
}

const Json& expected() {
  static const auto fixture = load(tests / "data/single_plant/w4_controlled/analytic-expected.json");
  return fixture;
}

Json case_document(std::string_view treatment, int d, int s, unsigned depth = 1) {
  auto document = base_document();
  document["format"] = "cropsim-w4-controlled-scenario-1";
  document["model_profile"] = {{"id", "twiggy-red-controlled-comparison"}, {"version", 1}};
  document["case_id"] = "CTRLPLANT-" + std::string(treatment) + "-D" + std::to_string(d) + "S" + std::to_string(s);
  document["demand_rule"] = d == 0 ? "absolute-headroom" : "daily-increment";
  document["source_rule"] = s == 0 ? "linear-beer-quantum-slope" : "patch-leaf-response";
  document["initial"]["subdivision_depth"] = depth;
  for (const auto* pointer : {"/case_id", "/demand_rule", "/source_rule", "/initial/subdivision_depth", "/days"})
    document["provenance"][pointer] = {{"confidence", "D"}, {"origin", "W4_CONTROLLED_COMPARISON_CONTRACT.md v1"},
                                       {"units", "see resolved parameters"}, {"description", pointer}};
  if (treatment == "SHA") {
    for (auto& day : document.at("days"))
      day.at("intervals").at(0).at("beams").at(0).at("normal_par_umol_photons_m2_s") = 115.0;
  }
  if (treatment == "LOD")
    document["days"][27]["events"] = Json::array({{{"kind", "thin_fruit"}, {"organ_id", 34}}});
  return document;
}

void close(double actual, double expected_value, double absolute = 1e-10, double relative = 1e-10) {
  CAPTURE(actual, expected_value);
  REQUIRE(std::isfinite(actual));
  CHECK(std::abs(actual - expected_value) <= absolute + relative * std::max(std::abs(actual), std::abs(expected_value)));
}

double value(const Json& object, const std::string& field) { return object.at(field).get<double>(); }

const plant::OrganGrowth& growth_for(const plant::DayDiagnostics& day, std::uint32_t id) {
  const auto found = std::ranges::find(day.growth, id, &plant::OrganGrowth::organ_id);
  REQUIRE(found != day.growth.end());
  return *found;
}

double independent_leaf_source(const plant::DayDiagnostics& day) {
  double molar_dose = 0;
  for (const auto& interval : day.intervals) {
    for (const auto& patch : interval.patches) {
      const double light_limited = .06 * patch.absorbed_par_umol_photons_m2_s;
      const double sum = 27 + light_limited;
      const double potential = (sum - std::sqrt(sum * sum - 4 * .7 * 27 * light_limited)) / (2 * .7);
      molar_dose += potential * patch.active_area_m2 * 3600 * interval.duration_hours;
    }
  }
  return molar_dose * day.remaining_photosynthesis_fraction * chl_conversion;
}

double structural_stock(const plant::State& state) {
  double sum = 0;
  for (const auto& organ : state.organs)
    if (organ.attached) sum += organ.structural_dm_mg;
  return sum;
}

double reserve_exports(const plant::Ledger& ledger) {
  return ledger.harvest.reserve_ch2o_mg + ledger.management.reserve_ch2o_mg + ledger.shedding.reserve_ch2o_mg;
}

constexpr std::array classes{&plant::StructuralMass::root_dm_mg, &plant::StructuralMass::stem_dm_mg,
                             &plant::StructuralMass::leaf_dm_mg, &plant::StructuralMass::truss_support_dm_mg,
                             &plant::StructuralMass::fruit_dm_mg};

std::size_t stock_class(plant::OrganKind kind) {
  switch (kind) {
    case plant::OrganKind::root: return 0;
    case plant::OrganKind::internode: return 1;
    case plant::OrganKind::cotyledon:
    case plant::OrganKind::leaf: return 2;
    case plant::OrganKind::truss_support: return 3;
    case plant::OrganKind::fruit: return 4;
  }
  throw std::invalid_argument("unexpected organ kind");
}

std::array<double, 5> stock_by_class(const plant::State& state) {
  std::array<double, 5> sums{};
  for (const auto& organ : state.organs)
    if (organ.attached) sums.at(stock_class(organ.kind)) += organ.structural_dm_mg;
  return sums;
}

void budget(const plant::State& opening, const plant::State& closing, const plant::DayDiagnostics& day) {
  close(day.maintenance_requested_ch2o_mg, day.maintenance_paid_ch2o_mg + day.maintenance_unpaid_ch2o_mg);
  close(day.maintenance_paid_ch2o_mg, std::min(day.maintenance_requested_ch2o_mg, day.gross_ch2o_mg));
  close(opening.reserve_ch2o_mg + day.gross_ch2o_mg,
        closing.reserve_ch2o_mg + day.maintenance_paid_ch2o_mg + day.total_allocation_ch2o_mg + reserve_exports(day.ledger));
  double allocation = 0;
  double demand = 0;
  double vegetative = 0;
  constexpr std::array costs{1.39, 1.45, 1.39, 1.45, 1.37};
  for (const auto& sink : day.growth) {
    const auto kind = stock_class(opening.organs.at(sink.organ_id - 1).kind);
    allocation += sink.allocation_ch2o_mg;
    demand += sink.demand_ch2o_mg;
    if (kind == 1 || kind == 2) vegetative += sink.eligible_gain_dm_mg;
    close(sink.structural_gain_dm_mg * costs.at(kind), sink.allocation_ch2o_mg);
    close(sink.eligible_gain_dm_mg * costs.at(kind), sink.demand_ch2o_mg);
  }
  close(allocation, day.total_allocation_ch2o_mg);
  close(demand, day.total_demand_ch2o_mg);
  close(growth_for(day, 1).eligible_gain_dm_mg, vegetative / 9);
  const auto initial = stock_by_class(opening);
  const auto final = stock_by_class(closing);
  for (std::size_t i = 0; i < classes.size(); ++i) {
    const auto field = classes.at(i);
    close(initial.at(i) + day.ledger.structural_gain.*field,
          final.at(i) + day.ledger.harvest.structure.*field + day.ledger.management.structure.*field +
              day.ledger.shedding.structure.*field);
  }
}
} // namespace

TEST_CASE("W4 controlled Beer operator uses incident SI energy and scale-safe interception", "[w4-controlled]") {
  const auto& spectrum = expected().at("spectrum");
  const auto area = value(spectrum, "seedling_area");
  const auto beam = evaluate_beer_source(photons, area);
  close(beam.incident_par_mj_m2, value(spectrum, "ref_incident"));
  close(beam.beer_intercepted_par_mj_per_plant, value(spectrum, "ref_interception"));
  close(beam.beer_model_gross_ch2o_mg, value(spectrum, "ref_gross"));
  close(beam.beer_model_gross_ch2o_mg / beam.beer_intercepted_par_mj_per_plant, value(spectrum, "beer_coefficient"));
  const auto shade = evaluate_beer_source(photons / 2, area);
  close(shade.incident_par_mj_m2, beam.incident_par_mj_m2 / 2);
  close(shade.beer_intercepted_par_mj_per_plant, beam.beer_intercepted_par_mj_per_plant / 2);
  close(shade.beer_model_gross_ch2o_mg, beam.beer_model_gross_ch2o_mg / 2);
  const auto no_dose = evaluate_beer_source(0, area);
  CHECK(no_dose.incident_par_mj_m2 == 0);
  CHECK(no_dose.beer_intercepted_par_mj_per_plant == 0);
  CHECK(no_dose.beer_model_gross_ch2o_mg == 0);
  const auto no_area = evaluate_beer_source(photons, 0);
  CHECK(no_area.incident_par_mj_m2 > 0);
  CHECK(no_area.beer_intercepted_par_mj_per_plant == 0);
  CHECK(no_area.beer_model_gross_ch2o_mg == 0);
  const auto tiny = evaluate_beer_source(photons, 1e-200);
  close(tiny.beer_intercepted_par_mj_per_plant, value(spectrum, "ref_incident") * .65e-200, 0);
  CHECK(tiny.beer_model_gross_ch2o_mg > 0);
  const auto saturated = evaluate_beer_source(photons, 1e100);
  close(saturated.beer_intercepted_par_mj_per_plant, value(spectrum, "ref_incident") / 35);
  CHECK_THROWS(evaluate_beer_source(-1, 0));
  CHECK_THROWS(evaluate_beer_source(0, -1));
  CHECK_THROWS(evaluate_beer_source(0, std::numeric_limits<double>::quiet_NaN()));

  const auto base = plant::parse_scenario(base_document());
  auto no_canopy = plant::initialize(base);
  for (auto& organ : no_canopy.organs)
    if (stock_class(organ.kind) == 2) organ.structural_dm_mg = 0;
  const plant::DayInput compressed{1, 5.7, {}, {{0, std::numeric_limits<double>::denorm_min(),
                                                  {{{0, 0, 1}, std::ldexp(1.0, 1000)}}, {}}}};
  const auto tiny_duration = advance_day(base.config, no_canopy, compressed, {demand1, source0});
  close(tiny_duration.source.incident_par_mj_m2, .0036 * std::ldexp(1.0, -74) * value(spectrum, "mj_per_mol"), 0);
  CHECK(tiny_duration.source.beer_intercepted_par_mj_per_plant == 0);
  CHECK(tiny_duration.plant.diagnostics.gross_ch2o_mg == 0);
}

TEST_CASE("W4 controlled day one routes independent beta demand and the selected source into one pool", "[w4-controlled]") {
  const auto base = plant::parse_scenario(base_document());
  const auto opening = plant::initialize(base);
  const auto& oracle = expected().at("day1");
  for (const auto demand : {demand0, demand1}) {
    for (const auto source : {source0, source1}) {
      const std::string key = demand == demand0 ? "D0" : "D1";
      CAPTURE(key, static_cast<int>(source));
      const auto step = advance_day(base.config, opening, base.days.front(), {demand, source});
      const auto& day = step.plant.diagnostics;
      budget(opening, step.plant.closing_state, day);
      CHECK(day.remaining_photosynthesis_fraction == 1);
      CHECK(day.maintenance_paid_ch2o_mg == 0);
      close(day.opening_lamina_area_m2, value(expected().at("spectrum"), "seedling_area"));
      close(step.source.leaf_model_gross_ch2o_mg, independent_leaf_source(day));
      close(step.source.beer_model_gross_ch2o_mg, value(expected().at("spectrum"), "ref_gross"));
      const double gross = source == source0 ? value(expected().at("spectrum"), "ref_gross") : 23.966286868559177;
      close(day.gross_ch2o_mg, gross);
      const double expected_demand = value(oracle.at("demand"), key);
      close(day.total_demand_ch2o_mg, expected_demand);
      close(growth_for(day, 1).eligible_gain_dm_mg, value(oracle.at("root_request"), key));
      const double limiter = gross / expected_demand;
      for (std::uint32_t id = 2; id <= 9; ++id) {
        const auto& expected_sink = oracle.at("growth").at(std::to_string(id));
        const auto& observed = growth_for(day, id);
        close(observed.opening_potential_dm_mg, value(expected_sink, "opening_potential"));
        close(observed.closing_potential_dm_mg, value(expected_sink, "closing_potential"));
        close(observed.eligible_gain_dm_mg, value(expected_sink, key));
        if (demand == demand0 && id != 2) CHECK(observed.demand_ch2o_mg == 0);
      }
      close(growth_for(day, 2).structural_gain_dm_mg, value(oracle.at("growth").at("2"), key) * limiter);
      close(day.total_allocation_ch2o_mg, gross);
      CHECK(step.plant.closing_state.reserve_ch2o_mg == 0);
    }
  }
}

TEST_CASE("W4 controlled S0 preserves optical observations and S1 applies q once", "[w4-controlled]") {
  const auto base = plant::parse_scenario(base_document());
  auto opening = plant::initialize(base);
  opening.relative_growth_rates_per_day.fill(.1);
  const double capacity = .2 * seedling_mass;
  const double maintenance = (66.215 * .03 + 82.5 * .015 + (148.715 / 9) * .01) *
                             std::exp2(-.4) * (-std::expm1(-3.3));
  for (const double reserve_ratio : {1., 2.}) {
    opening.reserve_ch2o_mg = capacity * reserve_ratio;
    const auto s0 = advance_day(base.config, opening, base.days.front(), {demand1, source0});
    const auto s1 = advance_day(base.config, opening, base.days.front(), {demand1, source1});
    const auto& d0 = s0.plant.diagnostics;
    const auto& d1 = s1.plant.diagnostics;
    const double q = reserve_ratio == 1 ? .5 : 0;
    close(d0.remaining_photosynthesis_fraction, q);
    close(d1.remaining_photosynthesis_fraction, q);
    close(d0.maintenance_requested_ch2o_mg, maintenance);
    close(d1.maintenance_requested_ch2o_mg, maintenance);
    REQUIRE(d0.intervals.size() == d1.intervals.size());
    REQUIRE_FALSE(d0.intervals.front().patches.empty());
    REQUIRE(d0.intervals.front().patches.size() == d1.intervals.front().patches.size());
    close(s0.source.leaf_model_gross_ch2o_mg, independent_leaf_source(d0));
    close(s1.source.leaf_model_gross_ch2o_mg, q * 23.966286868559177);
    close(s0.source.leaf_model_gross_ch2o_mg, s1.source.leaf_model_gross_ch2o_mg);
    close(d0.gross_ch2o_mg, value(expected().at("spectrum"), "ref_gross"));
    close(d1.gross_ch2o_mg, s1.source.leaf_model_gross_ch2o_mg);
    if (q == 0) {
      CHECK(d1.gross_ch2o_mg == 0);
      CHECK(d1.maintenance_paid_ch2o_mg == 0);
      close(d1.maintenance_unpaid_ch2o_mg, maintenance);
      CHECK(d1.total_allocation_ch2o_mg > 0);
      CHECK(d0.gross_ch2o_mg > 0);
    }
    budget(opening, s0.plant.closing_state, d0);
    budget(opening, s1.plant.closing_state, d1);
  }

  opening.reserve_ch2o_mg = capacity;
  const auto geometry = advance_day(base.config, opening, base.days.front(), {demand1, source0});
  auto prescribed_config = base.config;
  prescribed_config.light_mode = plant::LightMode::prescribed_absorbed;
  plant::DayInput prescribed{1, 21, {}, {}};
  for (const auto& interval : geometry.plant.diagnostics.intervals) {
    plant::IntervalInput row{interval.start_hour, interval.end_hour, {}, {}};
    for (const auto& patch : interval.patches) row.patches.push_back(patch);
    prescribed.intervals.push_back(std::move(row));
  }
  const std::array dose{photons};
  const auto replay = advance_day(prescribed_config, opening, prescribed, {demand1, source0}, dose);
  close(replay.source.incident_par_mj_m2, geometry.source.incident_par_mj_m2);
  close(replay.plant.diagnostics.gross_ch2o_mg, geometry.plant.diagnostics.gross_ch2o_mg);
  close(structural_stock(replay.plant.closing_state), structural_stock(geometry.plant.closing_state));
  CHECK_THROWS(advance_day(prescribed_config, opening, prescribed, {demand1, source0}));
  const std::array dark_dose{0.};
  const auto no_incident = advance_day(prescribed_config, opening, prescribed, {demand1, source0}, dark_dose);
  CHECK(no_incident.plant.diagnostics.gross_ch2o_mg == 0);
  CHECK(no_incident.source.incident_par_mj_m2 == 0);
  CHECK(no_incident.source.leaf_model_gross_ch2o_mg > 0);
  CHECK_FALSE(no_incident.plant.diagnostics.intervals.front().patches.empty());
}

TEST_CASE("W4 controlled Beer source still sheds leaves observed at low absorbed light", "[w4-controlled]") {
  const auto base = plant::parse_scenario(base_document());
  auto opening = plant::initialize(base);
  opening.reserve_ch2o_mg = .4 * seedling_mass;
  opening.organs.at(5).age_degree_days = 600;
  opening.organs.at(6).age_degree_days = 600;
  const auto probe = plant::advance_day(base.config, opening, {1, 5.7, {}, {}});
  auto config = base.config;
  config.light_mode = plant::LightMode::prescribed_absorbed;
  plant::IntervalInput interval{0, 16, {}, {}};
  for (const auto& patch : probe.diagnostics.opening_patches)
    interval.patches.push_back({patch.leaf_id, patch.patch_id, patch.facet_id, patch.child_path, patch.active_area_m2, 0});
  const std::array dose{photons};
  const auto result = advance_day(config, opening, {1, 5.7, {}, {interval}}, {demand1, source0}, dose);
  CHECK(result.plant.diagnostics.gross_ch2o_mg > 0);
  CHECK(result.source.leaf_model_gross_ch2o_mg == 0);
  close(result.plant.diagnostics.ledger.shedding.structure.leaf_dm_mg, 50.4);
  CHECK(result.plant.diagnostics.ledger.shedding.reserve_ch2o_mg > 0);
  CHECK_FALSE(result.plant.closing_state.organs.at(5).attached);
  CHECK_FALSE(result.plant.closing_state.organs.at(6).attached);
  budget(opening, result.plant.closing_state, result.plant.diagnostics);
}

TEST_CASE("W4 controlled nonlinear leaf route preserves the shared initial slope and saturation", "[w4-controlled]") {
  const auto base = plant::parse_scenario(base_document());
  const auto opening = plant::initialize(base);
  const auto probe = plant::advance_day(base.config, opening, {1, 5.7, {}, {}});
  auto config = base.config;
  config.light_mode = plant::LightMode::prescribed_absorbed;
  const std::array dose{0.};
  const double multiplier = value(expected().at("spectrum"), "seedling_area") * 3600 * chl_conversion;
  for (const double intensity : {1e-8, 1e12}) {
    plant::IntervalInput interval{0, 1, {}, {}};
    for (const auto& patch : probe.diagnostics.opening_patches)
      interval.patches.push_back({patch.leaf_id, patch.patch_id, patch.facet_id, patch.child_path,
                                  patch.active_area_m2, intensity});
    const auto result = advance_day(config, opening, {1, 5.7, {}, {interval}}, {demand1, source1}, dose);
    CHECK(result.source.beer_model_gross_ch2o_mg == 0);
    const double target = intensity < 1 ? .06 * intensity : 27;
    close(result.plant.diagnostics.gross_ch2o_mg / multiplier, target, 0, 1e-8);
  }
}

TEST_CASE("W4 controlled absolute demand retains unfunded cold and expired headroom", "[w4-controlled]") {
  const auto base = plant::parse_scenario(base_document());
  auto opening = plant::initialize(base);
  auto& test_leaf = opening.organs.at(5);
  test_leaf.age_degree_days = 4;
  test_leaf.structural_dm_mg = 2;
  test_leaf.curve = plant::GrowthCurve{10, 0, 2};
  const auto starved = advance_day(base.config, opening, {1, 0, {}, {}}, {demand0, source0});
  const auto& first = starved.plant.diagnostics;
  CHECK(first.thermal_increment_degree_days == 0);
  CHECK(first.gross_ch2o_mg == 0);
  CHECK(first.total_allocation_ch2o_mg == 0);
  close(growth_for(first, 6).eligible_gain_dm_mg, 8);
  CHECK(starved.plant.closing_state.organs.at(5).structural_dm_mg == 2);
  auto recovered = starved.plant.closing_state;
  recovered.reserve_ch2o_mg = 10000;
  const auto catchup = advance_day(base.config, recovered, {2, 0, {}, {}}, {demand0, source0});
  const auto expired = advance_day(base.config, recovered, {2, 0, {}, {}}, {demand1, source0});
  budget(recovered, catchup.plant.closing_state, catchup.plant.diagnostics);
  budget(recovered, expired.plant.closing_state, expired.plant.diagnostics);
  close(growth_for(catchup.plant.diagnostics, 6).structural_gain_dm_mg, 8);
  CHECK(growth_for(expired.plant.diagnostics, 6).eligible_gain_dm_mg == 0);
  CHECK(expired.plant.closing_state.organs.at(5).structural_dm_mg == 2);

  auto crossing = opening;
  crossing.organs.at(5).age_degree_days = 1;
  crossing.reserve_ch2o_mg = 10000;
  const auto absolute_crossing = advance_day(base.config, crossing, {1, 7.7, {}, {}}, {demand0, source0});
  const auto incremental_crossing = advance_day(base.config, crossing, {1, 7.7, {}, {}}, {demand1, source0});
  const auto& crossed = growth_for(incremental_crossing.plant.diagnostics, 6);
  close(crossed.opening_potential_dm_mg, 7.5);
  close(crossed.closing_potential_dm_mg, 10);
  close(crossed.eligible_gain_dm_mg, 2.5);
  close(growth_for(absolute_crossing.plant.diagnostics, 6).eligible_gain_dm_mg, 8);
  close(absolute_crossing.plant.closing_state.organs.at(5).structural_dm_mg, 10);
  close(incremental_crossing.plant.closing_state.organs.at(5).structural_dm_mg, 4.5);
  close(incremental_crossing.plant.closing_state.organs.at(5).age_degree_days, 3);
  const auto after_crossing = advance_day(base.config, incremental_crossing.plant.closing_state,
                                          {2, 0, {}, {}}, {demand1, source0});
  CHECK(growth_for(after_crossing.plant.diagnostics, 6).eligible_gain_dm_mg == 0);
  close(after_crossing.plant.closing_state.organs.at(5).structural_dm_mg, 4.5);

  auto aged = plant::run_to(base, 65).snapshots.back();
  auto& fruit = aged.organs.at(33);
  REQUIRE(fruit.id == 34);
  REQUIRE(fruit.attached);
  REQUIRE(fruit.ripe);
  REQUIRE(fruit.curve.has_value());
  fruit.structural_dm_mg = fruit.curve->maximum_structural_dm_mg - 2;
  aged.reserve_ch2o_mg = 10000;
  const auto ripe_absolute = advance_day(base.config, aged, {66, 0, {}, {}}, {demand0, source0});
  const auto ripe_increment = advance_day(base.config, aged, {66, 0, {}, {}}, {demand1, source0});
  close(growth_for(ripe_absolute.plant.diagnostics, 34).eligible_gain_dm_mg, 2);
  CHECK(growth_for(ripe_increment.plant.diagnostics, 34).eligible_gain_dm_mg == 0);
  budget(aged, ripe_absolute.plant.closing_state, ripe_absolute.plant.diagnostics);
}

TEST_CASE("W4 controlled keeps all frozen identities and canonical parsed input digests", "[w4-controlled]") {
  for (const auto* treatment : {"REF", "SHA", "LOD"}) {
    for (int d : {0, 1}) {
      for (int s : {0, 1}) {
        for (unsigned depth : {1U, 4U, 5U}) {
          const auto document = case_document(treatment, d, s, depth);
          const auto scenario = parse_scenario(document);
          CAPTURE(scenario.case_id(), depth);
          CHECK(scenario.document().dump() == document.dump());
          const auto digest = expected().at("case_sha256").at(scenario.case_id()).at(std::to_string(depth));
          CHECK(scenario.case_sha256() == digest.get<std::string>());
          CHECK(scenario.plant_scenario().config.subdivision_depth == depth);
          CHECK(scenario.plant_scenario().days.size() == 80);
          CHECK(scenario.operators().demand == (d == 0 ? demand0 : demand1));
          CHECK(scenario.operators().source == (s == 0 ? source0 : source1));
        }
      }
    }
  }
}

TEST_CASE("W4 controlled LOD matches its REF prefix then exports the positive prospective fruit", "[w4-controlled]") {
  for (int d : {0, 1}) {
    for (int s : {0, 1}) {
      CAPTURE(d, s);
      const auto reference = parse_scenario(case_document("REF", d, s));
      const auto load = parse_scenario(case_document("LOD", d, s));
      const auto ref = run_to(reference, 27);
      const auto lod = run_to(load, 29);
      REQUIRE(lod.plant.snapshots.size() == 30);
      const auto ref_bundle = make_bundle(reference, ref);
      const auto lod_bundle = make_bundle(load, lod);
      for (std::size_t i = 0; i < ref.plant.snapshots.size(); ++i)
        CHECK(ref_bundle.at("snapshots").at(i) == lod_bundle.at("snapshots").at(i));
      for (std::size_t i = 0; i < ref.plant.days.size(); ++i)
        CHECK(ref_bundle.at("days").at(i) == lod_bundle.at("days").at(i));

      const auto& preflight = ref.plant.snapshots.back();
      const auto& fruit = preflight.organs.at(33);
      const auto& truss = preflight.organs.at(17);
      CHECK(fruit.id == 34);
      CHECK(fruit.birth_day == 25);
      CHECK(fruit.parent_id == 18);
      CHECK(fruit.slot == 1);
      CHECK(fruit.attached);
      CHECK_FALSE(fruit.ripe);
      REQUIRE(fruit.structural_dm_mg > 0);
      CHECK(truss.attached);
      CHECK(truss.axis_id == 0);
      CHECK(truss.rank == 6);
      const auto found = std::ranges::find_if(ref.plant.days.at(24).events, [](const auto& event) {
        return event.kind == plant::EventKind::fruit_set && event.organ_id == 34;
      });
      CHECK(found != ref.plant.days.at(24).events.end());
      CHECK(ref.plant.snapshots.at(25).organs.at(33).structural_dm_mg == 0);
      const auto& transfer = lod.plant.days.at(27);
      const auto removed = std::ranges::find_if(transfer.events, [](const auto& event) {
        return event.kind == plant::EventKind::thin_fruit && event.organ_id == 34;
      });
      REQUIRE(removed != transfer.events.end());
      close(removed->exported_structural_dm_mg, fruit.structural_dm_mg);
      close(removed->exported_reserve_ch2o_mg,
            preflight.reserve_ch2o_mg * fruit.structural_dm_mg / structural_stock(preflight));
      close(transfer.ledger.management.structure.fruit_dm_mg, fruit.structural_dm_mg);
      if (d == 1 && s == 1) close(removed->exported_structural_dm_mg, 14.349531557212245);
      for (std::size_t day : {28U, 29U}) {
        const auto& erased = lod.plant.snapshots.at(day).organs.at(33);
        CHECK(erased.id == 34);
        CHECK(erased.removal_day == 28);
        CHECK_FALSE(erased.attached);
        CHECK(erased.structural_dm_mg == 0);
        const auto& state = lod.plant.snapshots.at(day);
        CHECK(std::ranges::count_if(state.organs, [](const auto& organ) {
          return organ.parent_id == 18 && organ.kind == plant::OrganKind::fruit && organ.slot == 1;
        }) == 1);
        const auto& diagnostics = lod.plant.days.at(day - 1);
        const auto sink = std::ranges::find(diagnostics.growth, 34U, &plant::OrganGrowth::organ_id);
        if (sink != diagnostics.growth.end()) CHECK(sink->demand_ch2o_mg == 0);
        budget(lod.plant.snapshots.at(day - 1), state, diagnostics);
      }
      CHECK(lod.plant.days.at(28).ledger.management.structure.fruit_dm_mg == 0);
      if (d == 1 && s == 1) {
        auto buffered = preflight;
        buffered.reserve_ch2o_mg = 10;
        const auto removal = advance_day(load.plant_scenario().config, buffered,
                                         load.plant_scenario().days.at(27), {demand1, source1});
        const auto& day = removal.plant.diagnostics;
        const double reserve_export = 10 * fruit.structural_dm_mg / structural_stock(preflight);
        CHECK(reserve_export > 0);
        close(day.ledger.management.reserve_ch2o_mg, reserve_export);
        close(day.post_management_reserve_ch2o_mg, 10 - reserve_export);
        budget(buffered, removal.plant.closing_state, day);
      }
    }
  }
}
