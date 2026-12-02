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
namespace cropsim::sim {
namespace {
[[noreturn]] void error(const std::string& text) {
  throw foundation::ErrorException({foundation::ErrorCode::validation, text, {}});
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
