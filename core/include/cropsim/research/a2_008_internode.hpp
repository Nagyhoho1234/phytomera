#pragma once

#include <cstdint>
#include <span>
#include <vector>

namespace cropsim::research::a2_008_internode_experiment_v1 {

struct OrganInput {
  std::uint32_t id;
  std::uint32_t rank;
  double age_degree_days;
  double structural_dm_mg;
  double maximum_structural_dm_mg;
  double peak_age_degree_days;
  double end_age_degree_days;
  double cost_mg_ch2o_per_mg_structural_dm;
};

struct OrganResult {
  std::uint32_t id;
  std::uint32_t rank;
  double age_degree_days;
  double opening_potential_dm_mg;
  double closing_potential_dm_mg;
  double potential_increment_dm_mg;
  double eligible_growth_dm_mg;
  double demand_ch2o_mg;
  double allocation_ch2o_mg;
  double structural_gain_dm_mg;
  double structural_dm_mg;
  double length_m;
  double diameter_m;
};

struct DayResult {
  std::vector<OrganResult> organs;
  double total_demand_ch2o_mg;
  double total_allocation_ch2o_mg;
  double closing_reserve_ch2o_mg;
};

// All inputs are caller-owned. Throws std::invalid_argument for invalid inputs or
// std::overflow_error for nonrepresentable computation.
DayResult advance_day(double mean_temperature_c, double opening_reserve_ch2o_mg, double net_input_ch2o_mg,
                      std::span<const OrganInput> organs);

} // namespace cropsim::research::a2_008_internode_experiment_v1
