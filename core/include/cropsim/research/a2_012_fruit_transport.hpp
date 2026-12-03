#pragma once

#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include <nlohmann/json_fwd.hpp>

namespace cropsim::research::a2_012_fruit_transport_v1 {

inline constexpr std::string_view experiment_id = "a2-012/conditional-fruit-transport/1";
enum class Forcing { synthetic_piecewise_constant, s2_sine21, s2_sine25 };

struct Climate {
  double temperature_c;
  double sap_sucrose_mass_fraction;
  double xylem_potential_mpa;
  double ambient_relative_humidity;
  double saturation_vapour_pressure_pa;
};

struct Tissue {
  double prescribed_fresh_mass_g;
  double skin_area_cm2;
  double fruit_turgor_mpa;
  double fruit_osmotic_mpa;
  double phloem_osmotic_mpa;
  double receiving_sucrose_mass_fraction;
  double maintenance_umol_c_per_min;
  double growth_umol_c_per_min;
  double respiratory_water_g_per_min;
};

struct ExchangeInputs {
  Climate climate;
  Tissue tissue;
};

struct Parameters {
  // Select exactly the published plateau coefficient or the synthetic inactive control.
  double active_b = .9799;
};

struct Transfers {
  double xylem_water_g = 0;
  double phloem_water_g = 0;
  double evaporated_water_g = 0;
  double respiratory_water_g = 0;
  double uncorrected_advection_sucrose_g = 0;
  double raw_advection_sucrose_g = 0;
  double accepted_advection_sucrose_g = 0;
  double rejected_advection_sucrose_g = 0;
  double diffused_sucrose_g = 0;
  double active_sucrose_equivalent_umol = 0;
  double active_glucose_umol = 0;
  double active_fructose_umol = 0;
  double imported_carbon_umol_c = 0;
  double maintenance_carbon_umol_c = 0;
  double growth_carbon_umol_c = 0;
};

// Transfer magnitudes are positive in each named direction. In Exchange they are per minute.
struct Exchange {
  Transfers per_minute;
  double phloem_hydrostatic_mpa;
  double reflection;
  double reflection_complement;
  bool xylem_open;
  bool phloem_open;
  bool diffusion_open;
  bool advection_capped;
  bool active_enabled;
};

struct Inventory {
  double water_g;
  double retained_carbohydrate_origin_carbon_umol_c;
};

struct Knot {
  double minute;
  double value;
};

struct Series {
  std::string unit;
  std::string provenance;
  std::vector<Knot> knots;
};

struct SyntheticClimateSeries {
  Series temperature_c;
  Series sap_sucrose_mass_fraction;
  Series xylem_potential_mpa;
  Series ambient_relative_humidity;
  Series saturation_vapour_pressure_pa;
};

struct TissueSeries {
  Series prescribed_fresh_mass_g;
  Series skin_area_cm2;
  Series fruit_turgor_mpa;
  Series fruit_osmotic_mpa;
  Series phloem_osmotic_mpa;
  Series receiving_sucrose_mass_fraction;
  Series maintenance_umol_c_per_min;
  Series growth_umol_c_per_min;
  Series respiratory_water_g_per_min;
};

struct Controls {
  double max_step_min = 1;
  double absolute_tolerance = 1e-10;
  double relative_tolerance = 1e-8;
};

struct Request {
  Forcing forcing = Forcing::synthetic_piecewise_constant;
  int start_minute = 0;
  int end_minute = 0;
  Inventory opening{};
  std::string opening_provenance;
  Parameters parameters;
  Controls controls;
  std::optional<SyntheticClimateSeries> synthetic_climate;
  TissueSeries tissue;
};

struct Record {
  int minute;
  ExchangeInputs inputs;
  Exchange exchange;
  double activity_hours;
  double degree_days;
  Inventory inventory;
  Transfers cumulative;
  Inventory residual;
};

struct Balance {
  int start_minute;
  int end_minute;
  Inventory opening;
  Inventory closing;
  Transfers transfers;
  Inventory residual;
};

struct Result {
  std::vector<Record> records;
  std::vector<Balance> daily_and_partial_balances;
  Balance whole_window;
};

Exchange evaluateFruitExchange(const ExchangeInputs& inputs, double activity_hours,
                               const Parameters& parameters = {});
Climate evaluateNamedClimate(Forcing forcing, double minute);
Result integrateConditionalFruit(const Request& request);

// Parse a strict UTF-8 input document, run the experiment and encode its ledger.
Request parseRequest(std::string_view utf8_json);
nlohmann::json encodeResult(const Request& request, const Result& result, std::string_view input_sha256);

} // namespace cropsim::research::a2_012_fruit_transport_v1
