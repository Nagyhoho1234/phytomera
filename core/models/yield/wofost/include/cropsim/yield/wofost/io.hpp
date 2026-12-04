// Parameter YAML loader (with provenance), daily forcing CSV, PCSE reference-case reader and run-spec runner.
#pragma once

#include <map>
#include <optional>
#include <string>
#include <vector>

#include <nlohmann/json.hpp>

#include "cropsim/yield/wofost/engine.hpp"

namespace cropsim::yield::wofost {

// ---- parameters -------------------------------------------------------------------------------------------------
struct ParamProvenance {
  std::string name, unit, conf, src, sha256, page, note;
};
struct LoadedParams {
  WofostCropParams crop;
  WofostSoilParams soil;
  bool has_soil = false;       // soil keys present in the file
  std::optional<double> co2;   // CO2 key if present
  std::vector<ParamProvenance> provenance;
  std::string id;              // e.g. potato_701
  std::string crop_kind;       // potato | maize | sunflower | ...
};
// Format cropsim-wofost72-params-1: every value {v, unit, conf, src, ...}; conf in M, M-sw, E, D, ?, C.
// Rejects values without conf and src, M without page, M-sw without a repo@commit:path#key src and sha256,
// unknown keys and missing required keys.
LoadedParams load_params(const std::string& yaml_path);
LoadedParams parse_params(const std::string& yaml_text, const std::string& label, bool require_crop = true);
// Soil-only file (same format, crop keys not required): used for yield.soil.
LoadedParams load_soil_params(const std::string& yaml_path);
// Run-spec override of one named parameter or soil key (scalar or whole table); throws on unknown names.
void set_param(LoadedParams& p, const std::string& name, const std::vector<double>& value);

// Shared by the YAML loader and the PCSE-case reader: apply one named WOFOST key (scalar or flat table).
// Returns false for keys that are intentionally ignored (documentation keys); throws on unknown ones.
bool apply_key(LoadedParams& p, const std::string& name, const std::vector<double>& value);
std::vector<std::string> required_crop_keys();

// ---- forcing ----------------------------------------------------------------------------------------------------
// Daily field forcing CSV v1 [D, YIELD_MODEL_Y_POTATO_MAIZE.md section 6]: header lines "# key: value" (site, lat,
// lon, elev, source, licence, sha256), then columns
//   date, tmin_degC, tmax_degC, irrad_MJ_m2_d, vap_hPa, wind2m_m_s, rain_mm [, e0_mm, es0_mm, et0_mm] [, co2_ppm]
// Rows must be consecutive days.  Missing e0/es0/et0 are computed with the Penman routine.
struct ForcingFile {
  Site site;
  std::vector<DailyWeather> rows;  // PCSE units (J m-2, cm)
  std::map<std::string, std::string> meta;
  std::optional<double> co2_ppm;
};
ForcingFile read_forcing_csv(const std::string& path);
ForcingFile parse_forcing_csv(const std::string& text, const std::string& label);

// ---- PCSE reference cases (tests/test_data/wofost72/*.yaml) ----------------------------------------------------
struct PcseCase {
  std::string path, crop_name;
  LoadedParams params;
  RunConfig cfg;
  std::vector<DailyWeather> weather;
  struct Row { Date date; std::map<std::string, double> v; };
  std::vector<Row> expected;
  std::map<std::string, double> precision;
};
PcseCase load_pcse_case(const std::string& yaml_path);

// ---- output -----------------------------------------------------------------------------------------------------
std::string frames_to_csv(const std::vector<DailyFrame>& frames);
nlohmann::json frame_to_json(const DailyFrame& f);
// Value of a PCSE output variable name (DVS, LAI, TAGP, ..., W, WLOW, EVS) in a frame; nullopt if unknown.
std::optional<double> frame_value(const DailyFrame& f, const std::string& pcse_name);

// ---- run spec ---------------------------------------------------------------------------------------------------
// Runs a run spec with profile yield-wofost-potato | yield-wofost-maize.  `spec` is the whole document or its
// run_spec member; relative paths resolve against `spec_path`.  Returns the cropsim-yield-run-1 bundle and the CSV.
struct SpecRun {
  nlohmann::json bundle;
  std::string csv;
  RunResult result;
};
bool is_wofost_profile(const std::string& profile_id);
// C6b: yield-wofost-potato-architecture | yield-wofost-maize-architecture (WOFOST coupled to the v2 architecture).
bool is_wofost_architecture_profile(const std::string& profile_id);
std::string wofost_profile_crop(const std::string& profile_id);  // "potato" | "maize"; throws on other ids
// Everything a WOFOST run needs, read from a run spec (shared by the standalone runner and the C6b coupler).
struct PreparedRun {
  std::string profile_id, mode;
  LoadedParams loaded;
  ForcingFile forcing;
  RunConfig cfg;
  std::vector<DailyWeather> rows;  // weather window starting on cfg.start_date
};
PreparedRun prepare_run(const nlohmann::json& spec, const std::string& spec_path, std::optional<int> max_days,
                        bool architecture);
SpecRun run_spec(const nlohmann::json& spec, const std::string& spec_path, std::optional<int> max_days = std::nullopt);

}  // namespace cropsim::yield::wofost
