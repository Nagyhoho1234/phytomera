// WOFOST 7.2 classic single-layer soil water balances: potential production (PP) and free drainage (FD).
#pragma once

#include "cropsim/yield/wofost/params.hpp"
#include "cropsim/yield/wofost/weather.hpp"

namespace cropsim::yield::wofost {

enum class WaterMode { PP, WLP_FD };

// What the soil reads from the crop each day (PCSE kiosk variables TRA, EVWMX, EVSMX, RD).
struct CropToSoil {
  bool has_rates = false;  // false while the crop is emerging: PCSE then uses WTRA = 0 and E0 / ES0
  double tra = 0, evwmx = 0, evsmx = 0;
  double rd = 10.0;        // rooting depth (cm); PCSE DEFAULT_RD = 10 without a crop
};

class WaterBalance {
 public:
  WaterBalance(WaterMode mode, const WofostSoilParams& soil);
  void calc_rates(const DailyWeather& w, const CropToSoil& c);
  void integrate(double rd);
  // closure residuals (cm), PCSE WaterbalanceFD.finalize: root zone and whole profile; 0 for PP
  double residual_root_zone() const;
  double residual_profile() const;

  // states (cm or cm3 cm-3)
  double sm = 0, ss = 0, w = 0, wi = 0, wlow = 0, wlowi = 0, wwlow = 0;
  double wtrat = 0, evst = 0, evwt = 0, tsr = 0, raint = 0, wdrt = 0, totinf = 0, perct = 0, losst = 0, ssi = 0;
  int dsos = 0;
  // rates of the current day (cm d-1)
  double evs = 0, evw = 0, wtra = 0, rin = 0, perc = 0, loss = 0, dw = 0, dwlow = 0, dss = 0, dtsr = 0, draint = 0;

 private:
  WaterMode mode_;
  WofostSoilParams p_;
  Afgen ninftb_;
  double rdold_ = 10, rdm_ = 10, dslr_ = 1, rinold_ = 0, rainold_ = 0;
};

}  // namespace cropsim::yield::wofost
