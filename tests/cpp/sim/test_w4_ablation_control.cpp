#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <limits>
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "cropsim/foundation/build_info.hpp"
#include "cropsim/sim/w4_profile.hpp"

namespace {
using cropsim::sim::Json;
using cropsim::sim::Simulation;
namespace profile = cropsim::sim::w4_profile_v1;
namespace internode = profile::internode;
namespace leaf = profile::leaf_source;

const auto repository = std::filesystem::path(CROPSIM_GOLDEN_DIR).parent_path().parent_path();

double number(const Json& object, const char* key) {
  return object.at(key).get<double>();
}

void near(double actual, double expected) {
  CAPTURE(actual, expected);
  CHECK(std::isfinite(actual));
  CHECK(std::abs(actual - expected) <= 1e-10 + 1e-10 * std::max(std::abs(actual), std::abs(expected)));
}

void relative(double actual, double expected) {
  CAPTURE(actual, expected);
  REQUIRE(expected > 0);
  CHECK(std::abs(actual / expected - 1) <= 5e-14);
}

double dose(const Json& optics, double flux, double hours) {
  const double wavelength_m = number(optics, "wavelength_nm") * 1e-9;
  const double energy_j_per_photon =
      number(optics, "planck_j_s") * number(optics, "light_speed_m_s") / wavelength_m;
  const double photons_m2 = flux * hours * 3600 * 1e-6 * number(optics, "avogadro_per_mol");
  return photons_m2 * energy_j_per_photon * 1e-6;
}

Json prepare_legacy_probe(const Json& probe) {
  const auto template_path = repository / probe.at("template").get<std::string>();
  const Json spec = {
      {"template", template_path.string()},
      {"seed", probe.at("seed")},
      {"variant", probe.at("variant")},
      {"paramset", probe.at("paramset")},
      {"overrides", {{"/phenology/simulation/assimilation_rue_g_mj",
                      {{"v", probe.at("assimilation_rue_g_mj")}, {"conf", "D"}, {"unit", "g_per_MJ_PAR"},
                       {"note", "Fixed synthetic W4 source-probe coefficient"}}}}},
      {"environment", {{"mode", "constant"}, {"temperature", probe.at("warm_temperature_c")},
                       {"par_mj_m2_day", probe.at("warm_par_mj_m2_day")},
                       {"ground_area_m2", probe.at("ground_area_m2")},
                       {"water_stress", probe.at("water_stress")},
                       {"nitrogen_stress", probe.at("nitrogen_stress")}}}};
  Simulation warm(spec);
  const int warm_day = probe.at("warm_through_day").get<int>();
  warm.run_to(warm_day);
  REQUIRE(warm.current_day() == warm_day);
  REQUIRE(warm.at(warm_day).assimilated_dry_g == 0);

  // Prepare an explicit source area in a copied legacy snapshot. The warm-up
  // supplies the normal graph and continuation; the CTL plate supplies area.
  auto checkpoint = warm.bundle();
  REQUIRE(checkpoint.at("format") == "cropsim-run-2");
  auto& frame = checkpoint.at("frames").back();
  bool found = false;
  for (auto& organ : frame.at("organs")) {
    if (organ.at("id") == probe.at("prepared_leaf_id")) {
      REQUIRE(organ.at("type") == "leaf");
      REQUIRE(organ.at("removed") == false);
      organ.at("leaf_area_m2") = probe.at("prepared_total_leaf_area_m2");
      found = true;
    } else if (organ.at("type") == "leaf" || organ.at("type") == "cotyledon") {
      organ.at("leaf_area_m2") = 0;
    }
  }
  REQUIRE(found);
  frame.at("metrics").at("leaf_area_m2") = probe.at("prepared_total_leaf_area_m2");
  return checkpoint;
}

double legacy_gross_gdm(Json checkpoint, const Json& probe, double incident_energy, double temperature_c) {
  auto& environment = checkpoint.at("run_spec").at("environment");
  environment.at("par_mj_m2_day") = incident_energy;
  environment.at("temperature") = temperature_c;
  auto legacy = Simulation::from_bundle(checkpoint);
  const int opening_day = legacy.current_day();
  double leaf_area = 0;
  for (const auto& organ : legacy.at(opening_day).organs)
    if (!organ.removed && (organ.type == "leaf" || organ.type == "cotyledon")) leaf_area += organ.area;
  REQUIRE(leaf_area == number(probe, "prepared_total_leaf_area_m2"));
  legacy.run_to(opening_day + 1);
  REQUIRE(legacy.current_day() == opening_day + 1);
  const auto used = legacy.diagnostics().at("used_parameters");
  CHECK(used.at("assimilation_rue_g_mj").at("used_si_value") == probe.at("assimilation_rue_g_mj"));
  CHECK(used.at("light_extinction_coefficient").at("used_si_value") == probe.at("light_extinction_coefficient"));
  return legacy.at(opening_day + 1).assimilated_dry_g - legacy.at(opening_day).assimilated_dry_g;
}

Json treatment_scenario(const Json& reference, const Json& treatment) {
  auto scenario = reference;
  for (const auto& extra : treatment.at("additional_internodes"))
    scenario.at("initial").at("internodes").push_back(extra);
  for (auto& day : scenario.at("days")) {
    auto& flux = day.at("intervals").at(0).at("patches").at(0).at("absorbed_par_umol_photons_m2_s");
    flux = flux.get<double>() * number(treatment, "photon_factor");
    CHECK(flux == treatment.at("absorbed_par_umol_photons_m2_s"));
  }
  return scenario;
}

struct Ledger {
  std::vector<internode::OrganInput> organs;
  double reserve{};
  double cumulative_gross{};
  double cumulative_allocation{};
};

struct Source {
  double q{};
  double gross{};
  Json co2_umol;
};

internode::DayResult headroom_step(const Ledger& opening, const profile::DayInput& day, double gross,
                                 const Json& closing_targets) {
  internode::DayResult result{};
  const std::size_t day_index = day.day - 1;
  const double target = closing_targets.at(day_index).get<double>();
  const double previous_target = day_index == 0 ? 0 : closing_targets.at(day_index - 1).get<double>();
  for (const auto& organ : opening.organs) {
    internode::OrganResult output{};
    output.id = organ.id;
    output.rank = organ.rank;
    output.age_degree_days = organ.age_degree_days + std::max(day.mean_temperature_c - 5.7, 0.0);
    output.closing_potential_dm_mg = target;
    output.potential_increment_dm_mg = target - previous_target;
    output.demand_ch2o_mg = organ.cost_mg_ch2o_per_mg_structural_dm * std::max(target - organ.structural_dm_mg, 0.0);
    result.total_demand_ch2o_mg += output.demand_ch2o_mg;
    result.organs.push_back(output);
  }
  const double available = opening.reserve + gross;
  result.total_allocation_ch2o_mg = std::min(result.total_demand_ch2o_mg, available);
  result.closing_reserve_ch2o_mg = available - result.total_allocation_ch2o_mg;
  for (std::size_t i = 0; i < opening.organs.size(); ++i) {
    const auto& organ = opening.organs.at(i);
    auto& output = result.organs.at(i);
    if (result.total_demand_ch2o_mg > 0)
      output.allocation_ch2o_mg = result.total_allocation_ch2o_mg *
                                  (output.demand_ch2o_mg / result.total_demand_ch2o_mg);
    output.structural_gain_dm_mg = output.allocation_ch2o_mg / organ.cost_mg_ch2o_per_mg_structural_dm;
    output.structural_dm_mg = organ.structural_dm_mg + output.structural_gain_dm_mg;
  }
  return result;
}

Json book_day(Ledger& ledger, unsigned day, const Source& source, const internode::DayResult& sinks) {
  const double opening_reserve = ledger.reserve;
  ledger.reserve = sinks.closing_reserve_ch2o_mg;
  ledger.cumulative_gross += source.gross;
  ledger.cumulative_allocation += sinks.total_allocation_ch2o_mg;
  double structure = 0;
  double booked_ch2o = 0;
  double assigned = 0;
  double requested = 0;
  auto organs = Json::array();
  REQUIRE(ledger.organs.size() == sinks.organs.size());
  for (std::size_t i = 0; i < ledger.organs.size(); ++i) {
    auto& organ = ledger.organs.at(i);
    const auto& after = sinks.organs.at(i);
    CHECK(organ.id == after.id);
    CHECK(organ.rank == after.rank);
    const double opening_structure = organ.structural_dm_mg;
    organ.age_degree_days = after.age_degree_days;
    organ.structural_dm_mg = after.structural_dm_mg;
    near(after.structural_dm_mg - opening_structure, after.structural_gain_dm_mg);
    near(organ.cost_mg_ch2o_per_mg_structural_dm * after.structural_gain_dm_mg, after.allocation_ch2o_mg);
    CHECK(after.structural_dm_mg <= organ.maximum_structural_dm_mg);
    structure += after.structural_dm_mg;
    booked_ch2o += organ.cost_mg_ch2o_per_mg_structural_dm * after.structural_dm_mg;
    assigned += after.allocation_ch2o_mg;
    requested += after.demand_ch2o_mg;
    organs.push_back({{"id", after.id}, {"rank", after.rank}, {"age_degree_days", after.age_degree_days},
                     {"opening_structural_dm_mg", opening_structure},
                     {"closing_potential_dm_mg", after.closing_potential_dm_mg},
                     {"potential_increment_dm_mg", after.potential_increment_dm_mg},
                     {"demand_ch2o_mg", after.demand_ch2o_mg}, {"allocation_ch2o_mg", after.allocation_ch2o_mg},
                     {"structural_gain_dm_mg", after.structural_gain_dm_mg},
                     {"closing_structural_dm_mg", after.structural_dm_mg}});
  }
  near(requested, sinks.total_demand_ch2o_mg);
  near(assigned, sinks.total_allocation_ch2o_mg);
  near(opening_reserve + source.gross, ledger.reserve + assigned);
  near(ledger.cumulative_gross, ledger.reserve + ledger.cumulative_allocation);
  near(booked_ch2o, ledger.cumulative_allocation);
  return {{"day", day}, {"opening_q", source.q}, {"opening_reserve_ch2o_mg", opening_reserve},
          {"gross_co2_umol", source.co2_umol}, {"gross_ch2o_mg", source.gross},
          {"requested_maintenance_ch2o_mg", 0}, {"paid_maintenance_ch2o_mg", 0}, {"unpaid_maintenance_ch2o_mg", 0},
          {"events", Json::array()}, {"structural_export_dm_mg", 0}, {"reserve_export_ch2o_mg", 0},
          {"organs", std::move(organs)}, {"total_demand_ch2o_mg", sinks.total_demand_ch2o_mg},
          {"total_allocation_ch2o_mg", sinks.total_allocation_ch2o_mg}, {"closing_reserve_ch2o_mg", ledger.reserve},
          {"standing_structural_dm_mg", structure}, {"cumulative_gross_ch2o_mg", ledger.cumulative_gross},
          {"cumulative_allocation_ch2o_mg", ledger.cumulative_allocation}};
}

void check_day_factors(const profile::DayInput& day) {
  CHECK(day.deactivate_leaf_ids.empty());
  CHECK(day.maintenance_requested_ch2o_mg == 0);
  REQUIRE(day.intervals.size() == 1);
  CHECK(day.intervals.front().start_hour == 0);
  CHECK(day.intervals.front().end_hour == 1);
  REQUIRE(day.intervals.front().patches.size() == 1);
}

Json run_kernel_controls(const profile::Scenario& scenario, const Json& analytic, bool incremental,
                         bool patch_source, double normalized_gross) {
  const auto& config = scenario.config;
  const double area = scenario.initial.source_leaves.at(0).patches.at(0).active_area_m2;
  const auto step = [&](Ledger& state, const profile::DayInput& day) {
    check_day_factors(day);
    // All admitted CTL openings lie on the q=1 plateau.
    CHECK(state.reserve <= .7 * config.capacity_ch2o_mg);
    Source source{1, normalized_gross, nullptr};
    if (patch_source) {
      const auto& interval = day.intervals.front();
      const auto result = leaf::evaluate_day({interval.patches.front().absorbed_par_umol_photons_m2_s,
                                              area, interval.end_hour - interval.start_hour, source.q,
                                              config.quantum_efficiency_umol_co2_per_umol_photons,
                                              config.convexity, config.saturation_umol_co2_m2_s});
      source.gross = result.gross_ch2o_mg;
      source.co2_umol = result.assimilated_co2_umol;
    }
    const auto sinks = incremental
                           ? internode::advance_day(day.mean_temperature_c, state.reserve, source.gross, state.organs)
                           : headroom_step(state, day, source.gross, analytic.at("closing_potential_dm_mg"));
    return book_day(state, day.day, source, sinks);
  };

  Ledger state{scenario.initial.internodes, scenario.initial.reserve_ch2o_mg};
  std::vector<Ledger> committed{state};
  auto full = Json::array();
  for (const auto& day : scenario.days) {
    full.push_back(step(state, day));
    committed.push_back(state);
  }
  for (std::size_t cut = 0; cut < committed.size(); ++cut) {
    auto resumed = committed.at(cut);
    for (std::size_t i = cut; i < scenario.days.size(); ++i)
      CHECK(step(resumed, scenario.days.at(i)).dump() == full.at(i).dump());
  }
  return full;
}

Json run_native_profile(const profile::Scenario& scenario) {
  const auto horizon = static_cast<unsigned>(scenario.days.size());
  const auto full = profile::run_to(scenario, horizon);
  auto bundle = profile::make_bundle(scenario, full);
  const auto add_hashes = [](Json& run) {
    run["daily_hashes"] = Json::array();
    for (const auto& snapshot : run.at("snapshots"))
      run["daily_hashes"].push_back(cropsim::sim::hash128(snapshot.dump()));
  };
  add_hashes(bundle);
  for (unsigned cut = 0; cut <= horizon; ++cut) {
    auto prefix = profile::make_bundle(scenario, profile::run_to(scenario, cut));
    add_hashes(prefix);
    const auto restored = profile::resume_to(Json::parse(prefix.dump()), horizon);
    auto resumed = profile::make_bundle(scenario, restored);
    add_hashes(resumed);
    CHECK(resumed.dump() == bundle.dump());
  }

  Ledger state{scenario.initial.internodes, scenario.initial.reserve_ch2o_mg};
  auto days = Json::array();
  for (std::size_t i = 0; i < full.days.size(); ++i) {
    const auto& day = full.days.at(i);
    const auto& snapshot = full.snapshots.at(i + 1);
    check_day_factors(scenario.days.at(i));
    CHECK(day.day == scenario.days.at(i).day);
    CHECK(day.opening_reserve_ch2o_mg == state.reserve);
    CHECK(day.remaining_photosynthesis_fraction == 1);
    CHECK(day.deactivate_leaf_ids.empty());
    CHECK(day.deactivated_area_m2 == 0);
    CHECK(day.maintenance_requested_ch2o_mg == 0);
    CHECK(day.maintenance_paid_ch2o_mg == 0);
    CHECK(day.maintenance_unpaid_ch2o_mg == 0);
    CHECK(day.net_input_ch2o_mg == day.gross_ch2o_mg);
    REQUIRE(day.intervals.size() == 1);
    REQUIRE(day.intervals.front().patches.size() == 1);
    const auto& patch = day.intervals.front().patches.front();
    CHECK(patch.leaf_id == scenario.initial.source_leaves.at(0).id);
    CHECK(patch.patch_id == scenario.days.at(i).intervals.front().patches.front().patch_id);
    CHECK(patch.active_area_m2 == scenario.initial.source_leaves.at(0).patches.at(0).active_area_m2);
    CHECK(patch.absorbed_par_umol_photons_m2_s ==
          scenario.days.at(i).intervals.front().patches.front().absorbed_par_umol_photons_m2_s);
    CHECK(patch.leaf.gross_ch2o_mg == day.gross_ch2o_mg);
    const double residual = day.reserve_exhaustion_roundoff_ch2o_mg;
    CHECK(residual >= 0);
    if (residual > 0) {
      const double available = state.reserve + day.net_input_ch2o_mg;
      CHECK(day.total_demand_ch2o_mg > available);
      CHECK(residual <= 8 * std::numeric_limits<double>::epsilon() * available);
      CHECK(day.closing_reserve_ch2o_mg == 0);
    }
    days.push_back(book_day(state, day.day,
                            {day.remaining_photosynthesis_fraction, day.gross_ch2o_mg,
                             patch.leaf.assimilated_co2_umol},
                            {day.organs, day.total_demand_ch2o_mg, day.total_allocation_ch2o_mg,
                             day.closing_reserve_ch2o_mg}));
    CHECK(snapshot.reserve_ch2o_mg == state.reserve);
    near(snapshot.cumulative_gross_ch2o_mg, state.cumulative_gross);
    near(snapshot.cumulative_allocation_ch2o_mg, state.cumulative_allocation);
    REQUIRE(snapshot.internodes.size() == state.organs.size());
    for (std::size_t j = 0; j < state.organs.size(); ++j)
      CHECK(snapshot.internodes.at(j).structural_dm_mg == state.organs.at(j).structural_dm_mg);
  }
  return days;
}

void compare_readout(const Json& actual, const Json& expected) {
  if (expected.is_object()) {
    REQUIRE(actual.is_object());
    REQUIRE(actual.size() == expected.size());
    for (const auto& [key, value] : expected.items()) {
      CAPTURE(key);
      compare_readout(actual.at(key), value);
    }
  } else if (expected.is_array()) {
    REQUIRE(actual.is_array());
    REQUIRE(actual.size() == expected.size());
    for (std::size_t i = 0; i < expected.size(); ++i)
      compare_readout(actual.at(i), expected.at(i));
  } else if (expected.is_number_float() && expected.get<double>() != 0) {
    near(actual.get<double>(), expected.get<double>());
  } else {
    CHECK(actual == expected);
  }
}

void check_endpoint_contrasts(const std::map<std::string, Json>& endpoints, const Json& contrast_fixture) {
  for (const auto& [field, expected] : contrast_fixture.items()) {
    const auto endpoint = [&](const std::string& treatment, const std::string& cell) {
      return endpoints.at("CTL-" + treatment + "-" + cell).at(field).get<double>();
    };
    for (const auto& [treatment, row] : expected.at("within_treatment").items()) {
      CAPTURE(field, treatment);
      const double y00 = endpoint(treatment, "D0S0");
      const double y01 = endpoint(treatment, "D0S1");
      const double y10 = endpoint(treatment, "D1S0");
      const double y11 = endpoint(treatment, "D1S1");
      near(y01 - y00, number(row, "source_at_d0"));
      near(y11 - y10, number(row, "source_at_d1"));
      near(y10 - y00, number(row, "demand_at_s0"));
      near(y11 - y01, number(row, "demand_at_s1"));
      near(y11 - y10 - y01 + y00, number(row, "interaction"));
    }
    for (const auto* treatment : {"SHA", "LOD"}) {
      const auto& contrast = expected.at("between_treatment").at(std::string(treatment) + "_minus_REF");
      for (const auto& [cell, value] : contrast.items()) {
        CAPTURE(field, treatment, cell);
        near(endpoint(treatment, cell) - endpoint("REF", cell), value.get<double>());
      }
    }
  }
}

} // namespace

