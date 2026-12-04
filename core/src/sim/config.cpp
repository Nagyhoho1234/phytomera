#include <algorithm>
#include <charconv>
#include <cmath>
#include <fstream>
#include <set>
#include <sstream>

#include <nlohmann/json-schema.hpp>
#include <xxhash.h>
#include <yaml-cpp/yaml.h>

#include "cropsim/foundation/status.hpp"
#include "cropsim/sim/simulation.hpp"

#include "crop_schema.hpp"
#include "model_profile_schema.hpp"
#include "run_spec_schema.hpp"
#include "run_spec_v2_schema.hpp"
namespace cropsim::sim {
namespace {
[[noreturn]] void error(const std::string& text) {
  throw foundation::ErrorException({foundation::ErrorCode::validation, text, {}});
}
[[noreturn]] void run_error(const std::string& path, const std::string& reason) {
  error("run spec " + path + ": " + reason);
}
const Json& model_profile_schema() {
  static const auto schema = Json::parse(embedded::model_profile_schema);
  return schema;
}
class RunSpecSchemaErrors : public nlohmann::json_schema::error_handler {
 public:
  void error(const Json::json_pointer& pointer, const Json&, const std::string& message) override {
    if (reason_.empty()) {
      path_ = pointer.to_string();
      reason_ = message;
    }
  }
  void check() const {
    if (!reason_.empty()) run_error(path_.empty() ? "/" : path_, reason_);
  }

