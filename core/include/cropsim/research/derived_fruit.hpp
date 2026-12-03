#pragma once

#include <array>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace cropsim::research::derived_fruit {

inline constexpr std::string_view contract_id = "derived-fruit/1";

struct Inventory {
  double sucrose_umol{};
  double hexose_umol{};
  double repeat_umol{};
  double water_g{};
};

struct Parameters {
  double hydrolysis_per_min{};
  double maintenance_umol_per_min{};
  double construction_umol_per_min{};
  double growth_oxidation_per_repeat{};
};

struct ForcingValues {
  double accepted_sucrose_umol_per_min{};
  double phloem_solvent_g_per_min{};
  double xylem_solvent_g_per_min{};
  double evaporation_g_per_min{};
  double temperature_c{};
};

struct ForcingSegment {
  double end_min{};
  ForcingValues forcing;
};

struct Request {
  Inventory opening;
  Parameters parameters;
  std::vector<ForcingSegment> forcing;
  std::vector<double> sample_minutes;
};

struct RateRecord {
  ForcingValues forcing;
  double hydrolysis_umol_per_min{};
  double repeat_construction_umol_per_min{};
  double maintenance_oxidation_umol_per_min{};
  double growth_oxidation_umol_per_min{};
  double oxygen_in_umol_per_min{};
  double carbon_dioxide_out_umol_per_min{};
  double unmet_maintenance_umol_per_min{};
  double unmet_construction_umol_per_min{};
  double unmet_growth_oxidation_umol_per_min{};
};

struct Cumulative {
  double accepted_sucrose_umol{};
  double phloem_solvent_g{};
  double xylem_solvent_g{};
  double evaporation_g{};
  double hydrolysis_umol{};
  double repeat_construction_umol{};
  double maintenance_oxidation_umol{};
  double growth_oxidation_umol{};
  double oxygen_in_umol{};
  double carbon_dioxide_out_umol{};
  double unmet_maintenance_umol{};
  double unmet_construction_umol{};
  double unmet_growth_oxidation_umol{};
};

struct Checkpoint {
  double time_min{};
  Inventory inventory;
  double dry_mass_g{};
  double fresh_mass_g{};
  double carbon_umol{};
  Cumulative cumulative;
};

// Marker declaration order is also presentation order within each row.
enum class Marker {
  opening,
  sample,
  forcing_knot,
  hexose_zero_contact,
  hexose_release,
  horizon,
  water_depleted,
};

struct Row {
  Checkpoint checkpoint;
  std::vector<Marker> markers;
  std::optional<RateRecord> rates_left;
  std::optional<RateRecord> rates_right;
};

struct EventEvidence {
  double time_min{};
  std::vector<Marker> markers;
  std::array<std::string, 2> bracket_min;
  std::optional<std::string> exact_time_min;
};

enum class Status { completed, water_depleted };

struct Result {
  Status status{};
  std::vector<Row> rows;
  std::vector<EventEvidence> event_evidence;
};

class InvalidRequest final : public std::invalid_argument {
public:
  using std::invalid_argument::invalid_argument;
};

class NumericalFailure final : public std::runtime_error {
public:
  NumericalFailure(std::string message, std::string channel,
                   std::array<std::string, 2> bracket_min, Checkpoint checkpoint);

  std::string channel;
  std::array<std::string, 2> bracket_min;
  Checkpoint checkpoint;
};

// Check the complete typed request before any advancement.
void validate_request(const Request& request);

// Advance independently of sample_minutes and emit the committed trace in exact time order.
Result simulate(const Request& request);

} // namespace cropsim::research::derived_fruit
