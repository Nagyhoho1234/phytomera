// Daily output frame and run summary of the WOFOST 7.2 engine.
#pragma once

#include <optional>
#include <string>

#include "cropsim/yield/wofost/weather.hpp"

namespace cropsim::yield::wofost {

enum class Stage { Emerging, Vegetative, Reproductive, Mature };
const char* stage_name(Stage s);

// One output day: states after the integration into this day plus the rates calculated for this day
// (PCSE writes its output after calc_rates).  Mass in kg ha-1, LAI in m2 m-2, water in cm.
struct DailyFrame {
  Date date;
  int day_index = 0;  // 0 = first simulated day
  Stage stage = Stage::Emerging;
  double dvs = 0, tsum = 0, tsume = 0;
  double lai = 0, laiexp = 0, laimax = 0, sai = 0, pai = 0;
  double wlv = 0, wst = 0, wso = 0, wrt = 0;                  // living organ dry weights
  double twlv = 0, twst = 0, twso = 0, twrt = 0, tagp = 0;    // totals incl. dead matter
  double fr = 0, fl = 0, fs = 0, fo = 0;
  double gass = 0, mres = 0, dmi = 0, admi = 0;               // kg ha-1 d-1 (CH2O for gass/mres)
  double tra = 0, tramx = 0, rftra = 1, evwmx = 0, evsmx = 0;  // cm d-1
  double rd = 0, sm = 0, w = 0, wlow = 0, wwlow = 0;
  double evs = 0, evw = 0, rin = 0, perc = 0, loss = 0, ss = 0;
  double e0 = 0, es0 = 0, et0 = 0;                            // weather used (cm d-1)
};

struct RunSummary {
  std::optional<Date> doe, doa, dom, dos, doh;  // emergence, anthesis, maturity, sowing, harvest
  std::string finish_type;                      // maturity | harvest | max_duration | weather_exhausted
  double laimax = 0, twso = 0, tagp = 0, twlv = 0, twst = 0, twrt = 0, hi = 0;
  double ctrat = 0, cevst = 0, gasst = 0, mrest = 0;
  // water balance closure (cm); NaN for PP
  double wbal_root = 0, wbal_total = 0;
  int days = 0;
};

}  // namespace cropsim::yield::wofost
