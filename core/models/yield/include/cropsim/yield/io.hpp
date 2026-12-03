// Forcing reader, parameter loader and simulation runner for the Vanthoor yield model.
#pragma once

#include <map>
#include <optional>
#include <string>
#include <vector>

#include <nlohmann/json_fwd.hpp>

#include "cropsim/yield/vanthoor.hpp"

namespace cropsim::yield {

// ---- hourly forcing CSV v1 [D, YIELD_MODEL_Y_CHOICE.md section 6] ----------------------------------------
// Optional header lines "# key: value" (site, source, licence, sha256, transmission, tz, cycle).
// Columns: datetime_local ; t_canopy_degC | t_air_degC ; par_above_canopy_umol_m2_s |
//          par_canopy_absorbed_umol_m2_s | global_rad_out_w_m2 (needs "# transmission:") ; co2_ppm ; rh_pct (opt.)
// Row i is the value held over [t_i, t_{i+1}); the last row is held for the previous interval length.
struct ForcingSeries {
  std::vector<double> t_s;           // seconds since first row, strictly increasing
  std::vector<HourlyForcing> v;
  double span_s = 0;                 // total covered duration
  bool cycle = false;                // wrap time modulo span_s (periodic day, synthetic scenarios)
  std::map<std::string, std::string> meta;
  // forcing at model time t (s since start) and the next time (s) at which it changes
  const HourlyForcing& at(double t, double* next_boundary = nullptr) const;
};

// Throws std::invalid_argument with a precise message (missing column, non-monotone time, NaN...).
ForcingSeries read_forcing_csv(const std::string& path);
ForcingSeries parse_forcing_csv(const std::string& text, const std::string& label);

// Daily fallback [D]: sine T path between tmin and tmax (min at 04:00... max at 14:00 solar), half-sine PAR over
// day_length_h from the daily global radiation (MJ m-2 d-1), constant CO2.  Returns 1 day per input row.
struct DailyRow { double tmin, tmax, rad_mj_m2_d, co2_ppm; };
ForcingSeries disaggregate_daily(const std::vector<DailyRow>& rows, double day_length_h, double transmission);

// ---- parameters ----------------------------------------------------------------------------------------------
struct ParamProvenance { std::string name, unit, conf, src; std::string page, note; double value = 0; };
struct LoadedParams {
  VanthoorParams p;
  std::vector<ParamProvenance> provenance;
  std::string id;  // e.g. vanthoor2011
};
// Rejects any value without conf and src, unknown or missing keys, n_dev != 50.
LoadedParams load_params(const std::string& yaml_path);
// Sensitivity / scenario override of one parameter by name (run-spec yield.overrides); throws on unknown names.
void set_param(VanthoorParams& p, const std::string& name, double value);
LoadedParams parse_params(const std::string& yaml_text, const std::string& label);

// ---- run ------------------------------------------------------------------------------------------------------
struct InitialState {
  double lai0 = 0.1, c_leaf = 3.8e3, c_stem = 2.5e3, c_buf = 0.0, t_can_sum = -550.0;
  std::optional<double> t_can24;  // default [D]: 24 h mean of the first 24 h of forcing
  double n_fruit1 = 0.0;          // [D] initial N_Fruit{1} = 0
};
struct RunOptions {
  int days = 0;                   // number of 24 h days to simulate (0: whole forcing, non-cycling)
  double n_plants = 0;            // 0 -> params default
  double lai_max = 0;             // 0 -> params default
  double dt_s = 0;                // 0 -> params.dt_s
  std::optional<bool> smooth;
  InitialState init;
  bool use_lai0 = false;          // true: derive c_leaf from lai0/SLA
  std::map<std::string, double> overrides;  // named parameter overrides (sensitivity runs), applied first
};
struct RunResult {
  std::vector<DailyYieldFrame> frames;
  VanthoorState closing;
  double n_plants = 0, lai_max = 0, dt_s = 0;
  bool smooth = true;
};
RunResult run(const VanthoorParams& p, const ForcingSeries& forcing, const RunOptions& opt);

nlohmann::json frame_to_json(const DailyYieldFrame& f);
std::string frames_to_csv(const std::vector<DailyYieldFrame>& frames);

}  // namespace cropsim::yield
