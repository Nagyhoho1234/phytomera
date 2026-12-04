// Soil water balances.  Matches PCSE pcse/soil/classic_waterbalance.py: WaterbalancePP and WaterbalanceFD.
// Not modelled (no reference case, not needed for the scenario scope): irrigation, snow, groundwater.
#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <string>

#include "cropsim/yield/wofost/soil.hpp"

namespace cropsim::yield::wofost {
namespace {
double limit(double lo, double hi, double v) {  // pcse.util.limit
  if (lo > hi) throw std::runtime_error("limit: min larger than max");
  return v < lo ? lo : (v < hi ? v : hi);
}
constexpr double kDefaultRd = 10.0;  // WaterbalanceFD.DEFAULT_RD
}  // namespace

// WaterbalancePP.initialize / WaterbalanceFD.initialize
WaterBalance::WaterBalance(WaterMode mode, const WofostSoilParams& soil) : mode_(mode), p_(soil) {
  ninftb_ = Afgen({0.0, 0.0, 0.5, 0.0, 1.5, 1.0});
  if (mode_ == WaterMode::PP) {
    sm = p_.smfcf;
    dsos = 0;
    dslr_ = 1.0;
    rainold_ = 0.0;
    return;
  }
  const double smlim = limit(p_.smw, p_.sm0, p_.smlim);
  const double rd = kDefaultRd;
  rdm_ = std::max(rd, p_.rdmsol);
  rdold_ = rd;
  ss = p_.ssi;
  ssi = p_.ssi;
  sm = limit(p_.smw, smlim, p_.smw + p_.wav / rd);
  w = sm * rd;
  wi = w;
  wlow = limit(0.0, p_.sm0 * (rdm_ - rd), p_.wav + rdm_ * p_.smw - w);
  wlowi = wlow;
  wwlow = w + wlow;
  dslr_ = (sm >= (p_.smw + 0.5 * (p_.smfcf - p_.smw))) ? 1.0 : 5.0;
  rinold_ = 0.0;
}

void WaterBalance::calc_rates(const DailyWeather& wx, const CropToSoil& c) {
  if (mode_ == WaterMode::PP) {  // WaterbalancePP.calc_rates
    double evsmx;
    if (!c.has_rates) {
      wtra = 0.0;
      evsmx = wx.es0;
    } else {
      wtra = c.tra;
      evsmx = c.evsmx;
    }
    if (rainold_ >= 1) {
      evs = evsmx;
      dslr_ = 1.0;
    } else {
      dslr_ += 1;
      const double evsmxt = evsmx * (std::sqrt(dslr_) - std::sqrt(dslr_ - 1));
      evs = std::min(evsmx, evsmxt + rainold_);
    }
    rainold_ = wx.rain;
    return;
  }
  // WaterbalanceFD.calc_rates
  double evwmx, evsmx;
  if (!c.has_rates) {
    wtra = 0.0;
    evwmx = wx.e0;
    evsmx = wx.es0;
  } else {
    wtra = c.tra;
    evwmx = c.evwmx;
    evsmx = c.evsmx;
  }
  evw = 0.0;
  evs = 0.0;
  if (ss > 1.0) {  // open water on the surface
    evw = evwmx;
  } else {         // bare soil evaporation with the sqrt-of-time reduction after a dry spell
    if (rinold_ >= 1) {
      evs = evsmx;
      dslr_ = 1.0;
    } else {
      const double evsmxt = evsmx * (std::sqrt(dslr_ + 1) - std::sqrt(dslr_));
      evs = std::min(evsmx, evsmxt + rinold_);
      dslr_ += 1;
    }
  }
  double rinpre;
  if (p_.ifunrn == 0) rinpre = (1.0 - p_.notinf) * wx.rain;
  else rinpre = (1.0 - p_.notinf * ninftb_(wx.rain)) * wx.rain;
  rinpre = rinpre + 0.0 /* RIRR: irrigation not modelled */ + ss;  // standing water also infiltrates
  if (ss > 0.1) {
    const double avail = rinpre - evw;
    rinpre = std::min(p_.sope, avail);
  }
  const double rd = c.rd;
  const double we = p_.smfcf * rd;
  const double perc1 = limit(0.0, p_.sope, (w - we) - wtra - evs);
  const double welow = p_.smfcf * (rdm_ - rd);
  loss = limit(0.0, p_.ksub, (wlow - welow + perc1));
  const double perc2 = ((rdm_ - rd) * p_.sm0 - wlow) + loss;
  perc = std::min(perc1, perc2);
  rin = std::min(rinpre, (p_.sm0 - sm) * rd + wtra + evs + perc);
  rinold_ = rin;
  dw = rin - wtra - evs - perc;
  dwlow = perc - loss;
  const double wtmp = w + dw;
  if (wtmp < 0.0) {  // soil cannot evaporate more than it holds
    evs += wtmp;
    if (evs < 0.0) throw std::runtime_error("negative soil evaporation rate");
    dw = -w;
  }
  const double sstmp = wx.rain + 0.0 - evw - rin;
  dss = std::min(sstmp, p_.ssmax - ss);
  dtsr = sstmp - dss;
  draint = wx.rain;
}

void WaterBalance::integrate(double rd) {
  if (mode_ == WaterMode::PP) {  // WaterbalancePP.integrate
    sm = p_.smfcf;
    dsos = 0;
    evst += evs;
    wtrat += wtra;
    return;
  }
  // WaterbalanceFD.integrate
  wtrat += wtra;
  evwt += evw;
  evst += evs;
  raint += draint;
  totinf += rin;
  ss += dss;
  tsr += dtsr;
  w += dw;
  if (w < 0.0) throw std::runtime_error("negative amount of water in the root zone");
  perct += perc;
  losst += loss;
  wlow += dwlow;
  wwlow = w + wlow;
  const double rdchange = rd - rdold_;
  // _redistribute_water: rooting-depth growth pulls water up from the lower zone, shrinkage returns it
  double wdr;
  if (rdchange > 0.001) {
    wdr = wlow * rdchange / (p_.rdmsol - rdold_);
    wdr = std::min(wlow, wdr);
  } else {
    wdr = w * rdchange / rdold_;
  }
  if (std::abs(wdr) > 0.0) {
    wlow -= wdr;
    w += wdr;
    wdrt += wdr;
  }
  sm = w / rd;
  if (sm >= (p_.sm0 - p_.crairc)) dsos += 1;
  else dsos = 0;
  rdold_ = rd;
}

double WaterBalance::residual_root_zone() const {
  if (mode_ == WaterMode::PP) return 0.0;
  return totinf + wi + wdrt - evst - wtrat - perct - w;
}
double WaterBalance::residual_profile() const {
  if (mode_ == WaterMode::PP) return 0.0;
  return ssi + raint + 0.0 + wi - w + wlowi - wlow - wtrat - evwt - evst - tsr - losst - ss;
}

}  // namespace cropsim::yield::wofost
