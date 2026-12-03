#pragma once

#include <array>
#include <cstdint>
#include <optional>
#include <span>
#include <string>
#include <vector>

#include "cropsim/research/a2_008_leaf_source.hpp"
#include "cropsim/sim/w4_light_geometry.hpp"

namespace cropsim::sim::w4_plant_v1 {

namespace optics = w4_light_geometry_v1;
namespace leaf_source = research::a2_008_leaf_source_v1;

enum class OrganKind { root, internode, cotyledon, leaf, truss_support, fruit };
enum class LightMode { geometry_resolved_direct, prescribed_absorbed };
enum class EventKind { prune_leaf, thin_fruit, harvest_ripe_fruit, natural_shedding, birth, fruit_set, ripe };

struct GrowthCurve {
  double maximum_structural_dm_mg{};
  double peak_age_degree_days{};
  double end_age_degree_days{};
};

struct OrganRecord {
  std::uint32_t id{};
  std::uint32_t parent_id{};
  // Axis 0 is main. A first-order axis is keyed by its main attachment rank (1, 2 or 7).
  std::uint32_t axis_id{};
  std::uint32_t rank{};
  std::uint32_t slot{};
  OrganKind kind{};
  unsigned birth_day{};
  double age_degree_days{};
  double structural_dm_mg{};
  std::optional<GrowthCurve> curve{};
  bool attached = true;
  bool ripe = false;
  std::optional<unsigned> removal_day{};
  double exported_structural_dm_mg{};
};

struct AxisCursor {
  std::uint32_t axis_id{};
  std::uint32_t attachment_id{};
  std::uint32_t largest_rank{};
};

struct TrussCursor {
  std::uint32_t truss_id{};
  std::uint32_t issued_fruit_slots{};
};

struct StructuralMass {
  double root_dm_mg{};
  double stem_dm_mg{};
  double leaf_dm_mg{};
  double truss_support_dm_mg{};
  double fruit_dm_mg{};
};

struct ExportMass {
  StructuralMass structure;
  double reserve_ch2o_mg{};
};

struct Ledger {
  double gross_ch2o_mg{};
  double maintenance_paid_ch2o_mg{};
  double maintenance_unpaid_ch2o_mg{};
  double allocation_ch2o_mg{};
  StructuralMass structural_gain;
  ExportMass harvest;
  ExportMass management;
  ExportMass shedding;
};

struct ProfileConfig {
  LightMode light_mode = LightMode::geometry_resolved_direct;
  unsigned subdivision_depth = 1;
  double par_absorptance = 1.0;
};

struct InitialState {
  double reserve_ch2o_mg{};
  std::array<double, 5> relative_growth_rates_per_day{};
};

struct EventInput {
  EventKind kind{};
  std::uint32_t organ_id{};
};

struct PatchInput {
  std::uint32_t leaf_id{};
  std::uint32_t patch_id{};
  std::uint32_t facet_id{};
  std::uint32_t child_path{};
  double active_area_m2{};
  double absorbed_par_umol_photons_m2_s{};
};

struct IntervalInput {
  double start_hour{};
  double end_hour{};
  std::vector<optics::Beam> beams;
  std::vector<PatchInput> patches;
};

struct DayInput {
  unsigned day{};
  double mean_temperature_c{};
  std::vector<EventInput> events;
  std::vector<IntervalInput> intervals;
};

struct Scenario {
  std::string parameter_set = "twiggy35-inventory-v1";
  ProfileConfig config;
  InitialState initial;
  std::vector<DayInput> days;
  Json provenance = Json::object();
};

struct State {
  unsigned day{};
  double plant_age_degree_days{};
  double reserve_ch2o_mg{};
  std::vector<OrganRecord> organs;
  std::vector<AxisCursor> axes;
  std::vector<TrussCursor> trusses;
  std::array<double, 5> relative_growth_rates_per_day{};
  Ledger cumulative;
};

struct OrganGrowth {
  std::uint32_t organ_id{};
  double opening_potential_dm_mg{};
  double closing_potential_dm_mg{};
  double eligible_gain_dm_mg{};
  double demand_ch2o_mg{};
  double allocation_ch2o_mg{};
  double structural_gain_dm_mg{};
};

struct EventResult : EventInput {
  double exported_structural_dm_mg{};
  double exported_reserve_ch2o_mg{};
};

struct PatchResult : PatchInput {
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
  double thermal_increment_degree_days{};
  double opening_reserve_ch2o_mg{};
  double post_management_reserve_ch2o_mg{};
  double capacity_ch2o_mg{};
  double remaining_photosynthesis_fraction{};
  double opening_lamina_area_m2{};
  double hit_resolution_m{};
  std::vector<optics::Patch> opening_patches;
  std::vector<IntervalResult> intervals;
  std::vector<EventResult> events;
  std::vector<OrganGrowth> growth;
  double gross_ch2o_mg{};
  double maintenance_requested_ch2o_mg{};
  double maintenance_paid_ch2o_mg{};
  double maintenance_unpaid_ch2o_mg{};
  double net_input_ch2o_mg{};
  double total_demand_ch2o_mg{};
  double total_allocation_ch2o_mg{};
  double pre_shedding_reserve_ch2o_mg{};
  double reserve_exhaustion_roundoff_ch2o_mg{};
  double closing_reserve_ch2o_mg{};
  double relative_growth_rate_per_day{};
  Ledger ledger;
};

struct DayResult {
  State closing_state;
  DayDiagnostics diagnostics;
};

struct RunResult {
  std::vector<State> snapshots;
  std::vector<DayDiagnostics> days;
};

// Pure arithmetic seams for independent controls, using the same functions as the day transaction.
unsigned main_rank_target(double plant_age_degree_days);
unsigned branch_rank_target(double plant_age_degree_days);
double maintenance_request(std::span<const OrganRecord> organs, double mean_temperature_c,
                           const std::array<double, 5>& relative_growth_rates_per_day);
double intrinsic_lamina_area_m2(const OrganRecord& organ);

Scenario parse_scenario(const Json& document);
State initialize(const Scenario& scenario);
DayResult advance_day(const ProfileConfig& config, const State& opening, const DayInput& forcing);
RunResult run_to(const Scenario& scenario, unsigned target_day);
Json make_bundle(const Scenario& scenario, const RunResult& result);
RunResult resume_to(const Json& bundle, unsigned target_day);

} // namespace cropsim::sim::w4_plant_v1
