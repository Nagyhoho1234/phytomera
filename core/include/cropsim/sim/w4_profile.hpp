#pragma once

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

#include "cropsim/research/a2_008_internode.hpp"
#include "cropsim/research/a2_008_leaf_source.hpp"
#include "cropsim/sim/simulation.hpp"
#include "cropsim/sim/w4_light_geometry.hpp"

namespace cropsim::sim::w4_profile_v1 {

namespace leaf_source = research::a2_008_leaf_source_v1;
namespace internode = research::a2_008_internode_experiment_v1;
namespace optics = w4_light_geometry_v1;

struct ProfileConfig {
  double capacity_ch2o_mg{};
  std::string light_mode;
  std::string maintenance_mode;
  double quantum_efficiency_umol_co2_per_umol_photons{};
  double convexity{};
  double saturation_umol_co2_m2_s{};
  // Runtime binding for the typed step. A geometry scenario supplies the original facets below.
  std::optional<optics::Scene> direct_light_scene{};
};

struct PatchDescriptor {
  std::uint32_t patch_id{};
  double active_area_m2{};
};

struct LeafDescriptor {
  std::uint32_t id{};
  std::vector<PatchDescriptor> patches;
};

struct SourceLeaf : LeafDescriptor {
  bool active = true;
};

struct InitialState {
  unsigned day{};
  double reserve_ch2o_mg{};
  std::vector<LeafDescriptor> source_leaves;
  std::vector<internode::OrganInput> internodes;
};

struct PatchInput {
  std::uint32_t leaf_id{};
  std::uint32_t patch_id{};
  double absorbed_par_umol_photons_m2_s{};
};

struct IntervalInput {
  double start_hour{};
  double end_hour{};
  std::vector<PatchInput> patches;
  std::optional<std::vector<optics::Beam>> beams{};
};

struct DayInput {
  unsigned day{};
  double mean_temperature_c{};
  double maintenance_requested_ch2o_mg{};
  std::vector<std::uint32_t> deactivate_leaf_ids;
  std::vector<IntervalInput> intervals;
};

struct GeometrySceneInput {
  unsigned subdivision_depth{};
  std::vector<optics::LaminaFacet> laminae;
  std::vector<optics::OpaqueFacet> blockers;
};

struct Scenario {
  std::string parameter_context;
  Json provenance = Json::object();
  ProfileConfig config;
  InitialState initial;
  std::vector<DayInput> days;
  std::optional<GeometrySceneInput> light_scene{};
};

struct State {
  unsigned day{};
  double reserve_ch2o_mg{};
  std::vector<SourceLeaf> source_leaves;
  std::vector<internode::OrganInput> internodes;
  double cumulative_gross_ch2o_mg{};
  double cumulative_maintenance_paid_ch2o_mg{};
  double cumulative_maintenance_unpaid_ch2o_mg{};
  double cumulative_allocation_ch2o_mg{};
};

struct PatchResult : PatchInput {
  double active_area_m2{};
  leaf_source::LeafResult leaf{};
};

struct IntervalResult {
  double start_hour{};
  double end_hour{};
  double duration_hours{};
  std::vector<PatchResult> patches;
};

struct DayDiagnostics {
  unsigned day{};
  std::vector<std::uint32_t> deactivate_leaf_ids;
  double deactivated_area_m2{};
  double opening_reserve_ch2o_mg{};
  double capacity_ch2o_mg{};
  double remaining_photosynthesis_fraction{};
  std::vector<IntervalResult> intervals;
  double gross_ch2o_mg{};
  double maintenance_requested_ch2o_mg{};
  double maintenance_paid_ch2o_mg{};
  double maintenance_unpaid_ch2o_mg{};
  double net_input_ch2o_mg{};
  std::vector<internode::OrganResult> organs;
  double total_demand_ch2o_mg{};
  double total_allocation_ch2o_mg{};
  double closing_reserve_ch2o_mg{};
  double reserve_exhaustion_roundoff_ch2o_mg{};
};

struct DayResult {
  State closing_state;
  DayDiagnostics diagnostics;
};

struct RunResult {
  std::vector<State> snapshots;
  std::vector<DayDiagnostics> days;
  std::optional<optics::Scene> light_scene{};
};

State initialize(const Scenario& scenario);
DayResult advance_day(const ProfileConfig& config, const State& opening, const DayInput& forcing);
RunResult run_to(const Scenario& scenario, unsigned target_day);

Scenario parse_scenario(const Json& document);
Json make_bundle(const Scenario& scenario, const RunResult& result);
RunResult resume_to(const Json& bundle, unsigned target_day);

} // namespace cropsim::sim::w4_profile_v1
