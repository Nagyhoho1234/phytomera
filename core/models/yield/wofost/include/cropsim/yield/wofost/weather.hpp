// Calendar dates, daily weather record, astronomy and the Penman reference evapotranspiration.
#pragma once

#include <string>
#include <vector>

namespace cropsim::yield::wofost {

struct Date {
  int y = 1970, m = 1, d = 1;
  int doy() const;            // day of year, 1..366
  long serial() const;        // days since 1970-01-01
  std::string iso() const;    // YYYY-MM-DD
  static Date from_serial(long s);
  static Date parse(const std::string& iso);  // throws std::invalid_argument
  bool operator==(const Date& o) const { return y == o.y && m == o.m && d == o.d; }
  bool operator<(const Date& o) const { return serial() < o.serial(); }
};

// One day of driving weather in the PCSE units: irrad J m-2 d-1, vap hPa, wind 2 m m s-1, rain / e0 / es0 / et0 in cm d-1.
struct DailyWeather {
  Date date;
  double tmin = 0, tmax = 0, irrad = 0, vap = 0, wind = 0, rain = 0, e0 = 0, es0 = 0, et0 = 0;
  double temp() const { return (tmin + tmax) / 2.0; }   // PCSE engine: TEMP = (TMIN+TMAX)/2
  double dtemp() const { return (temp() + tmax) / 2.0; }  // PCSE engine: DTEMP = (TEMP+TMAX)/2
};

struct Site {
  double lat = 52.0, lon = 5.0, elev = 0.0;
  double angst_a = 0.29, angst_b = 0.49;  // PCSE weather-provider defaults (Angstrom A, B)
};

// pcse.util.astro
struct AstroResult { double dayl, daylp, sinld, cosld, difpp, atmtr, dsinbe, angot; };
AstroResult astro(const Date& day, double lat, double avrad);
// pcse.util.daylength (angle -4 degrees)
double daylength(const Date& day, double lat, double angle = -4.0);
// pcse.util.penman, in mm d-1 (callers divide by 10 for cm d-1).  avrad J m-2 d-1, vap hPa, wind2 m s-1.
struct PenmanResult { double e0, es0, et0; };
PenmanResult penman(const Date& day, const Site& site, double tmin, double tmax, double avrad, double vap, double wind2);

// pcse.util.penman_monteith (ET0, mm d-1)
double penman_monteith(const Date& day, const Site& site, double tmin, double tmax, double avrad, double vap, double wind2);
// Fill e0/es0 (Penman) and et0 (Penman-Monteith, the PCSE default) in cm d-1 where a row has e0 < 0 (not supplied).
void fill_penman(std::vector<DailyWeather>& rows, const Site& site);

}  // namespace cropsim::yield::wofost