 private:
  std::string path_, reason_;
};
void check_run_spec_schema(const Json& spec) {
  static const auto v1_schema = Json::parse(embedded::run_spec_schema);
  const auto load_schema = [](const nlohmann::json_uri& uri, Json& schema) {
    const auto& profile = model_profile_schema();
    if (uri.location() == profile.at("$id").get_ref<const std::string&>()) {
      schema = profile;
    } else if (uri.location() == v1_schema.at("$id").get_ref<const std::string&>()) {
      schema = v1_schema;
    } else {
      throw std::logic_error("unrecognized embedded run spec schema: " + uri.location());
    }
  };
  static const nlohmann::json_schema::json_validator v1(v1_schema, load_schema);
  RunSpecSchemaErrors errors;
  // The native schema validator bounds integers as int64_t. Check the two
  // uint64 fields exactly before schema validation and omit them here.
  auto shape = spec;
  shape.erase("seed");
  shape.erase("memory_budget_bytes");
  if (spec.at("run_spec_version") == 2) {
    static const nlohmann::json_schema::json_validator v2(Json::parse(embedded::run_spec_v2_schema), load_schema);
    v2.validate(shape, errors);
  } else {
    v1.validate(shape, errors);
  }
  errors.check();
}
void check_finite(const Json& value, const Json::json_pointer& pointer = Json::json_pointer{}) {
  if (value.is_number_float() && !std::isfinite(value.get<double>()))
    run_error(pointer.to_string(), "value must be finite");
  if (value.is_object())
    for (auto it = value.begin(); it != value.end(); ++it) check_finite(it.value(), pointer / it.key());
  if (value.is_array())
    for (size_t i = 0; i < value.size(); ++i) check_finite(value[i], pointer / i);
}
uint64_t unsigned_run_value(const Json& spec, const char* key, uint64_t fallback) {
  if (!spec.contains(key)) return fallback;
  const auto& value = spec.at(key);
  if (!value.is_number_integer() || (!value.is_number_unsigned() && value.get<int64_t>() < 0))
    run_error(std::string("/") + key, "expected an unsigned 64-bit integer");
  return value.get<uint64_t>();
}
void check_evidence_pointers(const Json& spec) {
  const auto entries = spec.value("scenario_info", Json::object()).value("evidence", Json::array());
  for (size_t i = 0; i < entries.size(); ++i) {
    const auto& path = entries[i].at("path").get_ref<const std::string&>();
    auto pointer = Json::json_pointer(path);
    auto root = pointer;
    while (root.parent_pointer() != Json::json_pointer{}) root.pop_back();
    if (root.back() == "scenario_info" || root.back() == "memory_budget_bytes" || !spec.contains(pointer))
      run_error("/scenario_info/evidence/" + std::to_string(i) + "/path",
                "expected a JSON Pointer to a supplied scenario input: " + path);
  }
  const auto overrides = spec.value("overrides", Json::object());
  for (auto it = overrides.begin(); it != overrides.end(); ++it) {
    const auto& record = it.value();
    if (record.at("conf") != "M") continue;
    const auto& sources = record.at("src");
    for (const auto& reference : record.at("rows")) {
      const auto& row = reference.get_ref<const std::string&>();
      if (std::find(sources.begin(), sources.end(), row.substr(0, row.find(':'))) == sources.end())
        run_error((Json::json_pointer("/overrides") / it.key() / "rows").to_string(),
                  "physical page source must appear in src: " + row);
    }
  }
}
std::string radiation_basis(const Json& env, const Json& row = Json::object()) {
  if (row.contains("par_mj_m2_day") || env.contains("par_mj_m2_day")) return "par_mj_m2_day";
  if (row.contains("radiation_mj_m2_day") || env.contains("radiation_mj_m2_day"))
    return "radiation_mj_m2_day";
  return "default_global_radiation";
}
Json yaml_json(const YAML::Node& n) {
  if (n.IsNull()) return nullptr;
  if (n.IsSequence()) {
    auto j = Json::array();
    for (const auto& v : n) j.push_back(yaml_json(v));
    return j;
  }
  if (n.IsMap()) {
    auto j = Json::object();
    for (const auto& v : n) j[v.first.as<std::string>()] = yaml_json(v.second);
    return j;
  }
  const auto s = n.Scalar();
  if (n.Tag() == "!" || n.Tag() == "tag:yaml.org,2002:str") return s;
  if (s == "true") return true;
  if (s == "false") return false;
  int64_t integer = 0;
  auto parsed = std::from_chars(s.data(), s.data() + s.size(), integer);
  if (parsed.ec == std::errc{} && parsed.ptr == s.data() + s.size()) return integer;
  uint64_t unsigned_integer = 0;
  auto unsigned_parsed = std::from_chars(s.data(), s.data() + s.size(), unsigned_integer);
  if (unsigned_parsed.ec == std::errc{} && unsigned_parsed.ptr == s.data() + s.size())
    return unsigned_integer;
  char* end = nullptr;
  const double d = std::strtod(s.c_str(), &end);
  if (end == s.c_str() + s.size() && !s.empty() && std::isfinite(d)) return d;
  return s;
}
void check_records(const Json& j, const std::string& path, Json& errors, bool inherited = false) {
  if (j.is_object()) {
    if (j.contains("v")) {
      if ((!inherited && !j.contains("conf")) ||
          (j.contains("conf") &&
           (!j["conf"].is_string() ||
            std::set<std::string>{"M", "L", "E", "?", "D"}.count(j.value("conf", std::string{})) == 0)))
        errors.push_back({{"path", path}, {"message", "parameter record needs M/L/E/?/D evidence flag"}});
      if (j.value("conf", std::string{}) == "M" && (!j.contains("src") || j["src"].empty()))
        errors.push_back({{"path", path}, {"message", "mapped record requires source"}});
      if (j["v"].is_number()) {
        double v = j["v"].get<double>();
        if (j.contains("min") && j["min"].is_number() && v < j["min"].get<double>())
          errors.push_back({{"path", path}, {"message", "value below minimum"}});
        if (j.contains("max") && j["max"].is_number() && v > j["max"].get<double>())
          errors.push_back({{"path", path}, {"message", "value above maximum"}});
      }
    }
    for (auto it = j.begin(); it != j.end(); ++it)
      check_records(it.value(), path + "/" + it.key(), errors, inherited || j.contains("v"));
  } else if (j.is_array())
    for (size_t i = 0; i < j.size(); ++i)
      check_records(j[i], path + "/" + std::to_string(i), errors, inherited);
}
} // namespace
Json read_document(const std::string& input) {
  if (input.empty()) error("empty document or path");
  auto p = input.find_first_not_of(" \r\n\t");
  if (p != std::string::npos && (input[p] == '{' || input[p] == '[')) return Json::parse(input);
  std::ifstream f(std::filesystem::path(std::u8string(input.begin(), input.end())), std::ios::binary);
  if (!f) throw foundation::ErrorException({foundation::ErrorCode::io, "cannot read " + input, {}});
  std::ostringstream s;
  s << f.rdbuf();
  const auto content = s.str();
  if (Json::accept(content)) return Json::parse(content);
  return yaml_json(YAML::Load(content));
}
Json read_run_document_v1(const std::string& path, const std::string& field) {
  try {
    return read_document(path);
  } catch (const foundation::ErrorException& cause) {
    throw foundation::ErrorException({cause.error().code, "run spec " + field + ": " + cause.error().message, {}});
  } catch (const Json::parse_error& cause) {
    run_error(field, cause.what());
  } catch (const YAML::Exception& cause) {
    run_error(field, cause.what());
  }
}
Json read_weather_csv(const std::string& path) {
  std::ifstream input(std::filesystem::path(std::u8string(path.begin(), path.end())));
  if (!input)
    throw foundation::ErrorException({foundation::ErrorCode::io, "cannot read weather CSV: " + path, {}});
  auto fields = [](const std::string& line) {
    std::vector<std::string> values;
    std::string value;
    bool quote = false;
    for (size_t i = 0; i < line.size(); ++i) {
      char c = line[i];
      if (c == '"') {
        if (quote && i + 1 < line.size() && line[i + 1] == '"') {
          value += '"';
          ++i;
        } else
          quote = !quote;
      } else if (c == ',' && !quote) {
        values.push_back(value);
        value.clear();
      } else if (c != '\r')
        value += c;
    }
    if (quote) throw std::invalid_argument("unterminated weather CSV quote");
    values.push_back(value);
    return values;
  };
  std::string line;
  if (!std::getline(input, line)) error("weather CSV is empty");
  if (line.size() >= 3 && static_cast<unsigned char>(line[0]) == 0xef) line.erase(0, 3);
  auto names = fields(line);
  std::set<std::string> unique;
  bool temperature = false, day = false;
  for (auto& name : names) {
    if (name == "temperature_degC") name = "temperature";
    if (!std::set<std::string>{"day", "date", "temperature", "radiation_mj_m2_day", "par_mj_m2_day",
                               "water_stress", "nitrogen_stress"}
             .contains(name) ||
        !unique.insert(name).second)
      error("unknown or duplicate weather CSV column: " + name);
    temperature |= name == "temperature";
    day |= name == "day";
  }
  if (!temperature || !day) error("weather CSV requires day and temperature_degC columns");
  Json rows = Json::array();
  while (std::getline(input, line)) {
    if (line.empty() || line == "\r") continue;
    auto values = fields(line);
    if (values.size() != names.size()) error("weather CSV column count mismatch");
    Json row = Json::object();
    for (size_t k = 0; k < names.size(); ++k) {
      if (names[k] == "date") {
        row[names[k]] = values[k];
        continue;
      }
      char* end = nullptr;
      double value = std::strtod(values[k].c_str(), &end);
      if (values[k].empty() || end != values[k].c_str() + values[k].size() || !std::isfinite(value))
        error("weather CSV invalid number in " + names[k]);
      row[names[k]] = value;
    }
    if (row["day"].get<double>() != static_cast<double>(rows.size() + 1))
      error("weather CSV day must be consecutive integers starting at1");
    if (row["temperature"].get<double>() < -30 || row["temperature"].get<double>() > 60)
      error("weather temperature outside-30..60C");
    for (const char* key : {"water_stress", "nitrogen_stress"})
      if (row.contains(key) && (row[key].get<double>() < 0 || row[key].get<double>() > 1))
        error("weather stress index must be0..1");
    for (const char* key : {"radiation_mj_m2_day", "par_mj_m2_day"})
      if (row.contains(key) && row[key].get<double>() < 0) error("weather radiation must be nonnegative");
    rows.push_back(row);
    if (rows.size() > 5000) error("weather CSV exceeds5000day safety guard");
  }
  if (rows.empty()) error("weather CSV has no data rows");
  return rows;
}
uint64_t read_memory_budget_v1(const Json& spec, uint64_t fallback) {
  const auto budget = unsigned_run_value(spec, "memory_budget_bytes", fallback);
  if (budget < 1024)
    run_error("/memory_budget_bytes", "must be at least 1024 bytes");
  return budget;
}
void prepare_versioned_run_spec(Json& spec) {
  check_finite(spec);
  (void)unsigned_run_value(spec, "seed", 42);
  (void)read_memory_budget_v1(spec, 512ull * 1024 * 1024);
  const auto& version = spec.at("run_spec_version");
  if (!version.is_number_integer() || (version != 1 && version != 2))
    run_error("/run_spec_version", "expected integer version 1 or 2");
  check_run_spec_schema(spec);
  check_evidence_pointers(spec);
  const auto& profiles = model_profile_schema().at("x-cropsim-profiles");
  auto selected = spec.value("variant", std::string("B"));
  if (spec.contains("model_profile")) {
    const auto& profile = spec.at("model_profile");
    if (!profile.at("version").is_number_integer()) run_error("/model_profile/version", "expected an integer");
    const auto& variant = profiles.at(profile.at("id").get<std::string>()).at("variant").get_ref<const std::string&>();
    if (spec.contains("variant") && variant != selected)
      run_error("/variant", "base variant conflicts with /model_profile");
    selected = variant;
    // Profile version 2 (plausibility-fixed models) exists only for the single-plant F/B/S profiles.
    {
      const auto& versions = profiles.at(profile.at("id").get<std::string>()).at("versions");
      if (std::find(versions.begin(), versions.end(), profile.at("version")) == versions.end())
        run_error("/model_profile/version", versions.size() == 1 && versions[0] == 1
                                                ? "this profile is available as version 1 only"
                                                : "this profile is not available as version " + profile.at("version").dump());
    }
  } else {
    // A versioned run specification without a model profile selects the current (version 2) model of the
    // chosen base variant. Pin {"id": ..., "version": 1} to reproduce the frozen baseline models.
    for (auto it = profiles.begin(); it != profiles.end(); ++it)
      if (it.value().at("variant") == selected && it.value().at("versions").back() >= 2) {
        spec["model_profile"] = {{"id", it.key()}, {"version", it.value().at("versions").back()}};
        break;
      }
  }
  spec["variant"] = selected;

  if (!spec.contains("environment")) return;
  auto& env = spec.at("environment");
  const auto mode = env.value("mode", std::string("constant"));
  if (mode == "synthetic_season") {
    const double mean = env.value("temperature", 20.);
    const double amplitude = std::abs(env.value("amplitude", 8.));
    if (mean - amplitude < -30 || mean + amplitude > 60)
      run_error("/environment/amplitude", "synthetic season must stay within -30..60 degC");
  }
  if (mode != "weather_file") return;
  if (!env.contains("daily_weather")) {
    try {
      env["daily_weather"] = read_weather_csv(env.at("weather_file").get<std::string>());
    } catch (const foundation::ErrorException& cause) {
      throw foundation::ErrorException(
          {cause.error().code, "run spec /environment/weather_file: " + cause.error().message, {}});
    } catch (const std::invalid_argument& cause) {
      run_error("/environment/weather_file", cause.what());
    }
    // CSV parsing represents all numeric columns as doubles. Persist calendar day labels as integers.
    auto& rows = env.at("daily_weather");
    for (size_t i = 0; i < rows.size(); ++i) rows[i]["day"] = i + 1;
    check_finite(rows, Json::json_pointer("/environment/daily_weather"));
    check_run_spec_schema(spec);
  }
  const auto& rows = env.at("daily_weather");
  for (size_t i = 0; i < rows.size(); ++i)
    if (rows[i].at("day").get<double>() != static_cast<double>(i + 1))
      run_error("/environment/daily_weather/" + std::to_string(i) + "/day",
                "expected consecutive days beginning at 1");
  const Json hash = hash128(rows.dump());
  if (env.contains("weather_hash") && hash != env.at("weather_hash"))
    run_error("/environment/weather_hash", "does not match the embedded weather rows");
  env["weather_hash"] = hash;
}
void validate_run_clock_v1(const std::string& crop, const std::string& clock) {
  if (clock == "fixed_daily_rate" ||
      (crop == "tomato" && (clock == "tomato_log_rate" || clock == "thermal_time_base4")) ||
      (crop == "maize" && clock == "maize_apsim_bilinear") ||
      (crop == "potato" && clock == "potato_linear_base0"))
    return;
  run_error("/clock", "resolved leaf clock " + clock + " is unsupported for crop " + crop);
}
void validate_forcing_horizon_v1(const Json& env, int requested_day) {
  for (const auto* field : {"daily_weather", "daily_temperature"})
    if (env.contains(field) && env.at(field).size() < static_cast<size_t>(requested_day))
      run_error(std::string("/environment/") + field,
                "forcing covers through day " + std::to_string(env.at(field).size()) +
                    "; requires day " + std::to_string(requested_day));
}
Json describe_forcing_v1(const Json& env, bool dry_matter_enabled) {
  const auto mode = env.value("mode", std::string("constant"));
  const bool weather = env.contains("daily_weather");
  const bool temperature_schedule = env.contains("daily_temperature");
  Json forcing = {{"mode", mode},
                  {"temperature_basis", "daily_mean_degC"},
                  {"temperature_source", weather ? "daily_weather" : temperature_schedule ? "daily_temperature"
                                                     : mode == "synthetic_season"             ? "synthetic_season"
                                                     : env.contains("temperature")           ? "temperature"
                                                                                             : "default_temperature"},
                  {"initial_temperature_degC", env.value("temperature", 20.)},
                  {"stress",
                   {{"combination", "minimum"},
                    {"water_fallback", env.value("water_stress", 1.)},
                    {"nitrogen_fallback", env.value("nitrogen_stress", 1.)}}},
                  {"radiation", {{"active", dry_matter_enabled}}}};
  if (weather) {
    forcing["schedule_coverage_days"] = env.at("daily_weather").size();
    forcing["weather_hash"] = env.at("weather_hash");
  } else if (temperature_schedule) {
    forcing["schedule_coverage_days"] = env.at("daily_temperature").size();
  }
  if (mode == "synthetic_season")
    forcing["synthetic_season"] = {{"amplitude_degC", env.value("amplitude", 8.)},
                                  {"phase_day", env.value("peak_day", 90.)}};
  if (dry_matter_enabled) {
    auto& radiation = forcing.at("radiation");
    radiation["fallback_basis"] = radiation_basis(env);
    if (radiation.at("fallback_basis") == "default_global_radiation")
      radiation["default_global_radiation_mj_m2_day"] = 15.;
    radiation["ground_area_m2"] = env.value("ground_area_m2", .4);
    if (weather) {
      auto daily = Json::array();
      for (const auto& row : env.at("daily_weather")) daily.push_back(radiation_basis(env, row));
      radiation["daily_basis"] = std::move(daily);
    }
  }
  return forcing;
}
Json validate_template(const Json& j) {
  auto errors = Json::array();
  try {
    nlohmann::json_schema::json_validator validator;
    validator.set_root_schema(Json::parse(embedded::crop_schema));
    validator.validate(j);
  } catch (const std::exception& e) {
    std::string message = e.what();
    auto value = message.find(" of ");
    auto suffix = message.find(" - ");
    std::string pointer = value != std::string::npos ? message.substr(3, value - 3) : "/";
    std::string reason = suffix != std::string::npos ? message.substr(suffix + 3) : message;
    errors.push_back({{"path", pointer}, {"message", reason}});
  }
  for (const auto* k : {"schema_version", "crop", "axes", "leaves", "phenology"})
    if (!j.contains(k))
      errors.push_back({{"path", std::string("/") + k}, {"message", "required section missing"}});
  if (j.contains("crop") && (!j["crop"].contains("id") || !j["crop"]["id"].is_string()))
    errors.push_back({{"path", "/crop/id"}, {"message", "crop id required"}});
  check_records(j, "", errors);
  return {{"valid", errors.empty()},
          {"errors", errors},
          {"warnings", Json::array({"Biological and geometric estimates retain E/D flags; outputs are "
                                    "simulated, not validated yield forecasts."})}};
}
void apply_override(Json& root, const std::string& key, const Json& value) {
  Json* node = &root;
  if (key.empty()) error("empty override path");
  if (key.front() == '/') {
    auto p = Json::json_pointer(key);
    if (!root.contains(p)) error("override path not found: " + key);
    root[p] = value;
    return;
  }
  size_t start = 0;
  while (start < key.size()) {
    size_t end = key.find('.', start);
    auto part = key.substr(start, end == std::string::npos ? key.size() - start : end - start);
    size_t open = part.find('[');
    if (open != std::string::npos) {
      auto name = part.substr(0, open), id = part.substr(open + 1, part.size() - open - 2);
      if (!node->contains(name) || !(*node)[name].is_array()) error("invalid selector: " + key);
      Json* selected = nullptr;
      for (auto& item : (*node)[name])
        if (item.value("id", std::string{}) == id) {
          selected = &item;
          break;
        }
      if (!selected) error("selector id not found: " + key);
      node = selected;
    } else {
      if (!node->contains(part)) error("override path not found: " + key);
      node = &(*node)[part];
    }
    if (end == std::string::npos) break;
    start = end + 1;
  }
  *node = value;
}
Json options(const Json& j) {
  return {{"crop", j.value("crop", Json::object())},
          {"options", j.value("options", Json::array())},
          {"scenario_options", j.value("scenario_options", Json::array())},
          {"variants", {"F", "B", "S"}},
          {"lifecycle", j.value("phenology", Json::object()).value("lifecycle", Json::object())}};
}
std::array<uint8_t, 16> hash128(const std::string& value) {
  auto h = XXH3_128bits(value.data(), value.size());
  std::array<uint8_t, 16> bytes{};
  for (unsigned i = 0; i < 8; ++i) {
    bytes[i] = static_cast<uint8_t>(h.low64 >> (i * 8));
    bytes[8 + i] = static_cast<uint8_t>(h.high64 >> (i * 8));
  }
  return bytes;
}
std::array<uint32_t, 4> philox(uint64_t seed, uint64_t stream, uint64_t counter) {
  std::array<uint32_t, 4> c{static_cast<uint32_t>(counter), static_cast<uint32_t>(counter >> 32),
                            static_cast<uint32_t>(stream), static_cast<uint32_t>(stream >> 32)};
  uint32_t k0 = static_cast<uint32_t>(seed), k1 = static_cast<uint32_t>(seed >> 32);
  for (int r = 0; r < 10; ++r) {
    uint64_t a = uint64_t{0xD2511F53u} * c[0], b = uint64_t{0xCD9E8D57u} * c[2];
    c = {static_cast<uint32_t>(b >> 32) ^ c[1] ^ k0, static_cast<uint32_t>(b),
         static_cast<uint32_t>(a >> 32) ^ c[3] ^ k1, static_cast<uint32_t>(a)};
    k0 += 0x9E3779B9u;
    k1 += 0xBB67AE85u;
  }
  return c;
}
double uniform(uint64_t seed, uint64_t stream, uint64_t counter) {
  return (static_cast<double>(philox(seed, stream, counter)[0]) + 0.5) / 4294967296.0;
}
double unit_scale(const std::string& u) {
  if (u == "m" || u == "g" || u == "d" || u == "1" || u == "count" || u == "degC") return 1;
  if (u == "cm") return .01;
  if (u == "mm") return .001;
  if (u == "kg") return 1000;
  if (u == "deg") return 3.14159265358979323846 / 180;
  error("unsupported conversion unit: " + u);
}
double clock_rate(const Json& c, double t, double rank) {
  auto p = c.value("parameters", Json::object());
  auto val = [&](const char* k, double d) {
    return p.contains(k) && p[k].contains("v") && p[k]["v"].is_number() ? p[k]["v"].get<double>() : d;
  };
  auto form = c.value("form", std::string("linear"));
  if (form == "log_rate")
    return t > 0 ? std::max(0., val("a", 0) + val("b", 0) * std::log(t) + val("c", 0) * rank) : 0;
  if (form == "table") {
    auto x = p.at("x").at("v").get<std::vector<double>>(), y = p.at("y").at("v").get<std::vector<double>>();
    if (x.size() != y.size() || x.empty()) error("invalid clock table");
    if (t <= x.front()) return y.front();
    for (size_t i = 1; i < x.size(); ++i)
      if (t <= x[i]) return y[i - 1] + (y[i] - y[i - 1]) * (t - x[i - 1]) / (x[i] - x[i - 1]);
    return y.back();
  }
  if (form == "beta") {
    double lo = val("base", 0), opt = val("optimum", 28), hi = val("ceiling", val("maximum", 40));
    if (t <= lo || t >= hi) return 0;
    double a = (opt - lo) / (hi - opt);
    return ((hi - t) / (hi - opt)) * std::pow((t - lo) / (opt - lo), a);
  }
  return std::max(0., std::min(t, val("ceiling", 100)) - val("base", 0));
}
void write_json(const std::filesystem::path& p, const Json& j) {
  std::ofstream f(p, std::ios::binary);
  if (!f) throw foundation::ErrorException({foundation::ErrorCode::io, "cannot write " + p.string(), {}});
  f << j.dump(2);
  if (!f) throw std::runtime_error("output write failed");
}
} // namespace cropsim::sim
