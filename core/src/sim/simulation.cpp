#include <algorithm>
#include <cmath>
#include <set>

#include "cropsim/foundation/build_info.hpp"
#include "cropsim/coupling/field_yield_coupler.hpp"
#include "cropsim/coupling/yield_coupler.hpp"

#include "simulation_detail.hpp"

namespace cropsim::sim {
using detail::invalid;
using detail::number;
using detail::pi;
using detail::text;

const Json& Simulation::parameter_block() const {
  const auto& phenology = template_.at("phenology");
  const auto simulation = phenology.find("simulation");
  static const Json empty;
  return simulation == phenology.end() ? empty : *simulation;
}

std::string Simulation::effective_leaf_clock() const {
  return text(parameter_block(), "leaf_clock",
              crop_ == "tomato"  ? "tomato_log_rate"
              : crop_ == "maize" ? "maize_apsim_bilinear"
                                 : "potato_linear_base0");
}

bool Simulation::leaf_initiation_active() const {
  // v2.2 (tomato S only): the record is absent for every other crop, and F/B never carry carbon.
  const auto& block = parameter_block();
  if (!carbon_enabled_ || model_version_ < 2 || !block.contains("leaf_initiation_from_emergence")) return false;
  const auto& record = block["leaf_initiation_from_emergence"];
  const double value = record.is_object() ? number(record, "v", 0) : (record.is_number() ? record.get<double>() : 0.);
  return crop_ == "tomato" && value > 0;
}

void Simulation::validate_parameter_value(std::string_view key, double v) {
  if (!std::isfinite(v)) invalid("simulation parameter must be finite: " + std::string(key));
  static const std::set<std::string_view> positive{"internode_length_m",
                                                   "stem_radius_m",
                                                   "leaf_length_m",
                                                   "leaf_width_m",
                                                   "leaf_expansion_days",
                                                   "leaf_senescence_days",
                                                   "root_depth_m",
                                                   "root_spread_m",
                                                   "root_growth_days",
                                                   "fruit_growth_days",
                                                   "fruit_radius_m",
                                                   "fruit_mass_g",
                                                   "leaf_phyllochron",
                                                   "leaf_mass_per_area_dm_g_m2",
                                                   "structural_fresh_density_g_m3"};
  if (positive.contains(key) && v <= 0) invalid("simulation parameter must be positive: " + std::string(key));
  if (key.ends_with("dry_matter_fraction") && (v <= 0 || v > 1))
    invalid("dry matter fraction must be in(0,1]: " + std::string(key));
  if ((key == "kernel_count" && (v < 0 || v > 10000)) || (key == "tuber_count" && (v < 0 || v > 1000)) ||
      (key == "fruit_per_truss" && (v < 1 || v > 1000)) || (key == "max_leaf_count" && (v < 1 || v > 1000)))
    invalid("organ count outside supported bounds: " + std::string(key));
  if (key == "lifecycle_base_temp" && v >= 20) invalid("lifecycle thermal base must be below20C");
}

double Simulation::resolve_parameter(std::string_view key, double fallback, ParameterUpdates& updates) {
  auto cached = parameters_.values.find(key);
  if (cached != parameters_.values.end()) return cached->second;
  const auto pending = updates.values.find(key);
  if (pending != updates.values.end()) return pending->second;
  const auto& block = parameter_block();
  std::string name(key);
  if (block.contains(name) && block[name].contains("v") && !block[name]["v"].is_number() &&
      !block[name]["v"].is_null())
    invalid("simulation parameter must be numeric: " + name);
  double v = number(block, name, fallback);
  if (!std::isfinite(v)) invalid("simulation parameter must be finite: " + name);
  if (key.ends_with("_m") && block.contains(name) && block[name].contains("unit"))
    v *= unit_scale(block[name]["unit"].get<std::string>());
  validate_parameter_value(key, v);
  updates.records[name] =
      block.contains(name)
          ? block[name]
          : Json{{"v", v},
                 {"conf", "E"},
                 {"note", "backend geometric/physiological approximation; not a calibrated prediction"}};
  if (block.contains(name) && block[name].contains("v") && block[name]["v"].is_null())
    updates.records[name] = {{"v", v},
                             {"conf", "E"},
                             {"note",
                              "explicit backend fallback for unavailable parameter; original unknown record "
                              "retained in template"}};
  updates.records[name]["used_si_value"] = v;
  updates.values.emplace(name, v);
  return v;
}
std::string_view Simulation::group_variant(std::string_view group) const {
  auto it = group_variants_.find(group);
  return it == group_variants_.end() ? std::string_view(variant_) : std::string_view(it->second);
}
Simulation::Simulation(Json spec, Json resolved) : spec_(std::move(spec)) {
  if (!spec_.is_object()) invalid("run spec must be an object");
  const bool versioned = spec_.contains("run_spec_version");
  if (versioned) {
    prepare_versioned_run_spec(spec_);
    versioned_management_ = spec_.at("run_spec_version") == 2;
    model_version_ = spec_.at("model_profile").at("version").get<int>();
  } else {
    const std::set<std::string> allowed{
        "template", "template_path", "seed",      "variant",      "variants",
        "scenario", "paramset",      "overrides", "environment",  "management",
        "max_days", "days",          "clock",     "fractal_mode", "memory_budget_bytes"};
    for (auto it = spec_.begin(); it != spec_.end(); ++it)
      if (!allowed.count(it.key())) invalid("unknown run option: " + it.key());
  }
  std::string path = spec_.value("template", spec_.value("template_path", std::string{}));
  if (path.empty()) invalid("run spec requires template path");
  const bool embedded = !resolved.is_null();
  template_ = embedded ? std::move(resolved)
                       : versioned ? read_run_document_v1(path, "/template") : read_document(path);
  if (!embedded) {
    // Model version 2: crop-specific records of `phenology.simulation_v2` replace their version 1 counterparts
    // (corrected parameters and new process records). They apply before the parameter set, scenario options and
    // run-spec overrides so that explicit user choices still win. Version 1 never reads this block.
    if (model_version_ >= 2 && template_.contains("phenology") && template_["phenology"].contains("simulation_v2"))
      for (const auto& [key, record] : template_["phenology"]["simulation_v2"].items())
        template_["phenology"]["simulation"][key] = record;
    // Version 1 runs and bundles must keep their original template hash and embedded template: drop the unused block.
    if (model_version_ < 2 && template_.contains("phenology")) template_["phenology"].erase("simulation_v2");
    if (!spec_.contains("paramset") || spec_["paramset"].get<std::string>().empty())
      spec_["paramset"] =
          text(template_["phenology"].value("simulation", Json::object()), "default_paramset", "");
    if (spec_.contains("paramset") && !spec_["paramset"].get<std::string>().empty()) {
      auto selected = spec_["paramset"].get<std::string>();
      auto template_dir = std::filesystem::path(std::u8string(path.begin(), path.end())).parent_path();
      auto p = std::filesystem::path(std::u8string(selected.begin(), selected.end()));
      if (p.has_extension() || selected.find_first_of("/\\") != std::string::npos) {
        if (p.is_relative()) p = template_dir / p;
      } else
        p = template_dir / "paramsets" / (selected + ".yaml");
      auto utf8 = p.u8string();
      const std::string paramset_path(utf8.begin(), utf8.end());
      auto ps = versioned ? read_run_document_v1(paramset_path, "/paramset") : read_document(paramset_path);
      if (ps.contains("paramset") &&
          ps["paramset"].value("crop", std::string{}) != template_["crop"]["id"].get<std::string>())
        invalid(versioned ? "run spec /paramset: crop mismatch" : "paramset crop mismatch");
      if (ps.contains("overrides"))
        for (auto it = ps["overrides"].begin(); it != ps["overrides"].end(); ++it)
          apply_override(template_, it.key(), it.value());
    }
    if (spec_.contains("scenario")) {
      if (!spec_["scenario"].is_object()) invalid("scenario must map option ids to values");
      for (auto it = spec_["scenario"].begin(); it != spec_["scenario"].end(); ++it) {
        bool found = false;
        for (const auto& option : template_.value("scenario_options", Json::array()))
          if (option.value("id", std::string{}) == it.key()) {
            found = true;
            auto kind = option.value("kind", std::string{});
            if (kind == "choice") {
              bool choice = false;
              for (const auto& v : option.at("values"))
                if (v.at("id") == it.value()) {
                  choice = true;
                  for (auto ov = v.at("overrides").begin(); ov != v.at("overrides").end(); ++ov)
                    apply_override(template_, ov.key(), ov.value());
                }
              if (!choice) invalid("unknown scenario choice: " + it.key());
            } else {
              if (kind == "boolean" && !it.value().is_boolean())
                invalid("scenario option requires boolean: " + it.key());
              if (kind == "integer" && !it.value().is_number_integer())
                invalid("scenario option requires integer: " + it.key());
              if (option.contains("range")) {
                double val = it.value().get<double>();
                if (val < option["range"]["min"].get<double>() || val > option["range"]["max"].get<double>())
                  invalid("scenario option out of range: " + it.key());
              }
              apply_override(
                  template_, option.at("overrides_path").get<std::string>(),
                  Json{{"v", it.value()}, {"conf", "D"}, {"note", "explicit run scenario selection"}});
            }
          }
        if (!found)
          invalid(versioned ? "run spec /scenario/" + it.key() + ": option unavailable for the crop"
                            : "unknown scenario option: " + it.key());
      }
    }
    if (spec_.contains("overrides"))
      for (auto it = spec_["overrides"].begin(); it != spec_["overrides"].end(); ++it) {
        if (it.key().empty() || it.key()[0] != '/') invalid("overrides use JSON pointer keys");
        auto p = Json::json_pointer(it.key());
        if (!template_.contains(p))
          invalid(versioned ? "run spec " + (Json::json_pointer("/overrides") / it.key()).to_string() +
                                  ": target not found in crop template"
                            : "override path not found: " + it.key());
        if (!it.value().is_object() || !it.value().contains("v") || !it.value().contains("conf"))
          invalid("override must retain evidence record");
        template_[p] = it.value();
      }
    // Coupled yield profiles: fruits per truss follow Y's fruit-set coefficient (9 [M02 p. 257]) unless the run
    // spec overrides it explicitly, so that architecture and Y fruit counts agree by construction.
    if (versioned && spec_.contains("model_profile") &&
        spec_.at("model_profile").at("id").get<std::string>().starts_with("yield-vanthoor-") &&
        !(spec_.contains("overrides") && spec_.at("overrides").contains("/phenology/simulation/fruit_per_truss")))
      apply_override(template_, "/phenology/simulation/fruit_per_truss",
                     Json{{"v", 9},
                          {"conf", "M"},
                          {"unit", "count"},
                          {"src", Json::array({"M02"})},
                          {"note", "Vanthoor 2011 fruit-set coefficient is per 9-fruit truss [M02 p. 257]; replaces "
                                   "the template prior for yield-coupled profiles"}});

    if (versioned) prepare_field_yield();  // C6b: Y runs first, its key dates become template overrides
    if (spec_.contains("fractal_mode") && spec_["fractal_mode"] != "anchored")
      invalid("only anchored fractal mode is implemented");
    if (spec_.contains("clock")) {
      const std::string chosen = spec_["clock"].get<std::string>();
      if (!std::set<std::string>{"tomato_log_rate", "thermal_time_base4", "maize_apsim_bilinear",
                                 "potato_linear_base0", "fixed_daily_rate"}
               .count(chosen))
        invalid("unsupported development clock: " + chosen);
      template_["phenology"]["simulation"]["leaf_clock"] = {
          {"v", chosen}, {"conf", "D"}, {"note", "explicit run clock selection"}};
    }
  }
  auto validation = validate_template(template_);
  if (!validation["valid"].get<bool>()) invalid(validation.dump());
  crop_ = template_["crop"]["id"].get<std::string>();
  if (crop_ != "tomato" && crop_ != "maize" && crop_ != "potato")
    invalid("unsupported crop architecture: " + crop_);
  if (versioned) validate_run_clock_v1(crop_, effective_leaf_clock());
  variant_ = spec_.value("variant", std::string("B"));
  if (variant_ != "B" && variant_ != "F" && variant_ != "S") invalid("variant must be F, B or S");
  for (const auto* group : {"shoot", "leaves", "inflorescence", "fruit", "storage", "roots"})
    group_variants_[group] = variant_;
  if (spec_.contains("variants")) {
    if (!spec_["variants"].is_object()) invalid("variants must map organ groups to F/B/S");
    for (auto it = spec_["variants"].begin(); it != spec_["variants"].end(); ++it) {
      if (!group_variants_.contains(it.key())) invalid("unknown organ group: " + it.key());
      auto v = it.value().get<std::string>();
      if (v != "F" && v != "B" && v != "S") invalid("organ variant must be F/B/S");
      group_variants_[it.key()] = v;
    }
  }
  for (const auto& [group, v] : group_variants_) {
    (void)group;
    if (v == "S") carbon_enabled_ = true;
  }
  if (spec_.contains("seed") && (!spec_["seed"].is_number_unsigned() && !spec_["seed"].is_number_integer()))
    invalid("seed must be integer");
  if (spec_.contains("seed") && !spec_["seed"].is_number_unsigned() && spec_["seed"].get<int64_t>() < 0)
    invalid("seed must be nonnegative");
  seed_ = spec_.value("seed", uint64_t{42});
  const auto& life = template_["phenology"]["lifecycle"];
  if (life.empty()) invalid("template missing phenology.lifecycle; supply reviewed crop-specific lifecycle");
  safety_ = static_cast<int>(number(life, "safety_max_days", 0));
  management_ = static_cast<int>(number(life, "management_termination_day", 0));
  maturity_ = static_cast<int>(number(life, "physiological_maturity_day", 0));
  const auto endpoint = text(life, "endpoint_kind", "");
  if (endpoint != "management" && endpoint != "physiological_maturity")
    invalid("lifecycle endpoint_kind must be management or physiological_maturity");
  maturity_endpoint_ = endpoint == "physiological_maturity";
  if (maturity_endpoint_ && maturity_ <= 0)
    invalid("physiological maturity endpoint requires a crop-specific maturity reference");
  first_harvest_ = static_cast<int>(number(life, "first_harvest_day", 0));
  harvest_interval_ = static_cast<int>(number(life, "harvest_interval_day", 0));
  if (spec_.contains("max_days")) safety_ = spec_["max_days"].get<int>();
  if (safety_ < 1 || safety_ > 5000)
    invalid("max_days must be 1..5000 (safety limit, not biological lifetime)");
  if (spec_.contains("management")) {
    auto m = spec_["management"];
    if (m.contains("termination_day")) management_ = m["termination_day"].get<int>();
    if (m.contains("first_harvest_day")) first_harvest_ = m["first_harvest_day"].get<int>();
  }
  if (management_ < 0 || maturity_ < 0 || first_harvest_ < 0) invalid("lifecycle days must be nonnegative");
  setup_yield_coupling(embedded);
  auto env = spec_.value("environment", Json::object());
  if (env.is_string()) env = read_document(env.get<std::string>());
  if (!env.is_object()) invalid("environment must be an object or path");
  if (env.contains("mode") &&
      !std::set<std::string>{"constant", "chamber", "synthetic_season", "weather_file"}.contains(
          env["mode"].get<std::string>()))
    invalid("unsupported environment mode; use chamber, synthetic_season or explicit daily_temperature");
  for (const auto* key : {"temperature", "water_stress", "nitrogen_stress", "radiation_mj_m2_day",
                          "par_mj_m2_day", "ground_area_m2", "amplitude", "peak_day"})
    if (env.contains(key)) {
      auto value = env[key];
      if (value.is_object()) value = value.value("v", Json());
      if (!value.is_number() || !std::isfinite(value.get<double>()))
        invalid(std::string("environment numeric value required: ") + key);
    }
  for (const auto* key : {"radiation_mj_m2_day", "par_mj_m2_day"})
    if (number(env, key, 0) < 0) invalid("radiation must be nonnegative");
  if (number(env, "ground_area_m2", .4) <= 0) invalid("ground area must be positive");
  if (env.contains("daily_temperature")) {
    if (!env["daily_temperature"].is_array() || env["daily_temperature"].empty())
      invalid("daily_temperature must be a nonempty array");
    for (const auto& t : env["daily_temperature"])
      if (!t.is_number() || !std::isfinite(t.get<double>()) || t.get<double>() < -30 || t.get<double>() > 60)
        invalid("daily temperature outside-30..60C");
  }
  if (env.value("mode", std::string{}) == "weather_file" && !env.contains("daily_weather")) {
    std::string weather = env.value("weather_file", env.value("path", std::string{}));
    if (weather.empty()) invalid("weather_file environment requires a weather_file UTF8 path");
    env["daily_weather"] = read_weather_csv(weather);
    env["weather_hash"] = hash128(env["daily_weather"].dump());
  }
  spec_["environment"] = env;
  double temp = number(env, "temperature", 20);
  if (temp < -30 || temp > 60) invalid("environment temperature out of range");
  for (const char* k : {"water_stress", "nitrogen_stress"}) {
    double v = number(env, k, 1);
    if (v < 0 || v > 1) invalid(std::string(k) + " must be 0..1");
  }
  memory_budget_ = spec_.value("memory_budget_bytes", uint64_t{512ull * 1024 * 1024});
  if (memory_budget_ < 1024) invalid("memory budget must be at least1024bytes");
  if (versioned_management_) prepare_management_events();
  Day initial;
  initial.stage = "germination";
  initial.temperature = temp;
  if (carbon_enabled_) {
    initial.seed_source_dry_g = resolve_parameter("initial_propagule_reserve_dm_g", crop_ == "maize" ? .25 : crop_ == "potato" ? 10 : .003,
                          parameters_);
    initial.reserve_dry_g = initial.seed_source_dry_g;
    if (model_version_ >= 2) initial.seed_pool_dry_g = initial.seed_source_dry_g;
  }
  days_.push_back(initial);
}
void Simulation::preflight_run_to(int target) const {
  if (target < 0 || target > safety_)
    throw foundation::ErrorException(
        {foundation::ErrorCode::out_of_range, "requested day outside safety interval", {}});
  if (spec_.contains("run_spec_version") && target > current_day() && !days_.back().terminal)
    validate_forcing_horizon_v1(spec_.at("environment"), management_ > 0 ? std::min(target, management_) : target);
}
void Simulation::run_to(int target) {
  preflight_run_to(target);
  while (current_day() < target && !days_.back().terminal) step();
}
bool Simulation::management_enabled(std::string_view id, bool fallback) const {
  const auto events = template_.find("management_events");
  if (events != template_.end())
    for (const auto& event : *events)
      if (event.value("id", std::string{}) == id) {
        auto v = event.value("enabled", Json{{"v", fallback}});
        return v.is_object() ? v.value("v", fallback) : v.get<bool>();
      }
  return fallback;
}

void Simulation::step() {
  if (coupled_frozen_)
    invalid("a yield-coupled bundle is replay-only: rerun the run spec to extend it");
  StepDraft draft{days_.back(), continuation_, {}, std::nullopt};
  auto& d = draft.day;
  d.day++;
  d.events = Json::array();
  d.yield = Json();
  auto env = spec_["environment"];
  if (env.contains("daily_weather")) {
    const auto& days = env["daily_weather"];
    if (!days.is_array() || static_cast<size_t>(d.day) > days.size())
      invalid("weather data exhausted before requested simulation day");
    const auto& values = days.at(static_cast<size_t>(d.day - 1));
    for (auto it = values.begin(); it != values.end(); ++it)
      if (it.key() != "day" && it.key() != "date") env[it.key()] = it.value();
  }
  double t = number(env, "temperature", 20);
  if (env.value("mode", std::string{}) == "synthetic_season")
    t += number(env, "amplitude", 8) * std::sin(2 * pi * (d.day - number(env, "peak_day", 90)) / 365.);
  if (env.contains("daily_temperature")) {
    auto a = env["daily_temperature"];
    if (!a.is_array() || a.empty()) invalid("daily_temperature must be a nonempty array");
    if (static_cast<size_t>(d.day) > a.size() && !env.value("repeat_daily_temperature", false))
      invalid("daily_temperature data exhausted; set repeat_daily_temperature explicitly to cycle");
    t = a[static_cast<size_t>(d.day - 1) % a.size()].get<double>();
  }
  const bool yield_active = coupler_ && coupler_->active(d.day);
  if (yield_active) t = coupler_->mean_temperature(d.day);  // hourly forcing of Y drives the architecture clocks
  const bool field_active = field_coupler_ && d.day <= field_coupler_->last_day();
  if (field_active) t = field_coupler_->mean_temperature(d.day);  // daily forcing of WOFOST drives the clocks (C6b)
  const bool field_end = field_coupler_ && d.day == field_coupler_->last_day();
  d.temperature = t;
  double stress = std::min(number(env, "water_stress", 1), number(env, "nitrogen_stress", 1));
  const auto scheduled = management_due(draft);
  apply_management_events(draft, scheduled, ManagementPhase::start_of_day);
  const auto [emerge, count, firstnode] = model_version_ >= 2 ? advance_development_v2(draft, t, stress)
                                                              : advance_development(draft, t, stress);
  if (model_version_ >= 2)
    realize_resources_v2(draft, env, stress);
  else
    realize_resources(draft, env, stress);
  couple_yield(draft);
  apply_management_events(draft, scheduled, ManagementPhase::end_of_day);
  bool harvest =
      field_coupler_ ? management_enabled("harvest", true) && field_end  // single harvest on the last Y day (C6b)
      : yield_active ? management_enabled("harvest", true)  // Y picks ripe fruit every day (continuous outflow)
                   : management_enabled("harvest", true) && d.day >= first_harvest_ && first_harvest_ > 0 &&
                         (harvest_interval_ == 0 ? d.day == first_harvest_
                                                 : (d.day - first_harvest_) % harvest_interval_ == 0);
  if (harvest) {
    double amount = 0, dry_amount = 0;
    for (auto& o : d.organs)
      if ((o.type == "fruit" || o.type == "tuber" || o.type == "kernel") && !o.harvested &&
          (!versioned_management_ || !o.removed) &&
          (field_end || o.maturity >= 1. - 1e-9)) {  // C6b: the managed harvest takes every storage organ
        o.harvested = true;
        amount += o.mass;
        dry_amount += o.dry_mass;
      }
    if (amount > 0) {
      draft.continuation.cumulative_harvest += amount;
      d.harvest_dry_g += dry_amount;
      d.events.push_back({{"kind", "harvest"}, {"mass_g", amount}, {"plant_terminated", false}});
    }
  }
  d.harvest_g = draft.continuation.cumulative_harvest;
  d.carbon_g = draft.continuation.carbon;
  d.biomass_g = 0;
  d.dry_biomass_g = 0;
  d.removed_dry_g = 0;
  for (const auto& o : d.organs) {
    if (o.removed)
      d.removed_dry_g += o.dry_mass;
    else if (!o.harvested) {
      d.biomass_g += o.mass;
      d.dry_biomass_g += o.dry_mass;
    }
  }
  d.stage = d.day < emerge         ? "germination"
            : count < firstnode    ? "leaf_development"
            : d.flowering_day == 0 ? "inflorescence_visible"
            : d.harvest_g > 0      ? "harvest"
            : d.maturity_day > 0   ? "physiological_maturity"
                                   : "flowering_and_filling";
  if (maturity_endpoint_ && d.maturity_day > 0) {
    d.terminal = true;
    d.stop_reason = "physiological_maturity";
  } else if (management_ > 0 && d.day >= management_) {
    d.terminal = true;
    d.stop_reason = "management_termination";
  } else if (d.day >= safety_) {
    d.terminal = true;
    d.stop_reason = "safety_limit";
  }

  if (d.terminal) {
    if (d.stop_reason == "physiological_maturity")
      d.events.push_back({{"kind", "simulation_end"},
                          {"reason", d.stop_reason},
                          {"day", d.day},
                          {"plant_terminated", false}});
    else
      d.events.push_back({{"kind", d.stop_reason}, {"day", d.day}});
  }
  if (versioned_management_) validate_managed_day(d);
  finish_yield_day(d);
  commit_day(std::move(draft));
  if (coupler_) coupler_->commit();
  if (field_coupler_) field_coupler_->commit();
}

Json Simulation::diagnostics() const {
  const auto& block = parameter_block();
  const auto leaf_clock = block.contains("leaf_clock")
                              ? block.at("leaf_clock")
                              : Json{{"v", effective_leaf_clock()},
                                     {"conf", "D"},
                                     {"note", "crop-specific backend clock fallback"}};
  Json result = {
      {"template_hash", hash128(template_.dump())},
      {"software", Json::parse(foundation::build_info_json())},
      {"state_bytes", state_bytes_},
      {"memory_budget_bytes", memory_budget_},
      {"seed", seed_},
      {"clock_metadata",
       {{"leaf_clock", leaf_clock},
        {"lifecycle_clock",
         {{"form", "linear base to35C cap normalized at20C"},
          {"conf", "E"},
          {"note", "reference calendar priors scaled thermally; not a calibrated phenology model; "
                   "management remains calendar"}}}}},
      {"variant", variant_},
      {"variants", group_variants_},
      {"carbon_feedback",
       carbon_enabled_ ? "whole-plant dry-matter budget; activated by any S organ group" : "disabled"},
      {"used_parameters", parameters_.records},
      {"template", template_},
      {"limits",
       "Uncalibrated literature-guided architecture. F uses bounded stochastic self-similar dimensions "
       "with crop anchors; B uses botanical phytomers; S adds a reduced RUE source/sink budget. Calendar "
       "lifecycle priors are scenario estimates. No validated yield forecasting."}};
  if (spec_.contains("run_spec_version"))
    result["resolved_inputs"] = {
        {"run_spec_version", spec_.at("run_spec_version")},
        {"scenario_info", spec_.value("scenario_info", Json())},
        {"crop", crop_},
        {"paramset", spec_.value("paramset", std::string{})},
        {"template_hash", result.at("template_hash")},
        {"model_profile", spec_.at("model_profile")},
        {"organ_variants", group_variants_},
        {"biological_seed", seed_},
        {"initial_state",
         {{"day", 0},
          {"origin", "propagule_initialization"},
          {"calendar_origin", template_.at("phenology").at("lifecycle").value("origin", Json())},
          {"propagule", template_.at("propagule").value("type", Json())}}},
        {"forcing", describe_forcing_v1(spec_.at("environment"), carbon_enabled_)},
        {"lifecycle",
         {{"endpoint_kind", maturity_endpoint_ ? "physiological_maturity" : "management"},
          {"management_termination_day", management_},
          {"safety_max_days", safety_},
          {"hard_horizon_day", management_ > 0 ? std::min(safety_, management_) : safety_},
          {"configured_first_harvest_day", first_harvest_},
          {"harvest_interval_days", harvest_interval_}}}};
  if (versioned_management_) result["resolved_inputs"]["management_events"] = resolved_management_events();
  if (coupled_) result["yield_coupling"] = yield_manifest_;
  return result;
}
} // namespace cropsim::sim

