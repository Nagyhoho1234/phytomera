// Dates, astronomy (pcse.util.astro / daylength) and Penman reference evapotranspiration (pcse.util.penman).
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <stdexcept>

#include "cropsim/yield/wofost/params.hpp"
#include "cropsim/yield/wofost/weather.hpp"

namespace cropsim::yield::wofost {
namespace {
constexpr double kPi = 3.14159265358979323846;

// days since 1970-01-01 of a proleptic Gregorian civil date (H. Hinnant's days_from_civil)
long days_from_civil(int y, int m, int d) {
  y -= m <= 2;
  const long era = (y >= 0 ? y : y - 399) / 400;
  const long yoe = y - era * 400;
  const long doy = (153L * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
  const long doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  return era * 146097 + doe - 719468;
}

double limit(double vmin, double vmax, double v) {  // pcse.util.limit
  if (vmin > vmax) throw std::runtime_error("limit: min larger than max");
  if (v < vmin) return vmin;
  if (v < vmax) return v;
  return vmax;
}
}  // namespace

long Date::serial() const { return days_from_civil(y, m, d); }
int Date::doy() const { return static_cast<int>(serial() - days_from_civil(y, 1, 1)) + 1; }
std::string Date::iso() const {
  char b[16];
  std::snprintf(b, sizeof b, "%04d-%02d-%02d", y, m, d);
  return b;
}
Date Date::from_serial(long z) {
  z += 719468;
  const long era = (z >= 0 ? z : z - 146096) / 146097;
  const long doe = z - era * 146097;
  const long yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
  const long yy = yoe + era * 400;
  const long doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
  const long mp = (5 * doy + 2) / 153;
  Date r;
  r.d = static_cast<int>(doy - (153 * mp + 2) / 5 + 1);
  r.m = static_cast<int>(mp < 10 ? mp + 3 : mp - 9);
  r.y = static_cast<int>(yy + (r.m <= 2));
  return r;
}
Date Date::parse(const std::string& s) {
  Date r;
  if (s.size() < 10 || std::sscanf(s.c_str(), "%d-%d-%d", &r.y, &r.m, &r.d) != 3 || r.m < 1 || r.m > 12 || r.d < 1 || r.d > 31)
    throw std::invalid_argument("bad ISO date '" + s + "'");
  if (!(Date::from_serial(r.serial()) == r)) throw std::invalid_argument("not a calendar date '" + s + "'");
  return r;
}

// pcse.util.daylength
double daylength(const Date& day, double lat, double angle) {
  if (std::abs(lat) > 90.0) throw std::runtime_error("Latitude not between -90 and 90");
  const double rad = kPi / 180.0;
  const double iday = static_cast<double>(day.doy());
  const double dec = -std::asin(std::sin(23.45 * rad) * std::cos(2.0 * kPi * (iday + 10.0) / 365.0));
  const double sinld = std::sin(rad * lat) * std::sin(dec);
  const double cosld = std::cos(rad * lat) * std::cos(dec);
  const double aob = (-std::sin(angle * rad) + sinld) / cosld;
  if (std::abs(aob) <= 1.0) return 12.0 * (1.0 + 2.0 * std::asin(aob) / kPi);
  return aob > 1.0 ? 24.0 : 0.0;
}

// pcse.util.astro
AstroResult astro(const Date& day, double lat, double avrad) {
  if (std::abs(lat) > 90.0) throw std::runtime_error("Latitude not between -90 and 90");
  const double rad = kPi / 180.0;
  const double angle = -4.0;
  const double iday = static_cast<double>(day.doy());
  const double dec = -std::asin(std::sin(23.45 * rad) * std::cos(2.0 * kPi * (iday + 10.0) / 365.0));
  const double sc = 1370.0 * (1.0 + 0.033 * std::cos(2.0 * kPi * iday / 365.0));
  const double sinld = std::sin(rad * lat) * std::sin(dec);
  const double cosld = std::cos(rad * lat) * std::cos(dec);
  const double aob = sinld / cosld;
  double dayl, dsinb, dsinbe;
  if (std::abs(aob) <= 1.0) {
    dayl = 12.0 * (1.0 + 2.0 * std::asin(aob) / kPi);
    dsinb = 3600.0 * (dayl * sinld + 24.0 * cosld * std::sqrt(1.0 - aob * aob) / kPi);
    dsinbe = 3600.0 * (dayl * (sinld + 0.4 * (sinld * sinld + cosld * cosld * 0.5)) +
                       12.0 * cosld * (2.0 + 3.0 * 0.4 * sinld) * std::sqrt(1.0 - aob * aob) / kPi);
  } else {
    dayl = aob > 1.0 ? 24.0 : 0.0;
    dsinb = 3600.0 * (dayl * sinld);
    dsinbe = 3600.0 * (dayl * (sinld + 0.4 * (sinld * sinld + cosld * cosld * 0.5)));
  }
  const double aob_corr = (-std::sin(angle * rad) + sinld) / cosld;
  double daylp;
  if (std::abs(aob_corr) <= 1.0) daylp = 12.0 * (1.0 + 2.0 * std::asin(aob_corr) / kPi);
  else daylp = aob_corr > 1.0 ? 24.0 : 0.0;
  const double angot = sc * dsinb;
  const double atmtr = dayl > 0.0 ? avrad / angot : 0.0;
  double frdif;
  if (atmtr > 0.75) frdif = 0.23;
  else if (atmtr > 0.35) frdif = 1.33 - 1.46 * atmtr;
  else if (atmtr > 0.07) frdif = 1.0 - 2.3 * (atmtr - 0.07) * (atmtr - 0.07);
  else frdif = 1.0;
  const double difpp = frdif * atmtr * 0.5 * sc;
  return {dayl, daylp, sinld, cosld, difpp, atmtr, dsinbe, angot};
}

// pcse.util.penman (E0 open water, ES0 bare soil, ET0 reference crop), mm d-1
PenmanResult penman(const Date& day, const Site& site, double tmin, double tmax, double avrad, double vap,
                    double wind2) {
  const double psycon = 0.67, refcfw = 0.05, refcfs = 0.15, refcfc = 0.25;
  const double lhvap = 2.45e6, stbc = 5.670373e-8 * 24 * 60 * 60;
  const double tmpa = (tmin + tmax) / 2.0;
  const double tdif = tmax - tmin;
  const double bu = 0.54 + 0.35 * limit(0.0, 1.0, (tdif - 12.0) / 4.0);
  const double pbar = 1013.0 * std::exp(-0.034 * site.elev / (tmpa + 273.0));
  const double gamma = psycon * pbar / 1013.0;
  const double svap = 6.10588 * std::exp(17.32491 * tmpa / (tmpa + 238.102));
  const double delta = 238.102 * 17.32491 * svap / ((tmpa + 238.102) * (tmpa + 238.102));
  vap = std::min(vap, svap);
  const AstroResult r = astro(day, site.lat, avrad);
  const double relssd = limit(0.0, 1.0, (r.atmtr - std::abs(site.angst_a)) / std::abs(site.angst_b));
  const double rb = stbc * std::pow(tmpa + 273.0, 4) * (0.56 - 0.079 * std::sqrt(vap)) * (0.1 + 0.9 * relssd);
  const double rnw = (avrad * (1.0 - refcfw) - rb) / lhvap;
  const double rns = (avrad * (1.0 - refcfs) - rb) / lhvap;
  const double rnc = (avrad * (1.0 - refcfc) - rb) / lhvap;
  const double ea = 0.26 * std::max(0.0, svap - vap) * (0.5 + bu * wind2);
  const double eac = 0.26 * std::max(0.0, svap - vap) * (1.0 + bu * wind2);
  double e0 = (delta * rnw + gamma * ea) / (delta + gamma);
  double es0 = (delta * rns + gamma * ea) / (delta + gamma);
  double et0 = (delta * rnc + gamma * eac) / (delta + gamma);
  return {std::max(0.0, e0), std::max(0.0, es0), std::max(0.0, et0)};
}

// pcse.util.penman_monteith (FAO-56 reference crop ET0, mm d-1); vap in hPa
double penman_monteith(const Date& day, const Site& site, double tmin, double tmax, double avrad, double vap,
                       double wind2) {
  const double psycon = 0.665, refcfc = 0.23, cres = 70.0, lhvap = 2.45e6, stbc = 4.903e-3, g = 0.0;
  const double tmpa = (tmin + tmax) / 2.0;
  vap = vap / 10.0;  // hPa -> kPa
  const double t = 293.0;
  const double patm = 101.3 * std::pow((t - (0.0065 * site.elev)) / t, 5.26);
  const double gamma = psycon * patm * 1.0e-3;
  auto svp = [](double temp) { return 0.6108 * std::exp((17.27 * temp) / (237.3 + temp)); };
  const double delta = (4098.0 * svp(tmpa)) / std::pow(tmpa + 237.3, 2);
  const double svap = (svp(tmax) + svp(tmin)) / 2.0;
  vap = std::min(vap, svap);
  const double stb_tmax = stbc * std::pow(tmax + 273.16, 4);
  const double stb_tmin = stbc * std::pow(tmin + 273.16, 4);
  const double rnl_tmp = ((stb_tmax + stb_tmin) / 2.0) * (0.34 - 0.14 * std::sqrt(vap));
  const AstroResult r = astro(day, site.lat, avrad);
  const double cskyrad = (0.75 + (2e-05 * site.elev)) * r.angot;
  if (!(cskyrad > 0)) return 0.0;
  const double rnl = rnl_tmp * (1.35 * (avrad / cskyrad) - 0.35);
  const double rn = ((1 - refcfc) * avrad - rnl) / lhvap;
  const double ea = (900.0 / (tmpa + 273)) * wind2 * (svap - vap);
  const double mgamma = gamma * (1.0 + (cres / 208.0 * wind2));
  return std::max(0.0, (delta * (rn - g)) / (delta + mgamma) + (gamma * ea) / (delta + mgamma));
}

// PCSE reference_ET with the default ETMODEL "PM": E0 and ES0 from Penman, ET0 from Penman-Monteith.
void fill_penman(std::vector<DailyWeather>& rows, const Site& site) {
  for (auto& w : rows) {
    if (w.e0 >= 0 && w.es0 >= 0 && w.et0 >= 0) continue;
    const auto p = penman(w.date, site, w.tmin, w.tmax, w.irrad, w.vap, w.wind);
    w.e0 = p.e0 / 10.0;
    w.es0 = p.es0 / 10.0;
    w.et0 = penman_monteith(w.date, site, w.tmin, w.tmax, w.irrad, w.vap, w.wind) / 10.0;
  }
}

// ---- AFGEN (pcse.util.Afgen) ---------------------------------------------------------------------------------------
Afgen::Afgen(const std::vector<double>& flat) {
  if (flat.size() % 2 != 0) throw std::invalid_argument("AFGEN table needs an even number of values");
  std::vector<double> xs, ys;
  for (std::size_t i = 0; i + 1 < flat.size(); i += 2) {
    xs.push_back(flat[i]);
    ys.push_back(flat[i + 1]);
  }
  // PCSE _check_x_ascending: keep the first point and every later point whose x is larger than its predecessor's;
  // padding zeros after the last real point fall out here.  More than one ordering break is an error.
  int breaks = 0;
  for (std::size_t i = 2; i < xs.size(); ++i)
    if ((xs[i] > xs[i - 1]) != (xs[i - 1] > xs[i - 2])) ++breaks;
  if (breaks > 1) throw std::invalid_argument("AFGEN x values not strictly ascending");
  if (xs.empty()) return;
  x_.push_back(xs[0]);
  y_.push_back(ys[0]);
  for (std::size_t i = 1; i < xs.size(); ++i)
    if (xs[i] > xs[i - 1]) {
      x_.push_back(xs[i]);
      y_.push_back(ys[i]);
    }
  for (std::size_t i = 0; i + 1 < x_.size(); ++i) slope_.push_back((y_[i + 1] - y_[i]) / (x_[i + 1] - x_[i]));
}

double Afgen::operator()(double x) const {
  if (x_.empty()) throw std::runtime_error("AFGEN table is empty");
  if (x <= x_.front()) return y_.front();
  if (x >= x_.back()) return y_.back();
  const auto i = static_cast<std::size_t>(std::lower_bound(x_.begin(), x_.end(), x) - x_.begin()) - 1;
  return y_[i] + slope_[i] * (x - x_[i]);
}

}  // namespace cropsim::yield::wofost
