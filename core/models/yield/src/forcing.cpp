// Hourly forcing CSV v1 reader and daily-to-hourly disaggregation [D, YIELD_MODEL_Y_CHOICE.md section 6].
#include <algorithm>
#include <array>
#include <charconv>
#include <cstdio>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <stdexcept>

#include "cropsim/yield/io.hpp"

namespace cropsim::yield {
namespace {

[[noreturn]] void fail(const std::string& label, const std::string& msg) {
  throw std::invalid_argument(label + ": " + msg);
}

std::string trim(std::string s) {
  const auto b = s.find_first_not_of(" \t\r\n");
  if (b == std::string::npos) return {};
  const auto e = s.find_last_not_of(" \t\r\n");
  return s.substr(b, e - b + 1);
}

std::vector<std::string> split(const std::string& line) {
  std::vector<std::string> out;
  std::string cur;
  std::stringstream ss(line);
  while (std::getline(ss, cur, ',')) out.push_back(trim(cur));
  if (!line.empty() && line.back() == ',') out.emplace_back();
  return out;
}

// Days since 1970-01-01 for a proleptic Gregorian date (Howard Hinnant's algorithm).
long long days_from_civil(long long y, unsigned m, unsigned d) {
  y -= m <= 2;
  const long long era = (y >= 0 ? y : y - 399) / 400;
  const unsigned yoe = static_cast<unsigned>(y - era * 400);
  const unsigned doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
  const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  return era * 146097 + static_cast<long long>(doe) - 719468;
}

double parse_datetime(const std::string& s, const std::string& label, std::size_t row) {
  int y, mo, d, h = 0, mi = 0, se = 0;
  const char* c = s.c_str();
  int n = 0;
  if (std::sscanf(c, "%d-%d-%d%n", &y, &mo, &d, &n) < 3) fail(label, "row " + std::to_string(row) + ": bad datetime '" + s + "'");
  c += n;
  if (*c == 'T' || *c == ' ') {
    ++c;
    const int got = std::sscanf(c, "%d:%d:%d", &h, &mi, &se);
    if (got < 2) fail(label, "row " + std::to_string(row) + ": bad time of day in '" + s + "'");
  }
  if (mo < 1 || mo > 12 || d < 1 || d > 31 || h < 0 || h > 23 || mi < 0 || mi > 59 || se < 0 || se > 60)
    fail(label, "row " + std::to_string(row) + ": datetime out of range '" + s + "'");
  return static_cast<double>(days_from_civil(y, static_cast<unsigned>(mo), static_cast<unsigned>(d))) * 86400.0 +
         h * 3600.0 + mi * 60.0 + se;
}

double parse_number(const std::string& s, const std::string& label, std::size_t row, const std::string& col) {
  if (s.empty()) fail(label, "row " + std::to_string(row) + ": empty value in column " + col);
  double v = 0;
  const auto [ptr, ec] = std::from_chars(s.data(), s.data() + s.size(), v);
  if (ec != std::errc() || ptr != s.data() + s.size() || !std::isfinite(v))
    fail(label, "row " + std::to_string(row) + ": invalid number '" + s + "' in column " + col);
  return v;
}

}  // namespace

const HourlyForcing& ForcingSeries::at(double t, double* next_boundary) const {
  double tm = t, base = 0.0;
  if (cycle) {
    tm = std::fmod(t, span_s);
    base = t - tm;
  }
  auto it = std::upper_bound(t_s.begin(), t_s.end(), tm + 1e-9);
  const std::size_t idx = it == t_s.begin() ? 0 : static_cast<std::size_t>(it - t_s.begin()) - 1;
  if (next_boundary) {
    const double nxt = idx + 1 < t_s.size() ? t_s[idx + 1] : span_s;
    *next_boundary = base + nxt;
  }
  return v[idx];
}

ForcingSeries parse_forcing_csv(const std::string& text, const std::string& label) {
  ForcingSeries out;
  std::stringstream in(text);
  std::string line;
  std::vector<std::string> header;
  std::size_t lineno = 0, row = 0;
  int c_time = -1, c_t = -1, c_par = -1, c_abs = -1, c_glob = -1, c_co2 = -1, c_np = -1;
  double transmission = 0, par_per_j = 2.3;
  std::vector<double> times;
  while (std::getline(in, line)) {
    ++lineno;
    auto t = trim(line);
    if (t.empty()) continue;
    if (t[0] == '#') {
      const auto body = trim(t.substr(1));
      const auto colon = body.find(':');
      if (colon != std::string::npos) out.meta[trim(body.substr(0, colon))] = trim(body.substr(colon + 1));
      continue;
    }
    if (header.empty()) {
      header = split(t);
      for (std::size_t i = 0; i < header.size(); ++i) {
        const auto& h = header[i];
        if (h == "datetime_local") c_time = static_cast<int>(i);
        else if (h == "t_canopy_degC" || h == "t_air_degC") c_t = static_cast<int>(i);
        else if (h == "par_above_canopy_umol_m2_s") c_par = static_cast<int>(i);
        else if (h == "par_canopy_absorbed_umol_m2_s") c_abs = static_cast<int>(i);
        else if (h == "global_rad_out_w_m2") c_glob = static_cast<int>(i);
        else if (h == "co2_ppm") c_co2 = static_cast<int>(i);
        else if (h == "n_plants_m2") c_np = static_cast<int>(i);  // optional stem/plant density column [D]
      }
      if (c_time < 0) fail(label, "missing column datetime_local");
      if (c_t < 0) fail(label, "missing column t_canopy_degC (or t_air_degC)");
      if (c_co2 < 0) fail(label, "missing column co2_ppm");
      if (c_par < 0 && c_abs < 0 && c_glob < 0)
        fail(label, "missing PAR column (par_above_canopy_umol_m2_s, par_canopy_absorbed_umol_m2_s or global_rad_out_w_m2)");
      if (c_glob >= 0 && c_par < 0 && c_abs < 0) {
        if (!out.meta.count("transmission")) fail(label, "global_rad_out_w_m2 needs a '# transmission:' header line");
        transmission = std::stod(out.meta.at("transmission"));
        if (out.meta.count("par_umol_per_J")) par_per_j = std::stod(out.meta.at("par_umol_per_J"));
      }
      continue;
    }
    ++row;
    const auto cells = split(t);
    if (cells.size() < header.size()) fail(label, "row " + std::to_string(row) + " (line " + std::to_string(lineno) + "): too few columns");
    const double ts = parse_datetime(cells[static_cast<std::size_t>(c_time)], label, row);
    if (!times.empty() && !(ts > times.back()))
      fail(label, "row " + std::to_string(row) + ": datetime_local is not strictly increasing");
    times.push_back(ts);
    HourlyForcing f;
    f.t_can = parse_number(cells[static_cast<std::size_t>(c_t)], label, row, header[static_cast<std::size_t>(c_t)]);
    f.co2 = parse_number(cells[static_cast<std::size_t>(c_co2)], label, row, "co2_ppm");
    if (c_par >= 0) {
      f.par = parse_number(cells[static_cast<std::size_t>(c_par)], label, row, "par_above_canopy_umol_m2_s");
    } else if (c_abs >= 0) {
      f.par = parse_number(cells[static_cast<std::size_t>(c_abs)], label, row, "par_canopy_absorbed_umol_m2_s");
      f.par_is_absorbed = true;
    } else {
      // Eq. 9.19 [M02 pp. 252-253]: PAR_Gh = tau_Gh * eta_Glob_PAR * I_Glob
      f.par = transmission * par_per_j *
              parse_number(cells[static_cast<std::size_t>(c_glob)], label, row, "global_rad_out_w_m2");
    }
    if (c_np >= 0) {
      f.n_plants = parse_number(cells[static_cast<std::size_t>(c_np)], label, row, "n_plants_m2");
      if (f.n_plants < 0) fail(label, "row " + std::to_string(row) + ": negative n_plants_m2");
    }
    if (f.par < 0) fail(label, "row " + std::to_string(row) + ": negative PAR");
    if (f.co2 <= 0) fail(label, "row " + std::to_string(row) + ": co2_ppm must be positive");
    out.v.push_back(f);
  }
  if (header.empty()) fail(label, "no header row");
  if (times.size() < 1) fail(label, "no data rows");
  const double t0 = times.front();
  out.t_s.reserve(times.size());
  for (double t : times) out.t_s.push_back(t - t0);
  const double last_dt = times.size() > 1 ? times[times.size() - 1] - times[times.size() - 2] : 3600.0;
  out.span_s = out.t_s.back() + last_dt;
  out.cycle = out.meta.count("cycle") && (out.meta.at("cycle") == "true" || out.meta.at("cycle") == "1");
  return out;
}

ForcingSeries read_forcing_csv(const std::string& path) {
  std::ifstream f(std::filesystem::path(std::u8string(path.begin(), path.end())), std::ios::binary);
  if (!f) throw std::invalid_argument("cannot read forcing file: " + path);
  std::ostringstream ss;
  ss << f.rdbuf();
  return parse_forcing_csv(ss.str(), path);
}

ForcingSeries disaggregate_daily(const std::vector<DailyRow>& rows, double day_length_h, double transmission) {
  // [D] sine T path (max 14:00, min 02:00 local solar) between tmin and tmax; half-sine PAR between
  // 12 - L/2 and 12 + L/2 scaled to conserve the daily global radiation; constant CO2.  Hourly rows.
  if (rows.empty()) throw std::invalid_argument("daily weather: no rows");
  if (!(day_length_h > 0 && day_length_h <= 24)) throw std::invalid_argument("daily weather: bad day length");
  const double pi = 3.14159265358979323846;
  ForcingSeries out;
  const double par_per_j = 2.3;  // umol photons J-1, Eq. 9.19 [M02 p. 269 Table 9.1]
  for (std::size_t d = 0; d < rows.size(); ++d) {
    const auto& r = rows[d];
    if (!(r.tmax >= r.tmin)) throw std::invalid_argument("daily weather: tmax < tmin in row " + std::to_string(d + 1));
    std::array<double, 24> shape{};
    double sum = 0;
    for (int h = 0; h < 24; ++h) {
      const double mid = h + 0.5, start = 12.0 - day_length_h / 2.0;
      shape[h] = (mid > start && mid < start + day_length_h) ? std::sin(pi * (mid - start) / day_length_h) : 0.0;
      sum += shape[h];
    }
    const double par_total = r.rad_mj_m2_d * 1e6 * transmission * par_per_j;  // umol m-2 d-1
    for (int h = 0; h < 24; ++h) {
      HourlyForcing f;
      f.t_can = 0.5 * (r.tmax + r.tmin) + 0.5 * (r.tmax - r.tmin) * std::cos(2.0 * pi * (h + 0.5 - 14.0) / 24.0);
      f.par = sum > 0 ? par_total * shape[h] / sum / 3600.0 : 0.0;
      f.co2 = r.co2_ppm;
      out.t_s.push_back((static_cast<double>(d) * 24 + h) * 3600.0);
      out.v.push_back(f);
    }
  }
  out.span_s = rows.size() * 86400.0;
  out.meta["disaggregation"] = "sine T (max 14:00), half-sine PAR over day length, constant CO2 [D]";
  return out;
}

}  // namespace cropsim::yield
