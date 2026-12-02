#include "cropsim/sim/simulation.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <set>

#include "cropsim/foundation/status.hpp"
#include "cropsim/foundation/build_info.hpp"
#include "cropsim/lsystem/lsystem.hpp"
namespace cropsim::sim {
namespace {
constexpr double pi = 3.14159265358979323846;
[[noreturn]] void invalid(const std::string& text) {
  throw foundation::ErrorException({foundation::ErrorCode::validation, text, {}});
}
double number(const Json& j, const std::string& key, double fallback) {
  if (!j.contains(key)) return fallback;
  auto v = j[key];
  if (v.is_object()) v = v.value("v", Json());
  return v.is_number() ? v.get<double>() : fallback;
}
std::string text(const Json& j, const std::string& key, std::string fallback) {
  if (!j.contains(key)) return fallback;
  auto v = j[key];
  if (v.is_object()) v = v.value("v", Json());
  return v.is_string() ? v.get<std::string>() : fallback;
}
Json vec(Vec v) {
  return Json::array({v.x, v.y, v.z});
}
} // namespace
double Simulation::param(std::string_view key, double fallback) {
  auto cached = parameters_.find(key);
  if (cached != parameters_.end()) return cached->second;
  const auto& block = template_["phenology"]["simulation"];
  std::string name(key);
  if (block.contains(name) && block[name].contains("v") && !block[name]["v"].is_number() &&
      !block[name]["v"].is_null())
    invalid("simulation parameter must be numeric: " + name);
  double v = number(block, name, fallback);
  if (!std::isfinite(v)) invalid("simulation parameter must be finite: " + name);
  if (key.ends_with("_m") && block.contains(name) && block[name].contains("unit"))
    v *= unit_scale(block[name]["unit"].get<std::string>());
  const std::set<std::string_view> positive{"internode_length_m",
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
  if (positive.contains(key) && v <= 0) invalid("simulation parameter must be positive: " + name);
  if (key.ends_with("dry_matter_fraction") && (v <= 0 || v > 1))
    invalid("dry matter fraction must be in(0,1]: " + name);
  if ((key == "kernel_count" && (v < 0 || v > 10000)) || (key == "tuber_count" && (v < 0 || v > 1000)) ||
      (key == "fruit_per_truss" && (v < 1 || v > 1000)) || (key == "max_leaf_count" && (v < 1 || v > 1000)))
    invalid("organ count outside supported bounds: " + name);
  if (key == "lifecycle_base_temp" && v >= 20) invalid("lifecycle thermal base must be below20C");
  used_[name] =
      block.contains(name)
          ? block[name]
          : Json{{"v", v},
                 {"conf", "E"},
                 {"note", "backend geometric/physiological approximation; not a calibrated prediction"}};
  if (block.contains(name) && block[name].contains("v") && block[name]["v"].is_null())
    used_[name] = {{"v", v},
                   {"conf", "E"},
                   {"note", "explicit backend fallback for unavailable parameter; original unknown record "
                            "retained in template"}};
  used_[name]["used_si_value"] = v;
  parameters_.emplace(name, v);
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
    prepare_run_spec_v1(spec_);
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
  if (versioned)
    validate_run_clock_v1(
        crop_, text(template_["phenology"].value("simulation", Json::object()), "leaf_clock",
                    crop_ == "tomato" ? "tomato_log_rate"
                    : crop_ == "maize" ? "maize_apsim_bilinear"
                                       : "potato_linear_base0"));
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
  Day initial;
  initial.stage = "germination";
  initial.temperature = temp;
  if (carbon_enabled_) {
    initial.seed_source_dry_g = param("initial_propagule_reserve_dm_g", crop_ == "maize"    ? .25
                                                                        : crop_ == "potato" ? 10
                                                                                            : .003);
    initial.reserve_dry_g = initial.seed_source_dry_g;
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
const Day& Simulation::at(int d) const {
  if (d < 0 || d > current_day())
    throw foundation::ErrorException({foundation::ErrorCode::out_of_range, "day not simulated", {}});
  return days_[static_cast<size_t>(d)];
}
void Simulation::step() {
  const double old_leaf = leaf_progress_, old_harvest = cumulative_harvest_, old_carbon = carbon_,
               old_development = development_days_, old_germination = germination_progress_;
  const bool old_tubers = tubers_initiated_;
  Day d = days_.back();
  d.day++;
  d.events = Json::array();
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
  d.temperature = t;
  double stress = std::min(number(env, "water_stress", 1), number(env, "nitrogen_stress", 1));
  auto life = template_["phenology"]["lifecycle"];
  int reference_emerge = static_cast<int>(number(life, "emergence_day", 7));
  const double lifecycle_base = param("lifecycle_base_temp", crop_ == "maize"    ? 10
                                                             : crop_ == "potato" ? 0
                                                                                 : 4);
  const double development_rate = std::max(0., std::min(t, 35.) - lifecycle_base) / (20. - lifecycle_base);
  if (d.emergence_day == 0) {
    germination_progress_ += development_rate;
    if (germination_progress_ >= reference_emerge - 1e-9) d.emergence_day = d.day;
  }
  int emerge = d.emergence_day > 0 ? d.emergence_day : 5001;
  double base = param("leaf_base_temp", crop_ == "maize" ? 8 : crop_ == "potato" ? 0 : 4);
  double thermal = std::max(0., t - base);
  d.lifecycle_thermal_time += std::max(0., std::min(t, 35.) - lifecycle_base);
  d.thermal_time = d.lifecycle_thermal_time;
  double rate = param("leaf_appearance_per_day", crop_ == "maize" ? .34 : crop_ == "potato" ? .6 : .42);
  std::string clock = text(template_["phenology"].value("simulation", Json::object()), "leaf_clock",
                           crop_ == "tomato"  ? "tomato_log_rate"
                           : crop_ == "maize" ? "maize_apsim_bilinear"
                                              : "potato_linear_base0");
  if (clock == "tomato_log_rate") {
    for (const auto& c : template_["clocks"])
      if (c.value("id", std::string{}) == "truss_appearance")
        rate = 3 * clock_rate(c, t, std::max(0., (leaf_progress_ - 9) / 3));
  } else if (clock == "maize_apsim_bilinear") {
    double tt = t <= 0 || t >= 44 ? 0 : t <= 18 ? (10. / 18.) * t : t <= 34 ? t - 8 : 26 - 2.6 * (t - 34);
    const auto& appearance = template_["leaves"]["appearance"];
    double ph = leaf_progress_ < number(appearance, "switch_leaf", 9.8)
                    ? number(appearance, "phyllochron_phase1", 57.9)
                    : number(appearance, "phyllochron_phase2", 30.9);
    rate = tt / ph;
    if (d.day >= emerge) d.leaf_thermal_time += tt;
  } else if (clock != "fixed_daily_rate") {
    rate = thermal / param("leaf_phyllochron", crop_ == "potato" ? 28 : 32.5);
    if (d.day >= emerge) d.leaf_thermal_time += thermal;
  }
  auto enabled = [&](const std::string& id, bool fallback) {
    for (const auto& event : template_["management_events"])
      if (event.value("id", std::string{}) == id) {
        auto v = event.value("enabled", Json{{"v", fallback}});
        return v.is_object() ? v.value("v", fallback) : v.get<bool>();
      }
    return fallback;
  };
  if (d.day > emerge) development_days_ += development_rate;
  for (auto& o : d.organs) o.development_age += development_rate;
  if (maturity_ > 0 && d.maturity_day == 0 && development_days_ >= maturity_ - reference_emerge - 1e-9) {
    d.maturity_day = d.day;
    d.events.push_back({{"kind", "physiological_maturity"},
                        {"day", d.day},
                        {"plant_terminated", false},
                        {"clock_conf", "E"}});
  }
  double capped = 0;
  if (enabled("topping", false)) {
    int trusses = 0;
    for (const auto& organ : d.organs)
      if (organ.type == "inflorescence") ++trusses;
    double limit = number(template_["phenology"].value("stop_rule", Json::object()), "truss_limit", 7);
    const double cap_leaf = param("first_reproductive_node", 9) +
                            (limit - 1) * param("leaves_per_reproductive_unit", 3) +
                            param("leaves_above_final_truss", 2);
    if (trusses >= limit && days_.back().leaf_count >= cap_leaf) capped = days_.back().leaf_count;
  }
  if (d.day >= emerge && capped == 0 && d.maturity_day == 0) leaf_progress_ += rate * std::sqrt(stress);
  int maxleaf = static_cast<int>(param("max_leaf_count", crop_ == "maize"    ? 20
                                                         : crop_ == "potato" ? 35
                                                                             : 120));
  double cessation = number(life, "shoot_cessation_day", 0);
  if (cessation > 0 && d.day > cessation) leaf_progress_ = days_.back().leaf_count;
  int count = std::min(maxleaf, static_cast<int>(leaf_progress_));
  d.leaf_count = count;
  double internode = param("internode_length_m", crop_ == "maize"    ? .12
                                                 : crop_ == "potato" ? .035
                                                                     : .065),
         stemradius = param("stem_radius_m", .005);
  int firstnode = static_cast<int>(param("first_reproductive_node", crop_ == "tomato"  ? 9
                                                                    : crop_ == "maize" ? 15
                                                                                       : 12));
  int perunit = std::max(1, static_cast<int>(param("leaves_per_reproductive_unit", 3)));
  double divergence = crop_ == "maize" ? pi : 140 * pi / 180;
  auto add = [&](std::string type, uint32_t parent, Vec a, Vec b, double r, double width = 0) {
    Organ o;
    o.id = static_cast<uint32_t>(d.organs.size() + 1);
    o.parent = parent;
    o.type = std::move(type);
    o.birth = d.day;
    o.a = a;
    o.b = b;
    o.radius = r;
    o.width = width;
    d.organs.push_back(o);
    return o.id;
  };
  if (d.day == emerge) {
    add("root", 0, {0, 0, 0}, {0, 0, -.01}, .002);
    if (crop_ == "tomato" || (crop_ == "potato" && text(template_["propagule"], "type", "") == "true_seed")) {
      add("cotyledon", 0, {0, 0, .01}, {.025, 0, .01}, .001, .012);
      add("cotyledon", 0, {0, 0, .01}, {-.025, 0, .01}, .001, .012);
    } else if (crop_ == "maize")
      add("coleoptile", 0, {0, 0, -.015}, {0, 0, .025}, .003);
    else if (crop_ == "potato")
      add("mother_tuber", 0, {0, 0, -.08}, {0, 0, -.08}, .025);
    d.events.push_back({{"kind", "emergence"}, {"day", d.day}});
  }
  for (int n = static_cast<int>(days_.back().leaf_count) + 1; n <= count; ++n) {
    double angle = divergence * n + (uniform(seed_, 1, static_cast<uint64_t>(n)) - .5) * .15;
    auto height = [&](int rank) {
      double h = 0;
      for (int k = 1; k <= rank; ++k)
        h += internode * (group_variant("shoot") == "F"
                              ? 1 + param("fractal_internode_variation", .2) *
                                        (uniform(seed_, 5, static_cast<uint64_t>(k)) - .5)
                              : 1);
      return h;
    };
    Vec a{0, 0, height(n - 1)}, b{0, 0, height(n)};
    auto stem = add("stem", 0, a, b, stemradius);
    double len = param("leaf_length_m", crop_ == "maize"    ? .65
                                        : crop_ == "potato" ? .18
                                                            : .4),
           w = param("leaf_width_m", crop_ == "maize" ? .06 : .14);
    if (group_variant("leaves") == "F") {
      len *= .88 + .24 * uniform(seed_, 2, static_cast<uint64_t>(n));
    }
    add("leaf", stem, b, {std::cos(angle) * len, std::sin(angle) * len, b.z + len * .22}, .001, w);
    if (crop_ == "tomato" && n >= firstnode && (n - firstnode) % perunit == 0) {
      auto truss = add("inflorescence", stem, b,
                       {.15 * std::cos(angle + .8), .15 * std::sin(angle + .8), b.z + .025}, .003);
      d.events.push_back({{"kind", "truss_initiation"}, {"organ_id", truss}, {"node", n}});
    }
    if (crop_ == "maize" && n == maxleaf - static_cast<int>(param("ear_node_offset_from_top", 5))) {
      add("ear", stem, b, {.07, 0, b.z + param("ear_length_m", .18)}, param("ear_radius_m", .025), .055);
      d.events.push_back({{"kind", "ear_initiation"}, {"node", n}});
    }
    if (crop_ == "maize" && n == maxleaf) add("tassel", stem, b, {0, 0, b.z + .22}, .003, .14);
    if (crop_ == "tomato" && !enabled("side_shoot_removal", true) && n % 4 == 0) {
      Vec tip{.25 * std::cos(angle), .25 * std::sin(angle), b.z + .15};
      auto branch = add("stem", stem, b, tip, stemradius * .6);
      add("leaf", branch, tip,
          {tip.x + .15 * std::cos(angle + .6), tip.y + .15 * std::sin(angle + .6), tip.z + .05}, .001,
          w * .7);
    }
    if (crop_ == "potato" && n == firstnode) add("inflorescence", stem, b, {.06, 0, b.z + .06}, .003);
  }
  int flowerday = static_cast<int>(param("flowering_day", crop_ == "tomato"  ? 55
                                                          : crop_ == "maize" ? 65
                                                                             : 45));
  if (d.flowering_day == 0 && development_days_ >= flowerday - reference_emerge - 1e-9) {
    d.flowering_day = d.day;
    d.events.push_back({{"kind", "flowering_threshold"}, {"day", d.day}, {"clock_conf", "E"}});
  }
  if (crop_ == "maize" && d.flowering_day > 0) {
    const auto prior_organs = d.organs;
    for (const auto& ear : prior_organs)
      if (ear.type == "ear" && !ear.reproductive_started) {
        d.organs[ear.id - 1].reproductive_started = true;
        int kernels = static_cast<int>(param("kernel_count", 400));
        double radius = param("ear_radius_m", .025), length = param("ear_length_m", .18);
        for (int k = 0; k < kernels; ++k) {
          double angle = 2 * pi * (k % 16) / 16;
          double along = (static_cast<double>(k / 16) + .5) / std::ceil(static_cast<double>(kernels) / 16);
          Vec p{ear.b.x + radius * std::cos(angle), ear.b.y + radius * std::sin(angle),
                ear.a.z + length * along};
          add("kernel", ear.id, p, p, .001);
        }
        d.events.push_back({{"kind", "silking_and_kernel_set"}, {"organ_id", ear.id}});
      }
  }
  const auto prior = d.organs;
  for (const auto& o : prior)
    if (o.type == "inflorescence" && !o.reproductive_started && d.flowering_day > 0 &&
        o.development_age >= param("anthesis_delay_days", 25)) {
      d.organs[o.id - 1].reproductive_started = true;
      auto flower = add("flower", o.id, o.b, {o.b.x + .012, o.b.y, o.b.z}, .012);
      d.events.push_back({{"kind", "anthesis"}, {"organ_id", flower}});
      if (crop_ == "tomato") {
        int fruits = static_cast<int>(param("fruit_per_truss", 5));
        for (int f = 0; f < fruits; ++f) {
          double a = f * 2 * pi / std::max(1, fruits);
          Vec p{o.b.x + .035 * std::cos(a), o.b.y + .035 * std::sin(a), o.b.z - .04};
          add("fruit", o.id, p, p, .003);
        }
      }
    }
  if (crop_ == "potato" && !tubers_initiated_ &&
      development_days_ >= param("tuber_initiation_day", 35) - reference_emerge) {
    tubers_initiated_ = true;
    int n = static_cast<int>(param("tuber_count", 8));
    double depth = param("tuber_depth_m", .15);
    for (int i = 0; i < n; ++i) {
      double a = 2 * pi * i / std::max(1, n), r = .12 + .08 * uniform(seed_, 3, static_cast<uint64_t>(i));
      Vec p{r * std::cos(a), r * std::sin(a), -depth};
      auto stolon = add("stolon", 1, {0, 0, -.04}, p, .002);
      add("tuber", stolon, p, p, .006);
    }
    d.events.push_back({{"kind", "tuber_initiation"}});
  }
  if (d.day > emerge && (d.day - emerge) % 7 == 0 && d.day < emerge + 90) {
    double angle = 2 * pi * uniform(seed_, 4, static_cast<uint64_t>(d.day)),
           depth = param("root_depth_m", .8) * std::min(1., static_cast<double>(d.day - emerge) / 90) * .7,
           spread = param("root_spread_m", .35);
    uint32_t root = 0;
    for (const auto& o : d.organs)
      if (o.type == "root" && o.parent == 0) {
        root = o.id;
        break;
      }
    add("root", root, {0, 0, -depth}, {spread * std::cos(angle), spread * std::sin(angle), -depth - .08},
        .0015);
  }
  if (group_variant("roots") == "F" && d.day == emerge + 28) {
    const double scale = param("fractal_root_scale", .62);
    const int depth = static_cast<int>(param("fractal_root_iterations", 3));
    lsystem::Rules rules{{'F',
                          {{1,
                            {{'F', scale, scale, 1},
                             {'[', 1, 1, 1},
                             {'+', 1, 1, 1},
                             {'&', 1, 1, 1},
                             {'F', scale, scale, 1},
                             {']', 1, 1, 1},
                             {'[', 1, 1, 1},
                             {'-', 1, 1, 1},
                             {'^', 1, 1, 1},
                             {'F', scale, scale, 1},
                             {']', 1, 1, 1}}}}}};
    auto word = lsystem::derive({{'F', param("root_spread_m", .35), .003, 1}}, rules, depth, seed_);
    auto segments = lsystem::interpret(word, {0, 0, -.04}, {0, 0, -1}, .55);
    uint32_t parent = 0;
    for (const auto& o : d.organs)
      if (o.type == "root" && o.parent == 0) {
        parent = o.id;
        break;
      }
    std::vector<uint32_t> ids;
    for (const auto& segment : segments) {
      auto id = add("root", segment.parent ? ids.at(segment.parent - 1) : parent, segment.start, segment.end,
                    segment.radius);
      ids.push_back(id);
    }
  }
  auto dry_fraction = [&](const Organ& o) {
    return param(o.type == "leaf" || o.type == "cotyledon"                      ? "leaf_dry_matter_fraction"
                 : o.type == "root" || o.type == "stolon"                       ? "root_dry_matter_fraction"
                 : o.type == "fruit" || o.type == "tuber" || o.type == "kernel" ? "fruit_dry_matter_fraction"
                                                                                : "stem_dry_matter_fraction",
                 o.type == "fruit"    ? .056
                 : o.type == "tuber"  ? .20
                 : o.type == "kernel" ? .85
                 : o.type == "stem"   ? .15
                                      : .1);
  };
  for (auto& o : d.organs) {
    double age = d.day - o.birth;
    if (o.harvested || o.removed) continue;
    if (o.type == "root" && o.parent == 0) {
      double f =
          std::min(1., static_cast<double>(std::max(0, d.day - emerge)) / param("root_growth_days", 90));
      o.b.z = -param("root_depth_m", crop_ == "maize" ? 1.5 : .8) * f;
    }
    if (o.type == "leaf" || o.type == "cotyledon") {
      if (enabled("leaf_removal", false) && age > param("leaf_senescence_days", 80) + 30) o.removed = true;
      double f = o.type == "cotyledon" ? std::clamp(age / param("cotyledon_expansion_days", 4), .2, 1.)
                                       : std::clamp(age / param("leaf_expansion_days", 12), .03, 1.);
      double senescence = param("leaf_senescence_days", 80);
      if (age > senescence) f *= std::max(.05, 1 - (age - senescence) / 30);
      o.growth = f;
      o.area = o.removed ? 0 : std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65 * f * f;
      o.potential_mass = o.area * param("leaf_mass_per_area_dm_g_m2", 80) / dry_fraction(o);
    }
    if (o.type == "fruit" || o.type == "tuber" || o.type == "kernel") {
      double duration = param("fruit_growth_days", crop_ == "tomato" ? 59 : crop_ == "potato" ? 70 : 65);
      if (crop_ == "tomato")
        for (const auto& c : template_["clocks"])
          if (c.value("id", std::string{}) == "fruit_period_de_koning") duration = clock_rate(c, t);
      o.maturity = std::min(1., o.maturity + (stress > 0 ? stress : 0) / std::max(1., duration));
      double growth = o.maturity * o.maturity * (3 - 2 * o.maturity);
      o.radius = param("fruit_radius_m", crop_ == "tomato"   ? .035
                                         : crop_ == "potato" ? .035
                                                             : .03) *
                 std::cbrt(std::max(.0001, growth));
      o.potential_mass = param("fruit_mass_g", crop_ == "maize" ? .3 : 100) * growth;
    }
  }
  for (auto& o : d.organs) {
    if (o.harvested || o.removed) continue;
    if (o.type == "stem" || o.type == "root" || o.type == "stolon")
      o.potential_mass = pi * o.radius * o.radius *
                         std::sqrt((o.b.x - o.a.x) * (o.b.x - o.a.x) + (o.b.y - o.a.y) * (o.b.y - o.a.y) +
                                   (o.b.z - o.a.z) * (o.b.z - o.a.z)) *
                         param("structural_fresh_density_g_m3", 1e6);
    if (!carbon_enabled_) {
      o.mass = o.potential_mass;
      o.dry_mass = o.mass * dry_fraction(o);
    }
  }
  // S: daily dry-matter source/sink allocation. All fluxes and reserves are gDM.
  if (carbon_enabled_) {
    const double par =
        number(env, "par_mj_m2_day",
               number(env, "radiation_mj_m2_day", 15) * param("global_radiation_to_par_fraction", .5));
    const double rue = param("assimilation_rue_g_mj", 2.5), ground_area = number(env, "ground_area_m2", .4);
    double source_area = 0;
    for (const auto& leaf : days_.back().organs)
      if ((leaf.type == "leaf" || leaf.type == "cotyledon") && !leaf.removed) source_area += leaf.area;
    const double gross = std::max(0., par * ground_area *
                                          (1 - std::exp(-param("light_extinction_coefficient", .65) *
                                                        source_area / std::max(.001, ground_area))) *
                                          rue * stress);
    const double maintenance = std::min(
        d.reserve_dry_g + gross, param("maintenance_respiration_per_day", .015) * days_.back().dry_biomass_g);
    const double available = std::max(0., d.reserve_dry_g + gross - maintenance);
    auto group = [](const Organ& o) {
      return o.type == "leaf" || o.type == "cotyledon"                      ? 0
             : o.type == "fruit" || o.type == "tuber" || o.type == "kernel" ? 1
             : o.type == "root" || o.type == "stolon"                       ? 3
                                                                            : 2;
    };
    std::array<double, 4> demands{}, allocations{};
    for (const auto& o : d.organs)
      if (!o.harvested && !o.removed)
        demands[static_cast<size_t>(group(o))] +=
            std::max(0., o.potential_mass * dry_fraction(o) - o.dry_mass);
    // E stage-dependent partition quotas protect the seedling photosynthetic source from root sink demand.
    const bool filling = demands[1] > 0;
    double leaf_share = param("allocation_leaf_fraction_vegetative", .6),
           root_share = param("allocation_root_fraction", .2);
    if (filling) {
      leaf_share = param("allocation_leaf_fraction_filling", .2);
      root_share = param("allocation_root_fraction_filling", .1);
    }
    std::array<double, 4> fractions{leaf_share, filling ? param("allocation_reproductive_fraction", .6) : 0.,
                                    filling ? .1 : .2, root_share};
    double sum_fraction = 0;
    for (double v : fractions) {
      if (v < 0) invalid("carbon allocation fractions must be nonnegative");
      sum_fraction += v;
    }
    if (sum_fraction <= 0) invalid("carbon allocation requires a positive total fraction");
    double allocated = 0;
    for (size_t g = 0; g < 4; ++g) {
      allocations[g] = std::min(demands[g], available * fractions[g] / sum_fraction);
      allocated += allocations[g];
    }
    double remaining_demand = 0;
    for (size_t g = 0; g < 4; ++g) remaining_demand += demands[g] - allocations[g];
    const double redistribute = std::min(available - allocated, remaining_demand);
    if (remaining_demand > 0)
      for (size_t g = 0; g < 4; ++g)
        allocations[g] += (demands[g] - allocations[g]) * redistribute / remaining_demand;
    allocated += redistribute;
    for (auto& o : d.organs)
      if (!o.harvested && !o.removed) {
        size_t g = static_cast<size_t>(group(o));
        double demand = std::max(0., o.potential_mass * dry_fraction(o) - o.dry_mass);
        o.dry_mass += demands[g] > 0 ? demand * allocations[g] / demands[g] : 0;
        o.mass = o.dry_mass / dry_fraction(o);
      }
    for (auto& o : d.organs)
      if (!o.harvested && !o.removed) {
        if (o.type == "leaf" || o.type == "cotyledon") {
          o.area = std::min(o.area, o.dry_mass / param("leaf_mass_per_area_dm_g_m2", 80));
          const double full_area = std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65;
          o.growth = std::sqrt(std::clamp(o.area / std::max(1e-12, full_area), 0., 1.));
        }
        if (o.type == "fruit" || o.type == "tuber" || o.type == "kernel")
          o.radius = param("fruit_radius_m", .035) *
                     std::cbrt(std::clamp(o.mass / param("fruit_mass_g", 100), 0., 1.));
      }
    d.assimilated_dry_g += gross;
    d.respired_dry_g += maintenance;
    d.reserve_dry_g = available - allocated;
    carbon_ = d.assimilated_dry_g;
  }
  bool harvest =
      enabled("harvest", true) && d.day >= first_harvest_ && first_harvest_ > 0 &&
      (harvest_interval_ == 0 ? d.day == first_harvest_ : (d.day - first_harvest_) % harvest_interval_ == 0);
  if (harvest) {
    double amount = 0, dry_amount = 0;
    for (auto& o : d.organs)
      if ((o.type == "fruit" || o.type == "tuber" || o.type == "kernel") && !o.harvested &&
          o.maturity >= 1. - 1e-9) {
        o.harvested = true;
        amount += o.mass;
        dry_amount += o.dry_mass;
      }
    if (amount > 0) {
      cumulative_harvest_ += amount;
      d.harvest_dry_g += dry_amount;
      d.events.push_back({{"kind", "harvest"}, {"mass_g", amount}, {"plant_terminated", false}});
    }
  }
  d.harvest_g = cumulative_harvest_;
  d.carbon_g = carbon_;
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
      d.events.push_back({{"kind", "simulation_end"}, {"reason", d.stop_reason}, {"day", d.day}, {"plant_terminated", false}});
    else
      d.events.push_back({{"kind", d.stop_reason}, {"day", d.day}});
  }
  const uint64_t bytes = sizeof(Day) + d.organs.capacity() * sizeof(Organ) + d.events.dump().size();
  if (bytes > memory_budget_ || state_bytes_ > memory_budget_ - bytes) {
    leaf_progress_ = old_leaf;
    cumulative_harvest_ = old_harvest;
    carbon_ = old_carbon;
    development_days_ = old_development;
    germination_progress_ = old_germination;
    tubers_initiated_ = old_tubers;
    throw foundation::ErrorException(
        {foundation::ErrorCode::out_of_memory,
         "immutable day-store memory budget exceeded; retained days remain available",
         {}});
  }
  state_bytes_ += bytes;
  days_.push_back(std::move(d));
}
Json Simulation::snapshot(int day) const {
  const auto& d = at(day);
  Json organs = Json::array();
  double height = 0, area = 0;
  Json counts = Json::object();
  for (const auto& o : d.organs) {
    height = std::max(height, std::max(o.a.z, o.b.z));
    counts[o.type] = counts.value(o.type, 0) + 1;
    if (o.type == "leaf" && !o.removed) area += o.area;
    organs.push_back({{"id", o.id},
                      {"parent", o.parent},
                      {"type", o.type},
                      {"birth_day", o.birth},
                      {"start", vec(o.a)},
                      {"end", vec(o.b)},
                      {"radius_m", o.radius},
                      {"width_m", o.width},
                      {"mass_g", o.mass},
                      {"dry_mass_g", o.dry_mass},
                      {"leaf_area_m2", o.area},
                      {"potential_mass_g", o.potential_mass},
                      {"growth", o.growth},
                      {"development_age", o.development_age},
                      {"reproductive_started", o.reproductive_started},
                      {"maturity", o.maturity},
                      {"harvested", o.harvested},
                      {"removed", o.removed}});
  }
  return {{"day", d.day},
          {"crop", crop_},
          {"variant", variant_},
          {"variants", group_variants_},
          {"carbon_feedback",
           carbon_enabled_ ? "whole-plant dry-matter budget; activated by any S organ group" : "disabled"},
          {"model",
           {{"name", variant_ == "F"   ? "anchored parametric L-system architecture approximation"
                     : variant_ == "S" ? "reduced radiation-use-efficiency source-sink approximation"
                                       : "botanical phytomer architecture approximation"},
            {"status", "scientific_approximation"},
            {"validated_yield_forecast", false}}},
          {"stage", d.stage},
          {"lifecycle",
           {{"terminal", d.terminal},
            {"last_day", d.terminal ? d.day : (management_ > 0 ? std::min(safety_, management_) : safety_)},
            {"planned_terminal_day", maturity_endpoint_ ? Json(nullptr) : Json(management_ > 0 ? std::min(safety_, management_) : safety_)},
            {"safety_max_days", safety_},
            {"physiological_maturity_day", d.maturity_day > 0 ? Json(d.maturity_day) : Json(nullptr)},
            {"reference_physiological_maturity_day", maturity_ > 0 ? Json(maturity_) : Json(nullptr)},
            {"actual_flowering_day", d.flowering_day > 0 ? Json(d.flowering_day) : Json(nullptr)},
            {"actual_emergence_day", d.emergence_day > 0 ? Json(d.emergence_day) : Json(nullptr)},
            {"first_harvest_day", first_harvest_},
            {"stop_reason", d.stop_reason},
            {"definition", template_["phenology"]["lifecycle"]}}},
          {"metrics",
           {{"height_m", height},
            {"leaf_area_m2", area},
            {"leaf_count", d.leaf_count},
            {"organ_count", d.organs.size()},
            {"organ_counts", counts},
            {"biomass_g", d.biomass_g},
            {"fresh_biomass_g", d.biomass_g},
            {"dry_biomass_g", d.dry_biomass_g},
            {"harvest_dry_g", d.harvest_dry_g},
            {"seed_source_dry_g", d.seed_source_dry_g},
            {"assimilated_dry_g", d.assimilated_dry_g},
            {"respired_dry_g", d.respired_dry_g},
            {"reserve_dry_g", d.reserve_dry_g},
            {"removed_dry_g", d.removed_dry_g},
            {"harvest_g", d.harvest_g},
            {"thermal_time_degC_day", d.thermal_time},
            {"lifecycle_thermal_time_degC_day", d.lifecycle_thermal_time},
            {"leaf_thermal_time_degC_day",
             text(template_["phenology"]["simulation"], "leaf_clock", "") == "tomato_log_rate"
                 ? Json(nullptr)
                 : Json(d.leaf_thermal_time)},
            {"temperature_degC", d.temperature}}},
          {"events", d.events},
          {"organs", organs},
          {"simulated_data", true}};
}
Json Simulation::metrics() const {
  auto result = Json::array();
  for (const auto& d : days_) {
    auto j = snapshot(d.day)["metrics"];
    j["day"] = d.day;
    j["stage"] = d.stage;
    result.push_back(j);
  }
  return result;
}
Json Simulation::bundle() const {
  auto frames = Json::array();
  for (const auto& d : days_) frames.push_back(snapshot(d.day));
  return {{"format", "cropsim-run-2"},
          {"run_spec", spec_},
          {"resolved_template", template_},
          {"last_day", current_day()},
          {"frames", frames},
          {"continuation",
           {{"leaf_progress", leaf_progress_},
            {"cumulative_harvest", cumulative_harvest_},
            {"carbon", carbon_},
            {"development_days", development_days_},
            {"germination_progress", germination_progress_},
            {"tubers_initiated", tubers_initiated_}}},
          {"manifest", diagnostics()}};
}
Simulation Simulation::from_bundle(const Json& bundle) {
  if (bundle.value("format", std::string{}) != "cropsim-run-2")
    invalid("bundle format must be cropsim-run-2; legacy replay requires source templates");
  Simulation s(bundle.at("run_spec"), bundle.at("resolved_template"));
  s.days_.clear();
  for (const auto& frame : bundle.at("frames")) {
    Day d;
    d.day = frame.at("day");
    if (d.day != static_cast<int>(s.days_.size())) invalid("bundle day sequence is not contiguous");
    d.stage = frame.at("stage");
    d.terminal = frame.at("lifecycle").at("terminal");
    d.stop_reason = frame.at("lifecycle").at("stop_reason");
    auto life = frame["lifecycle"];
    if (!life["actual_emergence_day"].is_null()) d.emergence_day = life["actual_emergence_day"];
    if (!life["actual_flowering_day"].is_null()) d.flowering_day = life["actual_flowering_day"];
    if (!life["physiological_maturity_day"].is_null()) d.maturity_day = life["physiological_maturity_day"];
    auto m = frame.at("metrics");
    d.leaf_count = m.at("leaf_count");
    d.temperature = m.at("temperature_degC");
    d.thermal_time = m.at("thermal_time_degC_day");
    d.lifecycle_thermal_time = m.at("lifecycle_thermal_time_degC_day");
    d.leaf_thermal_time =
        m["leaf_thermal_time_degC_day"].is_number() ? m["leaf_thermal_time_degC_day"].get<double>() : 0;
    d.biomass_g = m.at("biomass_g");
    d.harvest_g = m.at("harvest_g");
    d.seed_source_dry_g = m.at("seed_source_dry_g");
    d.dry_biomass_g = m.at("dry_biomass_g");
    d.harvest_dry_g = m.at("harvest_dry_g");
    d.assimilated_dry_g = m.at("assimilated_dry_g");
    d.respired_dry_g = m.at("respired_dry_g");
    d.reserve_dry_g = m.at("reserve_dry_g");
    d.removed_dry_g = m.at("removed_dry_g");
    d.carbon_g = d.assimilated_dry_g;
    d.events = frame.at("events");
    for (const auto& j : frame.at("organs")) {
      Organ o;
      o.id = j.at("id");
      if (o.id != d.organs.size() + 1) invalid("bundle organ ids are not contiguous");
      o.parent = j.at("parent");
      if (o.parent >= o.id) invalid("bundle parent must precede organ");
      o.type = j.at("type");
      o.birth = j.at("birth_day");
      auto a = j.at("start").get<std::vector<double>>(), b = j.at("end").get<std::vector<double>>();
      if (a.size() != 3 || b.size() != 3) invalid("bundle coordinate dimensions invalid");
      o.a = {a[0], a[1], a[2]};
      o.b = {b[0], b[1], b[2]};
      o.radius = j.at("radius_m");
      o.width = j.at("width_m");
      o.mass = j.at("mass_g");
      o.dry_mass = j.at("dry_mass_g");
      o.area = j.at("leaf_area_m2");
      o.maturity = j.at("maturity");
      o.harvested = j.at("harvested");
      o.removed = j.at("removed");
      o.potential_mass = j.at("potential_mass_g");
      o.growth = j.at("growth");
      o.development_age = j.at("development_age");
      o.reproductive_started = j.at("reproductive_started");
      d.organs.push_back(o);
    }
    s.state_bytes_ += sizeof(Day) + d.organs.capacity() * sizeof(Organ) + d.events.dump().size();
    if (s.state_bytes_ > s.memory_budget_)
      throw foundation::ErrorException(
          {foundation::ErrorCode::out_of_memory, "bundle exceeds day-store memory budget", {}});
    s.days_.push_back(std::move(d));
  }
  if (s.days_.empty() || s.current_day() != bundle.at("last_day").get<int>())
    invalid("bundle last_day mismatch");
  auto c = bundle.at("continuation");
  s.leaf_progress_ = c.at("leaf_progress");
  s.cumulative_harvest_ = c.at("cumulative_harvest");
  s.carbon_ = c.at("carbon");
  s.development_days_ = c.at("development_days");
  s.germination_progress_ = c.at("germination_progress");
  s.tubers_initiated_ = c.at("tubers_initiated");
  s.used_ = bundle.at("manifest").at("used_parameters");
  return s;
}
Json Simulation::diagnostics() const {
  Json result = {{"template_hash", hash128(template_.dump())},
          {"software", Json::parse(foundation::build_info_json())},
          {"state_bytes", state_bytes_},
          {"memory_budget_bytes", memory_budget_},
          {"seed", seed_},
          {"clock_metadata",
           {{"leaf_clock", template_["phenology"]["simulation"]["leaf_clock"]},
            {"lifecycle_clock",
             {{"form", "linear base to35C cap normalized at20C"},
              {"conf", "E"},
              {"note", "reference calendar priors scaled thermally; not a calibrated phenology model; "
                       "management remains calendar"}}}}},
          {"variant", variant_},
          {"variants", group_variants_},
          {"carbon_feedback",
           carbon_enabled_ ? "whole-plant dry-matter budget; activated by any S organ group" : "disabled"},
          {"used_parameters", used_},
          {"template", template_},
          {"limits",
           "Uncalibrated literature-guided architecture. F uses bounded stochastic self-similar dimensions "
           "with crop anchors; B uses botanical phytomers; S adds a reduced RUE source/sink budget. Calendar "
           "lifecycle priors are scenario estimates. No validated yield forecasting."}};
  if (spec_.contains("run_spec_version"))
    result["resolved_inputs"] = {
        {"run_spec_version", 1},
        {"scenario_info", spec_.value("scenario_info", Json())},
        {"crop", crop_},
        {"paramset", spec_.value("paramset", std::string{})},
        {"template_hash", result.at("template_hash")},
        {"model_profile", spec_.at("model_profile")},
        {"organ_variants", group_variants_},
        {"biological_seed", seed_},
        {"initial_state",
         {{"day", 0}, {"origin", "propagule_initialization"},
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
  return result;
}
} // namespace cropsim::sim

