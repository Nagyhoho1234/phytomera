#pragma once

namespace cropsim::research::a2_008_leaf_source_v1 {

struct LeafInput {
  double absorbed_par_umol_photons_m2_s;
  double active_area_m2;
  double photoperiod_hours;
  double remaining_photosynthesis_fraction;
  double quantum_efficiency_umol_co2_per_umol_photons;
  double convexity;
  double saturation_umol_co2_m2_s;
};

struct LeafResult {
  double potential_umol_co2_m2_s;
  double adjusted_umol_co2_m2_s;
  double assimilated_co2_umol;
  double assimilated_co2_mg;
  double gross_ch2o_mg;
};

// Throws std::invalid_argument for invalid input or std::overflow_error for a
// nonrepresentable computation.
LeafResult evaluate_day(const LeafInput& input);

} // namespace cropsim::research::a2_008_leaf_source_v1