TEST_CASE("W4 ablation twelve CTL cases agree with exact daily balances and replay", "[w4-ablation]") {
  const auto path = repository / "tests/data/single_plant/w4_ablation/method_control_v1.json";
  std::ifstream input(path);
  REQUIRE(input.is_open());
  const auto fixture = Json::parse(input);
  const auto build = Json::parse(cropsim::foundation::build_info_json());
  const auto input_hash = cropsim::sim::hash128(fixture.dump());
  CAPTURE(build.at("git_hash"), input_hash);
  REQUIRE(fixture.at("format") == "cropsim-w4-ablation-method-control-1");
  REQUIRE(fixture.at("design_commit") == "9c7e4dd02295e67f6b54c5adb188e8d691a37bb7");
  REQUIRE(fixture.at("admission_commit") == "b0dc6bf53ea55a143fe024a99942bacf5030336a");

  const auto& reference = fixture.at("reference_scenario");
  const auto& optics = fixture.at("optical_control");
  const auto& probe = fixture.at("legacy_source_probe");
  const auto& analytic = fixture.at("analytic_reference");
  const auto& treatments = fixture.at("treatments");
  REQUIRE(treatments.size() == 3);
  REQUIRE(treatments.at("REF").at("photon_factor") == 1);
  REQUIRE(treatments.at("SHA").at("photon_factor") == .5);
  REQUIRE(treatments.at("LOD").at("photon_factor") == 1);
  REQUIRE(treatments.at("REF").at("additional_internodes").empty());
  REQUIRE(treatments.at("SHA").at("additional_internodes").empty());
  REQUIRE(treatments.at("LOD").at("additional_internodes").size() == 1);
  const auto& added = treatments.at("LOD").at("additional_internodes").front();
  CHECK(added.at("id") == 3);
  CHECK(added.at("rank") == 2);
  auto common_internode = added;
  common_internode.at("id") = 2;
  common_internode.at("rank") = 1;
  CHECK(reference.at("initial").at("internodes") == Json::array({common_internode}));

  const auto& base_interval = reference.at("days").at(0).at("intervals").at(0);
  const double hours = number(base_interval, "end_hour") - number(base_interval, "start_hour");
  const double reference_flux = number(base_interval.at("patches").at(0), "absorbed_par_umol_photons_m2_s");
  const double area = number(reference.at("initial").at("source_leaves").at(0).at("patches").at(0), "active_area_m2");
  CHECK(reference_flux == 2);
  CHECK(area == number(probe, "prepared_total_leaf_area_m2"));
  CHECK(area == .01);
  CHECK(hours == 1);
  CHECK(optics.at("par_absorptance") == 1);
  CHECK(optics.at("incidence_cosine") == 1);
  CHECK(optics.at("blocker_count") == 0);
  const double gross_reference = number(analytic, "co2_umol") * number(analytic, "co2_mg_per_umol") *
                                 number(analytic, "ch2o_mg_per_co2_mg");
  relative(gross_reference, number(analytic, "ch2o_mg"));

  const auto checkpoint = prepare_legacy_probe(probe);
  std::map<std::string, double> legacy_raw;
  std::map<std::string, profile::Scenario> scenarios;
  for (const auto& [name, treatment] : treatments.items()) {
    CAPTURE(name);
    const double flux = reference_flux * number(treatment, "photon_factor");
    const double e = dose(optics, flux, hours);
    relative(e, number(treatment, "incident_par_mj_m2_day"));
    relative(flux * area * hours * 3600, number(treatment, "absorbed_umol_photons_per_plant_day"));
    const double ground = number(probe, "ground_area_m2");
    const double extinction = number(probe, "light_extinction_coefficient");
    const double rue = number(probe, "assimilation_rue_g_mj");
    const double stress = std::min(number(probe, "water_stress"), number(probe, "nitrogen_stress"));
    const double intercept = -std::expm1(-extinction * area / std::max(.001, ground));
    const double raw = legacy_gross_gdm(checkpoint, probe, e, number(reference.at("days").front(), "mean_temperature_c"));
    relative(raw, e * ground * intercept * rue * stress);
    relative(raw, number(treatment, "legacy_raw_gdm_per_plant_day"));
    const double cold_step = number(reference.at("days").back(), "mean_temperature_c");
    CHECK(legacy_gross_gdm(checkpoint, probe, e, cold_step) == raw);
    legacy_raw.emplace(name, raw);
    scenarios.emplace(name, profile::parse_scenario(treatment_scenario(reference, treatment)));
  }
  REQUIRE(legacy_raw.at("REF") > 0);
  CHECK(legacy_raw.at("LOD") == legacy_raw.at("REF"));
  relative(legacy_raw.at("SHA") / legacy_raw.at("REF"), .5);

  std::set<std::string> remaining;
  for (const auto* treatment : {"REF", "SHA", "LOD"})
    for (const auto* cell : {"D0S0", "D0S1", "D1S0", "D1S1"})
      remaining.emplace(std::string("CTL-") + treatment + "-" + cell);

  std::map<std::string, Json> endpoints;
  for (const auto& cell : fixture.at("cases")) {
    const auto id = cell.at("id").get<std::string>();
    const auto treatment = cell.at("treatment").get<std::string>();
    const auto demand = cell.at("demand").get<std::string>();
    const auto source = cell.at("source").get<std::string>();
    CAPTURE(id, treatment, demand, source);
    REQUIRE(remaining.erase(id) == 1);
    REQUIRE(id == "CTL-" + treatment + "-" + demand + source);
    REQUIRE((demand == "D0" || demand == "D1"));
    REQUIRE((source == "S0" || source == "S1"));
    const auto& scenario = scenarios.at(treatment);
    REQUIRE(scenario.days.size() == 3);
    const double normalized_gross = gross_reference * (legacy_raw.at(treatment) / legacy_raw.at("REF"));
    const auto trajectory = demand == "D1" && source == "S1"
                                ? run_native_profile(scenario)
                                : run_kernel_controls(scenario, analytic, demand == "D1", source == "S1",
                                                      normalized_gross);
    compare_readout(trajectory, cell.at("days"));
    const auto& endpoint = trajectory.back();
    const auto structural = endpoint.at("standing_structural_dm_mg");
    const auto reserve = endpoint.at("closing_reserve_ch2o_mg");
    CAPTURE(structural, reserve);
    endpoints.emplace(id, endpoint);
  }
  REQUIRE(remaining.empty());
  check_endpoint_contrasts(endpoints, fixture.at("endpoint_contrasts"));
}
