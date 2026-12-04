// Forcing CSV reader, PCSE reference-case reader, frame CSV/JSON output.
#include "cropsim/yield/wofost/io.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <set>
#include <sstream>
#include <stdexcept>

#include <nlohmann/json.hpp>
#include <yaml-cpp/yaml.h>

namespace cropsim::yield::wofost {
namespace {

std::string read_all(const std::string& path) {
  std::ifstream f(std::filesystem::path(std::u8string(path.begin(), path.end())), std::ios::binary);
  if (!f) throw std::invalid_argument("cannot read file: " + path);
  std::ostringstream ss;
  ss << f.rdbuf();
  return ss.str();
}

std::string trim(std::string s) {
  const auto ws = [](unsigned char c) { return std::isspace(c) != 0; };
  while (!s.empty() && ws(static_cast<unsigned char>(s.back()))) s.pop_back();
  std::size_t i = 0;
  while (i < s.size() && ws(static_cast<unsigned char>(s[i]))) ++i;
  return s.substr(i);
}

std::vector<std::string> split(const std::string& s, char sep) {
  std::vector<std::string> out;
  std::string cur;
  for (char c : s) {
    if (c == sep) {
      out.push_back(trim(cur));
      cur.clear();
    } else {
      cur += c;
    }
  }
  out.push_back(trim(cur));
  return out;
}

double parse_number(const std::string& s, const std::string& what) {
  if (s.empty()) throw std::invalid_argument(what + ": empty value");
  char* end = nullptr;
  const double v = std::strtod(s.c_str(), &end);
  if (end == s.c_str() || *end != '\0') throw std::invalid_argument(what + ": not a number '" + s + "'");
  if (!std::isfinite(v)) throw std::invalid_argument(what + ": non-finite value '" + s + "'");
  return v;
}

}  // namespace

ForcingFile read_forcing_csv(const std::string& path) { return parse_forcing_csv(read_all(path), path); }

ForcingFile parse_forcing_csv(const std::string& text, const std::string& label) {
  ForcingFile out;
  std::istringstream in(text);
  std::string line;
  std::vector<std::string> cols;
  int lineno = 0;
  std::map<std::string, int> idx;
  while (std::getline(in, line)) {
    ++lineno;
    if (!line.empty() && line.back() == '\r') line.pop_back();
    if (trim(line).empty()) continue;
    if (line[0] == '#') {
      const auto body = trim(line.substr(1));
      const auto colon = body.find(':');
      if (colon != std::string::npos) out.meta[trim(body.substr(0, colon))] = trim(body.substr(colon + 1));
      continue;
    }
    if (cols.empty()) {
      cols = split(line, ',');
      for (std::size_t i = 0; i < cols.size(); ++i) idx[cols[i]] = static_cast<int>(i);
      for (const char* req : {"date", "tmin_degC", "tmax_degC", "irrad_MJ_m2_d", "vap_hPa", "wind2m_m_s", "rain_mm"})
        if (!idx.count(req))
          throw std::invalid_argument(label + ": missing column '" + req +
                                      "' (expected units: degC, MJ m-2 d-1, hPa, m s-1 at 2 m, mm)");
      static const std::set<std::string> known{"date", "tmin_degC", "tmax_degC", "irrad_MJ_m2_d", "vap_hPa",
                                               "wind2m_m_s", "rain_mm", "e0_mm", "es0_mm", "et0_mm", "co2_ppm"};
      for (const auto& c : cols)
        if (!known.count(c)) throw std::invalid_argument(label + ": unknown column '" + c + "'");
      continue;
    }
    const auto f = split(line, ',');
    const std::string where = label + ":" + std::to_string(lineno);
    if (f.size() != cols.size()) throw std::invalid_argument(where + ": expected " + std::to_string(cols.size()) + " fields");
    auto num = [&](const char* name) { return parse_number(f[static_cast<std::size_t>(idx.at(name))], where + " " + name); };
    DailyWeather w;
    w.date = Date::parse(f[static_cast<std::size_t>(idx.at("date"))]);
    w.tmin = num("tmin_degC");
    w.tmax = num("tmax_degC");
    w.irrad = num("irrad_MJ_m2_d") * 1.0e6;  // MJ m-2 d-1 -> J m-2 d-1
    w.vap = num("vap_hPa");
    w.wind = num("wind2m_m_s");
    w.rain = num("rain_mm") / 10.0;  // mm -> cm
    w.e0 = idx.count("e0_mm") ? num("e0_mm") / 10.0 : -1.0;
    w.es0 = idx.count("es0_mm") ? num("es0_mm") / 10.0 : -1.0;
    w.et0 = idx.count("et0_mm") ? num("et0_mm") / 10.0 : -1.0;
    if (w.tmax < w.tmin) throw std::invalid_argument(where + ": tmax below tmin");
    if (w.irrad < 0 || w.rain < 0 || w.wind < 0 || w.vap < 0) throw std::invalid_argument(where + ": negative radiation, rain, wind or vapour pressure");
    if (w.tmin < -60 || w.tmax > 65) throw std::invalid_argument(where + ": temperature outside -60..65 degC (wrong units?)");
    if (w.irrad > 45.0e6) throw std::invalid_argument(where + ": radiation above 45 MJ m-2 d-1 (wrong units?)");
    if (!out.rows.empty() && w.date.serial() != out.rows.back().date.serial() + 1)
      throw std::invalid_argument(where + ": dates must be consecutive days (non-monotone or gap at " + w.date.iso() + ")");
    if (idx.count("co2_ppm") && !out.co2_ppm) out.co2_ppm = num("co2_ppm");
    out.rows.push_back(w);
  }
  if (cols.empty()) throw std::invalid_argument(label + ": no header row");
  if (out.rows.empty()) throw std::invalid_argument(label + ": no data rows");
  auto meta_num = [&](const char* k, bool required, double dflt) {
    auto it = out.meta.find(k);
    if (it == out.meta.end()) {
      if (required) throw std::invalid_argument(label + ": header line '# " + k + ": <value>' is required");
      return dflt;
    }
    return parse_number(it->second, label + " header " + k);
  };
  out.site.lat = meta_num("lat", true, 0);
  out.site.lon = meta_num("lon", false, 0);
  out.site.elev = meta_num("elev", false, 0);
  if (std::abs(out.site.lat) > 90) throw std::invalid_argument(label + ": latitude outside -90..90");
  out.site.angst_a = meta_num("angstrom_a", false, 0.29);
  out.site.angst_b = meta_num("angstrom_b", false, 0.49);
  fill_penman(out.rows, out.site);
  return out;
}

// ---- PCSE reference case ---------------------------------------------------------------------------------------
PcseCase load_pcse_case(const std::string& path) {
  YAML::Node root = YAML::Load(read_all(path));  // not LoadFile: the project path may hold non-ASCII characters
  PcseCase c;
  c.path = path;
  c.params.id = std::filesystem::path(std::u8string(path.begin(), path.end())).stem().string();
  // crop calendar
  const auto am = root["AgroManagement"][0];
  const auto start_key = am.begin()->first.as<std::string>();
  const auto cc = am.begin()->second["CropCalendar"];
  c.crop_name = cc["crop_name"].as<std::string>();
  c.params.crop_kind = c.crop_name;
  const auto st = cc["crop_start_type"].as<std::string>();
  c.cfg.start_type = st == "sowing" ? StartType::Sowing : StartType::Emergence;
  const auto et = cc["crop_end_type"].as<std::string>();
  c.cfg.end_type = et == "maturity" ? EndType::Maturity : (et == "harvest" ? EndType::Harvest : EndType::Earliest);
  c.cfg.start_date = Date::parse(cc["crop_start_date"].as<std::string>());
  if (cc["crop_end_date"] && !cc["crop_end_date"].IsNull()) c.cfg.end_date = Date::parse(cc["crop_end_date"].as<std::string>());
  c.cfg.max_duration = cc["max_duration"].as<int>();
  c.cfg.mode = path.find("waterlimited") != std::string::npos ? WaterMode::WLP_FD : WaterMode::PP;
  // parameters
  for (const auto& kv : root["ModelParameters"]) {
    const auto name = kv.first.as<std::string>();
    if (name == "CRPNAM") continue;
    std::vector<double> v;
    if (kv.second.IsSequence()) {
      for (const auto& x : kv.second) v.push_back(x.as<double>());
    } else {
      v.push_back(kv.second.as<double>());
    }
    apply_key(c.params, name, v);
    ParamProvenance pr;
    pr.name = name;
    pr.conf = "M-sw";
    pr.src = "pcse@cb2286e6:tests/test_data/wofost72/" + std::filesystem::path(std::u8string(path.begin(), path.end())).filename().string() + "#ModelParameters/" + name;
    c.params.provenance.push_back(pr);
  }
  if (c.params.co2) c.cfg.co2_ppm = *c.params.co2;
  // weather
  for (const auto& n : root["WeatherVariables"]) {
    DailyWeather w;
    w.date = Date::parse(n["DAY"].as<std::string>());
    w.tmin = n["TMIN"].as<double>();
    w.tmax = n["TMAX"].as<double>();
    w.irrad = n["IRRAD"].as<double>();
    w.vap = n["VAP"].as<double>();
    w.wind = n["WIND"].as<double>();
    w.rain = n["RAIN"].as<double>();
    w.e0 = n["E0"].as<double>();
    w.es0 = n["ES0"].as<double>();
    w.et0 = n["ET0"].as<double>();
    if (c.weather.empty()) {
      c.cfg.site.lat = n["LAT"].as<double>();
      c.cfg.site.lon = n["LON"].as<double>();
      c.cfg.site.elev = n["ELEV"].as<double>();
    }
    c.weather.push_back(w);
  }
  for (const auto& n : root["ModelResults"]) {
    PcseCase::Row r;
    for (const auto& kv : n) {
      const auto k = kv.first.as<std::string>();
      if (k == "DAY") r.date = Date::parse(kv.second.as<std::string>());
      else r.v[k] = kv.second.as<double>();
    }
    c.expected.push_back(std::move(r));
  }
  for (const auto& kv : root["Precision"]) c.precision[kv.first.as<std::string>()] = kv.second.as<double>();
  return c;
}

// ---- output ---------------------------------------------------------------------------------------------------
std::optional<double> frame_value(const DailyFrame& f, const std::string& n) {
  if (n == "DVS") return f.dvs;
  if (n == "LAI") return f.lai;
  if (n == "TAGP") return f.tagp;
  if (n == "TWSO") return f.twso;
  if (n == "TWLV") return f.twlv;
  if (n == "TWST") return f.twst;
  if (n == "TWRT") return f.twrt;
  if (n == "TRA") return f.tra;
  if (n == "RD") return f.rd;
  if (n == "SM") return f.sm;
  if (n == "WWLOW") return f.wwlow;
  if (n == "RFTRA") return f.rftra;
  if (n == "EVS") return f.evs;
  if (n == "W") return f.w;
  if (n == "WLOW") return f.wlow;
  return std::nullopt;
}

namespace {
struct Col { const char* name; double DailyFrame::* m; };
const Col kCols[] = {
    {"DVS", &DailyFrame::dvs}, {"TSUM", &DailyFrame::tsum}, {"LAI", &DailyFrame::lai}, {"TAGP", &DailyFrame::tagp},
    {"TWLV", &DailyFrame::twlv}, {"TWST", &DailyFrame::twst}, {"TWSO", &DailyFrame::twso}, {"TWRT", &DailyFrame::twrt},
    {"WLV", &DailyFrame::wlv}, {"WST", &DailyFrame::wst}, {"WSO", &DailyFrame::wso}, {"WRT", &DailyFrame::wrt},
    {"GASS", &DailyFrame::gass}, {"MRES", &DailyFrame::mres}, {"DMI", &DailyFrame::dmi},
    {"TRA", &DailyFrame::tra}, {"TRAMX", &DailyFrame::tramx}, {"RFTRA", &DailyFrame::rftra},
    {"RD", &DailyFrame::rd}, {"SM", &DailyFrame::sm}, {"W", &DailyFrame::w}, {"WLOW", &DailyFrame::wlow},
    {"WWLOW", &DailyFrame::wwlow}, {"EVS", &DailyFrame::evs}, {"RIN", &DailyFrame::rin}, {"PERC", &DailyFrame::perc},
    {"E0", &DailyFrame::e0}, {"ES0", &DailyFrame::es0}, {"ET0", &DailyFrame::et0}};
std::string num(double v) {
  char b[40];
  std::snprintf(b, sizeof b, "%.9g", v);
  return b;
}
}  // namespace

std::string frames_to_csv(const std::vector<DailyFrame>& frames) {
  std::string out = "date,stage";
  for (const auto& c : kCols) out += std::string(",") + c.name;
  out += "\n";
  for (const auto& f : frames) {
    out += f.date.iso() + "," + stage_name(f.stage);
    for (const auto& c : kCols) out += "," + num(f.*(c.m));
    out += "\n";
  }
  return out;
}

nlohmann::json frame_to_json(const DailyFrame& f) {
  nlohmann::json j;
  j["date"] = f.date.iso();
  j["day_index"] = f.day_index;
  j["stage"] = stage_name(f.stage);
  for (const auto& c : kCols) j[c.name] = f.*(c.m);
  return j;
}

}  // namespace cropsim::yield::wofost
