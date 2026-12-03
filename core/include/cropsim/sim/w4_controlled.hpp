#pragma once

#include <span>
#include <string>
#include <vector>

#include "cropsim/sim/w4_plant.hpp"

namespace cropsim::sim::w4_controlled_v1 {

namespace plant = w4_plant_v1;

enum class DemandRule { absolute_headroom, daily_increment };
enum class SourceRule { linear_beer_quantum_slope, patch_leaf_response };

struct Operators {
  DemandRule demand;
  SourceRule source;
};

struct BeerDiagnostics {
  double incident_par_mj_m2{};
  double beer_intercepted_par_mj_per_plant{};
  double beer_model_gross_ch2o_mg{};
};

struct SourceDiagnostics : BeerDiagnostics {
  double leaf_model_gross_ch2o_mg{};
  double beer_opening_lamina_area_m2{};
};

struct DayResult {
  plant::DayResult plant;
  SourceDiagnostics source;
};

struct RunResult {
  plant::RunResult plant;
  std::vector<SourceDiagnostics> source_days;
};

// A parsed canonical case retains the original JSON numeric representations for identity.
class Scenario {
public:
  const plant::Scenario& plant_scenario() const { return plant_; }
  Operators operators() const { return operators_; }
  const std::string& case_id() const { return case_id_; }
  const std::string& case_sha256() const { return case_sha256_; }
  const Json& document() const { return document_; }

private:
  friend Scenario parse_scenario(const Json& document);
  Scenario(plant::Scenario base, Operators operators, std::string case_id,
           std::string case_sha256, Json document);

  plant::Scenario plant_;
  Operators operators_;
  std::string case_id_;
  std::string case_sha256_;
  Json document_;
};

// The incident dose at the horizontal ground boundary is in mol photons/m2 for the day.
BeerDiagnostics evaluate_beer_source(double incident_par_mol_m2, double opening_lamina_area_m2);

// Synthetic controls may supply one independent integrated incident dose (mol photons/m2)
// for each prescribed-absorbed interval, in forcing order. Geometry mode derives dose from beams.
DayResult advance_day(const plant::ProfileConfig& config, const plant::State& opening,
                      const plant::DayInput& forcing, Operators operators,
                      std::span<const double> prescribed_incident_par_mol_m2 = {});

Scenario parse_scenario(const Json& document);
RunResult run_to(const Scenario& scenario, unsigned target_day);
Json make_bundle(const Scenario& scenario, const RunResult& result);
RunResult resume_to(const Json& bundle, unsigned target_day);

} // namespace cropsim::sim::w4_controlled_v1
