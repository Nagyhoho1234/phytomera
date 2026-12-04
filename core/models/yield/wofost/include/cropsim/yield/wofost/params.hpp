// WOFOST 7.2 parameter containers (crop, soil) and the AFGEN table.  Units follow the WOFOST/PCSE conventions:
// water in cm, mass in kg ha-1, radiation in J m-2 d-1, vapour pressure in hPa, temperatures in degC.
// Written fresh from the published WOFOST algorithm; each formula in src/ names the PCSE module it matches.
#pragma once

#include <cstddef>
#include <string>
#include <vector>

namespace cropsim::yield::wofost {

// AFGEN: piecewise-linear table with constant extrapolation (PCSE pcse.util.Afgen).  Built from the flat
// [x0, y0, x1, y1, ...] list used by WOFOST parameter files.  Like PCSE, trailing zero padding that breaks the
// ascending x order is dropped.
class Afgen {
 public:
  Afgen() = default;
  explicit Afgen(const std::vector<double>& flat_xy);
  double operator()(double x) const;
  bool empty() const { return x_.empty(); }
  const std::vector<double>& xs() const { return x_; }
  const std::vector<double>& ys() const { return y_; }

 private:
  std::vector<double> x_, y_, slope_;
};

struct WofostCropParams {
  std::string crop_name;
  std::string variety;
  // phenology (PCSE crop/wofost/phenology.py DVS_Phenology)
  double tsumem = 0, tbasem = 0, teffmx = 0, tsum1 = 0, tsum2 = 0, idsl = 0, dlo = -99, dlc = -99, dvsi = 0, dvsend = 2;
  Afgen dtsmtb;
  // vernalisation (only used when idsl >= 2; unverified, no reference case)
  double vernsat = 0, vernbase = 0, verndvs = 0;
  Afgen vernrtb;
  // assimilation (WOFOST72_Assimilation)
  Afgen amaxtb, efftb, kdiftb, tmpftb, tmnftb;
  // maintenance respiration
  double q10 = 2, rmr = 0, rml = 0, rms = 0, rmo = 0;
  Afgen rfsetb;
  // partitioning and conversion efficiencies
  Afgen frtb, fltb, fstb, fotb;
  double cvl = 0, cvo = 0, cvr = 0, cvs = 0;
  // leaf dynamics
  double rgrlai = 0, span = 0, tbase = 0, perdl = 0, tdwi = 0;
  Afgen slatb;
  // stem, storage organ
  Afgen rdrstb, ssatb;
  double spa = 0;
  // roots
  double rdi = 10, rri = 0, rdmcr = 0, iairdu = 0;
  Afgen rdrrtb;
  // evapotranspiration
  double cfet = 1, depnr = 3, iox = 0;
  // optional WOFOST 7.3 CO2 tables ([D] unverified, off by default; must equal 7.2 at 360 ppm)
  Afgen co2amaxtb, co2efftb, co2tratb;
};

struct WofostSoilParams {
  double smfcf = 0.3, sm0 = 0.4, smw = 0.1, smlim = 0.4, crairc = 0.06;
  double sope = 10, ksub = 10, k0 = 10, rdmsol = 120;
  double ifunrn = 0, ssmax = 0, ssi = 0, wav = 100, notinf = 0;
};

}  // namespace cropsim::yield::wofost
