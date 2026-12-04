// Run-spec runner for profiles yield-wofost-potato and yield-wofost-maize (standalone, no 3D coupling).
#include <filesystem>
#include <stdexcept>

#include <nlohmann/json.hpp>

#include "cropsim/yield/wofost/io.hpp"

namespace cropsim::yield::wofost {
namespace {
using Json = nlohmann::json;

std::string resolve(const std::string& spec_path, const std::string& rel) {
  auto p = std::filesystem::path(std::u8string(rel.begin(), rel.end()));
  if (p.is_relative()) {
    const auto base = std::filesystem::path(std::u8string(spec_path.begin(), spec_path.end())).parent_path();
    p = (base / p).lexically_normal();
  }
  const auto s = p.u8string();
  return std::string(s.begin(), s.end());
}

Json date_json(const std::optional<Date>& d) { return d ? Json(d->iso()) : Json(nullptr); }
}  // namespace

bool is_wofost_profile(const std::string& id) { return id == "yield-wofost-potato" || id == "yield-wofost-maize"; }

SpecRun run_spec(const Json& document, const std::string& spec_path, std::optional<int> max_days) {
  const Json& spec = document.contains("run_spec") ? document.at("run_spec") : document;
  const auto& profile = spec.at("model_profile");
  const std::string pid = profile.at("id").get<std::string>();
  if (!is_wofost_profile(pid)) throw std::invalid_argument("not a WOFOST profile: " + pid);
  if (!spec.contains("yield") || !spec.at("yield").is_object())
    throw std::invalid_argument(pid + " run spec needs a 'yield' object");
  const auto& y = spec.at("yield");
  const auto model = y.value("model", std::string("wofost72"));
  if (model != "wofost72") throw std::invalid_argument("yield.model must be 'wofost72'");
  if (y.value("coupling", std::string("standalone")) != "standalone")
    throw std::invalid_argument("yield.coupling must be 'standalone' (3D coupling is C6b)");
  if (!y.contains("params")) throw std::invalid_argument("yield.params (parameter YAML path) is required");
  if (!spec.contains("daily_field_weather_file")) throw std::invalid_argument("daily_field_weather_file is required");

  auto loaded = load_params(resolve(spec_path, y.at("params").get<std::string>()));
  const std::string want_crop = pid == "yield-wofost-potato" ? "potato" : "maize";
  if (!loaded.crop_kind.empty() && loaded.crop_kind != want_crop)
    throw std::invalid_argument("parameter file is for crop '" + loaded.crop_kind + "' but the profile is " + pid);
  if (y.contains("soil")) {
    const auto soil = load_soil_params(resolve(spec_path, y.at("soil").get<std::string>()));
    if (!soil.has_soil) throw std::invalid_argument("yield.soil file holds no soil keys");
    loaded.soil = soil.soil;
    loaded.has_soil = true;
    for (const auto& pr : soil.provenance) loaded.provenance.push_back(pr);
  }
  if (!loaded.has_soil) throw std::invalid_argument("soil parameters missing: give yield.soil or soil keys in yield.params");
  if (y.contains("overrides"))
    for (const auto& [k, v] : y.at("overrides").items()) {
      std::vector<double> vals;
      if (v.is_array()) vals = v.get<std::vector<double>>();
      else vals.push_back(v.get<double>());
      set_param(loaded, k, vals);
    }

  auto forcing = read_forcing_csv(resolve(spec_path, spec.at("daily_field_weather_file").get<std::string>()));

  RunConfig cfg;
  const auto mode = y.value("mode", std::string("pp"));
  if (mode == "pp") cfg.mode = WaterMode::PP;
  else if (mode == "wlp_fd") cfg.mode = WaterMode::WLP_FD;
  else throw std::invalid_argument("yield.mode must be 'pp' or 'wlp_fd'");
  if (!y.contains("crop_start") || !y.at("crop_start").contains("date"))
    throw std::invalid_argument("yield.crop_start.date is required");
  cfg.start_date = Date::parse(y.at("crop_start").at("date").get<std::string>());
  const auto st = y.at("crop_start").value("type", std::string("emergence"));
  if (st == "sowing") cfg.start_type = StartType::Sowing;
  else if (st == "emergence") cfg.start_type = StartType::Emergence;
  else throw std::invalid_argument("yield.crop_start.type must be 'sowing' or 'emergence'");
  const Json ce = y.contains("crop_end") ? y.at("crop_end") : Json::object();
  const auto et = ce.value("type", std::string("maturity"));
  if (et == "maturity") cfg.end_type = EndType::Maturity;
  else if (et == "harvest") cfg.end_type = EndType::Harvest;
  else if (et == "earliest") cfg.end_type = EndType::Earliest;
  else throw std::invalid_argument("yield.crop_end.type must be maturity, harvest or earliest");
  if (cfg.end_type != EndType::Maturity) {
    if (!ce.contains("date")) throw std::invalid_argument("yield.crop_end.date is required for harvest/earliest");
    cfg.end_date = Date::parse(ce.at("date").get<std::string>());
    if (!(cfg.start_date < cfg.end_date)) throw std::invalid_argument("crop end date must be after the start date");
  }
  cfg.max_duration = ce.value("max_duration", 365);  // numerical safeguard, not biological longevity
  if (cfg.max_duration < 1) throw std::invalid_argument("yield.crop_end.max_duration must be >= 1");
  cfg.site = forcing.site;
  const auto co2_mode = y.value("co2_mode", std::string("off"));
  if (co2_mode == "wofost73_tables") cfg.co2_tables = true;
  else if (co2_mode != "off") throw std::invalid_argument("yield.co2_mode must be 'off' or 'wofost73_tables'");
  cfg.co2_ppm = y.value("co2_ppm", loaded.co2.value_or(forcing.co2_ppm.value_or(360.0)));

  // weather window starting at the crop start date
  std::vector<DailyWeather> rows;
  for (const auto& w : forcing.rows)
    if (!(w.date < cfg.start_date)) rows.push_back(w);
  if (rows.empty() || !(rows.front().date == cfg.start_date))
    throw std::invalid_argument("the weather file does not cover the crop start date " + cfg.start_date.iso());
  const int limit = max_days ? *max_days : y.value("days", 0);
  if (limit > 0 && static_cast<std::size_t>(limit) < rows.size()) rows.resize(static_cast<std::size_t>(limit));

  SpecRun out;
  out.result = run(cfg, loaded.crop, loaded.soil, rows);
  out.csv = frames_to_csv(out.result.frames);
  Json frames = Json::array();
  for (const auto& f : out.result.frames) frames.push_back(frame_to_json(f));
  Json counts = Json::object();
  for (const auto& pr : loaded.provenance) counts[pr.conf] = counts.value(pr.conf, 0) + 1;
  const auto& s = out.result.summary;
  Json summary{{"finish_type", s.finish_type}, {"days", s.days}, {"laimax", s.laimax}, {"twso_kg_ha", s.twso},
               {"tagp_kg_ha", s.tagp}, {"twlv_kg_ha", s.twlv}, {"twst_kg_ha", s.twst}, {"twrt_kg_ha", s.twrt},
               {"harvest_index", s.hi}, {"ctrat_cm", s.ctrat}, {"cevst_cm", s.cevst},
               {"date_sowing", date_json(s.dos)}, {"date_emergence", date_json(s.doe)},
               {"date_anthesis", date_json(s.doa)}, {"date_maturity", date_json(s.dom)},
               {"date_harvest", date_json(s.doh)}, {"wbal_root_zone_cm", s.wbal_root}, {"wbal_profile_cm", s.wbal_total}};
  out.bundle = Json{{"format", "cropsim-yield-run-1"},
                    {"model_profile", profile},
                    {"model", "wofost72"},
                    {"mode", mode},
                    {"params_id", loaded.id},
                    {"parameter_provenance_counts", counts},
                    {"units", Json{{"mass", "kg ha-1"}, {"lai", "m2 m-2"}, {"water", "cm (PCSE units)"}, {"TRA", "cm d-1"},
                                   {"GASS_MRES", "kg CH2O ha-1 d-1"}}},
                    {"forcing_meta", forcing.meta},
                    {"summary", summary},
                    {"yield", frames},
                    {"closing_frame", frames.empty() ? Json::object() : frames.back()}};
  return out;
}

}  // namespace cropsim::yield::wofost
