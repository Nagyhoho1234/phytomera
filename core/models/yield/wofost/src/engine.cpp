// WOFOST 7.2 crop engine.  Written fresh from the published algorithm; every block names the PCSE module and
// function whose behaviour it reproduces (PCSE = ajwdewit/pcse, crop/wofost72.py and crop/wofost/*.py).
// The per-day order follows pcse.engine.Engine._run: integrate -> weather -> agromanager -> calc_rates -> output.
#include "cropsim/yield/wofost/engine.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <string>

namespace cropsim::yield::wofost {
namespace {

constexpr double kPi = 3.14159265358979323846;

double limit(double lo, double hi, double v) {  // pcse.util.limit
  if (lo > hi) throw std::runtime_error("limit: min larger than max");
  return v < lo ? lo : (v < hi ? v : hi);
}

// Gauss-3 abscissae and weights exactly as printed in the WOFOST 7 source (pcse crop/wofost/assimilation.py)
constexpr double kXGauss[3] = {0.1127017, 0.5000000, 0.8872983};
constexpr double kWGauss[3] = {0.2777778, 0.4444444, 0.2777778};

// pcse.crop.wofost.assimilation.assim7: instantaneous gross canopy CO2 assimilation (kg CO2 ha-1 h-1), 3-point Gauss
// integration over canopy depth, sunlit/shaded leaves.
double assim7(double amax, double eff, double lai, double kdif, double sinb, double pardir, double pardif) {
  const double scv = 0.2;
  const double refh = (1.0 - std::sqrt(1.0 - scv)) / (1.0 + std::sqrt(1.0 - scv));
  const double refs = refh * 2.0 / (1.0 + 1.6 * sinb);
  const double kdirbl = (0.5 / sinb) * kdif / (0.8 * std::sqrt(1.0 - scv));
  const double kdirt = kdirbl * std::sqrt(1.0 - scv);
  double fgros = 0.0;
  for (int i = 0; i < 3; ++i) {
    const double laic = lai * kXGauss[i];
    const double visdf = (1.0 - refs) * pardif * kdif * std::exp(-kdif * laic);
    const double vist = (1.0 - refs) * pardir * kdirt * std::exp(-kdirt * laic);
    const double visd = (1.0 - scv) * pardir * kdirbl * std::exp(-kdirbl * laic);
    const double visshd = visdf + vist - visd;
    const double fgrsh = amax * (1.0 - std::exp(-visshd * eff / std::max(2.0, amax)));
    const double vispp = (1.0 - scv) * pardir / sinb;
    double fgrsun;
    if (vispp <= 0.0) fgrsun = fgrsh;
    else fgrsun = amax * (1.0 - (amax - fgrsh) * (1.0 - std::exp(-vispp * eff / std::max(2.0, amax))) / (eff * vispp));
    const double fslla = std::exp(-kdirbl * laic);
    const double fgl = fslla * fgrsun + (1.0 - fslla) * fgrsh;
    fgros += fgl * kWGauss[i];
  }
  return fgros * lai;
}

// pcse.crop.wofost.assimilation.totass7: daily total gross assimilation (kg CO2 ha-1 d-1), Gauss-3 over the day.
double totass7(double dayl, double amax, double eff, double lai, double kdif, double avrad, double difpp,
               double dsinbe, double sinld, double cosld) {
  double dtga = 0.0;
  if (amax > 0.0 && lai > 0.0 && dayl > 0.0) {
    for (int i = 0; i < 3; ++i) {
      const double hour = 12.0 + 0.5 * dayl * kXGauss[i];
      const double sinb = std::max(0.0, sinld + cosld * std::cos(2.0 * kPi * (hour + 12.0) / 24.0));
      const double par = 0.5 * avrad * sinb * (1.0 + 0.4 * sinb) / dsinbe;
      const double pardif = std::min(par, sinb * difpp);
      const double pardir = par - pardif;
      if (sinb <= 0.0) continue;  // sun below the horizon at this Gauss point: no light (guards 0/0)
      dtga += assim7(amax, eff, lai, kdif, sinb, pardir, pardif) * kWGauss[i];
    }
  }
  return dtga * dayl;
}

// pcse.crop.wofost.evapotranspiration.SWEAF: soil water easily-available fraction
double sweaf(double et0, double depnr) {
  const double a = 0.76, b = 1.5;
  double s = 1.0 / (a + b * et0) - (5.0 - depnr) * 0.10;
  if (depnr < 3.0) s += (et0 - 0.6) / (depnr * (depnr + 3.0));
  return limit(0.10, 0.95, s);
}

}  // namespace

const char* stage_name(Stage s) {
  switch (s) {
    case Stage::Emerging: return "emerging";
    case Stage::Vegetative: return "vegetative";
    case Stage::Reproductive: return "reproductive";
    case Stage::Mature: return "mature";
  }
  return "?";
}

struct Engine::Impl {
  RunConfig cfg;
  WofostCropParams p;
  WofostSoilParams sp;
  std::unique_ptr<WaterBalance> soil;

  // ---- crop calendar (pcse.agromanager.CropCalendar) ----
  bool crop_exists = false;
  bool in_crop_cycle = false;
  int duration = 0;
  bool flag_crop_finish = false;
  std::string finish_type;
  bool terminated = false;
  int day_index = -1;
  Date day;
  RunSummary sum;

  // ---- phenology states/rates ----
  Stage stage = Stage::Emerging;
  double dvs = 0, tsum = 0, tsume = 0;
  double dtsume = 0, dtsum = 0, dvr = 0;
  double vern = 0;
  bool isvernalised = false, force_vernalisation = false;
  double vernr = 0;
  // ---- partitioning ----
  double fr = 0, fl = 0, fs = 0, fo = 0;
  // ---- leaf dynamics (age classes, newest first) ----
  std::deque<double> lv, sla, lvage;
  double laiem = 0, lasum = 0, laiexp = 0, laimax = 0, lai = 0, wlv = 0, dwlv = 0, twlv = 0;
  double grlv = 0, dslv = 0, dalv = 0, drlv = 0, fysage = 0, slat = 0, glaiex = 0;
  // ---- stem, storage organs, roots ----
  double wst = 0, dwst = 0, twst = 0, sai = 0, grst = 0, drst = 0, gwst = 0;
  double wso = 0, dwso = 0, twso = 0, pai = 0, grso = 0, drso = 0, gwso = 0;
  double rd = 0, rdm = 0, wrt = 0, dwrt = 0, twrt = 0, rr = 0, grrt = 0, drrt = 0, gwrt = 0;
  // ---- crop totals and rates ----
  double tagp = 0, gasst = 0, mrest = 0, ctrat = 0, cevst = 0, hi = 0;
  double gass = 0, mres = 0, asrc = 0, dmi = 0, admi = 0;
  // ---- water use rates ----
  double evwmx = 0, evsmx = 0, tramx = 0, tra = 0, rfws = 1, rfos = 1, rftra = 1;
  bool rates_valid = false;  // false while emerging (PCSE: kiosk has no TRA)
  std::deque<double> tmnsav;
  double wx_e0 = 0, wx_es0 = 0, wx_et0 = 0;  // weather of the current day, for the output frame

  Impl(RunConfig c, WofostCropParams cp, WofostSoilParams s) : cfg(std::move(c)), p(std::move(cp)), sp(s) {}

  // ---------------------------------------------------------------------------------------------------------------
  // pcse.crop.wofost.phenology.DVS_Phenology.initialize / _get_initial_stage
  void pheno_init() {
    tsum = 0;
    tsume = 0;
    if (cfg.start_type == StartType::Emergence) {
      stage = Stage::Vegetative;
      sum.doe = day;
      dvs = p.dvsi;
    } else {
      stage = Stage::Emerging;
      sum.dos = day;
      dvs = -0.1;
    }
  }

  // DVS_Phenology.calc_rates (with Vernalisation.calc_rates when idsl >= 2)
  void pheno_calc_rates(const DailyWeather& w) {
    double dvred = 1.0;
    if (p.idsl >= 1) {
      const double daylp = daylength(day, cfg.site.lat);
      dvred = limit(0.0, 1.0, (daylp - p.dlc) / (p.dlo - p.dlc));
    }
    double vernfac = 1.0;
    if (p.idsl >= 2 && stage == Stage::Vegetative) {
      if (!isvernalised) {
        if (dvs < p.verndvs) {
          vernr = p.vernrtb(w.temp());
          vernfac = limit(0.0, 1.0, (vern - p.vernbase) / (p.vernsat - p.vernbase));
        } else {
          vernr = 0.0;
          vernfac = 1.0;
          force_vernalisation = true;
        }
      } else {
        vernr = 0.0;
        vernfac = 1.0;
      }
    }
    switch (stage) {
      case Stage::Emerging:
        dtsume = limit(0.0, p.teffmx - p.tbasem, w.temp() - p.tbasem);
        dtsum = 0.0;
        dvr = 0.1 * dtsume / p.tsumem;
        break;
      case Stage::Vegetative:
        dtsume = 0.0;
        dtsum = p.dtsmtb(w.temp()) * vernfac * dvred;
        dvr = dtsum / p.tsum1;
        break;
      case Stage::Reproductive:
        dtsume = 0.0;
        dtsum = p.dtsmtb(w.temp());
        dvr = dtsum / p.tsum2;
        break;
      case Stage::Mature:
        dtsume = dtsum = dvr = 0.0;
        break;
    }
  }

  // DVS_Phenology.integrate and _next_stage
  void pheno_integrate() {
    if (p.idsl >= 2 && stage == Stage::Vegetative) {  // Vernalisation.integrate
      vern += vernr;
      if (vern >= p.vernsat) isvernalised = true;
      else if (force_vernalisation) isvernalised = true;
      else isvernalised = false;
    }
    tsume += dtsume;
    dvs += dvr;
    tsum += dtsum;
    switch (stage) {
      case Stage::Emerging:
        if (dvs >= 0.0) {
          stage = Stage::Vegetative;
          sum.doe = day;
          dvs = 0.0;
        }
        break;
      case Stage::Vegetative:
        if (dvs >= 1.0) {
          stage = Stage::Reproductive;
          sum.doa = day;
          dvs = 1.0;
        }
        break;
      case Stage::Reproductive:
        if (dvs >= p.dvsend) {
          stage = Stage::Mature;
          sum.dom = day;
          dvs = p.dvsend;
          if (cfg.end_type == EndType::Maturity || cfg.end_type == EndType::Earliest) {
            flag_crop_finish = true;  // pheno sends crop_finish(maturity), crop_delete=True
            finish_type = "maturity";
          }
        }
        break;
      case Stage::Mature:
        break;
    }
  }

  // ---------------------------------------------------------------------------------------------------------------
  // crop initialisation: Wofost72.initialize creates pheno, part, assim, mres, evtra, ro, st, so, lv in this order
  void crop_init() {
    pheno_init();
    // DVS_Partitioning.initialize
    fr = p.frtb(dvs);
    fl = p.fltb(dvs);
    fs = p.fstb(dvs);
    fo = p.fotb(dvs);
    check_partitioning();
    tmnsav.clear();
    // Root_Dynamics.initialize (RDM uses the soil RDMSOL)
    rdm = std::max(p.rdi, std::min(p.rdmcr, sp.rdmsol));
    rd = p.rdi;
    wrt = p.tdwi * fr;
    dwrt = 0.0;
    twrt = wrt + dwrt;
    // Stem_Dynamics.initialize
    wst = (p.tdwi * (1 - fr)) * fs;
    dwst = 0.0;
    twst = wst + dwst;
    sai = wst * p.ssatb(dvs);
    // Storage_Organ_Dynamics.initialize
    wso = (p.tdwi * (1 - fr)) * fo;
    dwso = 0.0;
    twso = wso + dwso;
    pai = wso * p.spa;
    // Leaf_Dynamics.initialize
    wlv = (p.tdwi * (1 - fr)) * fl;
    dwlv = 0.0;
    twlv = wlv + dwlv;
    sla = {p.slatb(dvs)};
    lvage = {0.0};
    lv = {wlv};
    laiem = lv[0] * sla[0];
    lasum = laiem;
    laiexp = laiem;
    laimax = laiem;
    lai = lasum + sai + pai;
    // Wofost72.initialize
    tagp = twlv + twst + twso;
    gasst = mrest = ctrat = cevst = hi = 0.0;
    const double checksum = p.tdwi - tagp - twrt;
    if (std::abs(checksum) > 0.0001) throw std::runtime_error("Error in partitioning of initial biomass (TDWI)");
  }

  // DVS_Partitioning._check_partitioning (PCSE only warns; we reject a table that does not sum to one)
  void check_partitioning() const {
    const double checksum = fr + (fl + fs + fo) * (1.0 - fr) - 1.0;
    if (std::abs(checksum) >= 0.0001) throw std::runtime_error("Error in partitioning: FR+(FL+FS+FO)*(1-FR) != 1");
  }

  // ---------------------------------------------------------------------------------------------------------------
  // WOFOST72_Assimilation.__call__: potential gross assimilation PGASS (kg CH2O ha-1 d-1)
  double assimilation(const DailyWeather& w) {
    tmnsav.push_front(w.tmin);
    if (tmnsav.size() > 7) tmnsav.pop_back();
    double s = 0.0;
    for (double v : tmnsav) s += v;  // newest first, as Python's sum(deque)
    const double tminra = s / static_cast<double>(tmnsav.size());
    const AstroResult a = astro(day, cfg.site.lat, w.irrad);
    double amax = p.amaxtb(dvs);
    double eff_co2 = 1.0;
    if (cfg.co2_tables) {  // WOFOST73_Assimilation: AMAX and EFF scaled by CO2 tables
      amax = p.amaxtb(dvs) * p.co2amaxtb(cfg.co2_ppm);
      eff_co2 = p.co2efftb(cfg.co2_ppm);
    }
    amax *= p.tmpftb(w.dtemp());
    const double kdif = p.kdiftb(dvs);
    const double eff = p.efftb(w.dtemp()) * eff_co2;
    double dtga = totass7(a.dayl, amax, eff, lai, kdif, w.irrad, a.difpp, a.dsinbe, a.sinld, a.cosld);
    dtga *= p.tmnftb(tminra);
    return dtga * 30.0 / 44.0;  // CO2 -> CH2O
  }

  // Evapotranspiration.__call__ (EvapotranspirationCO2 when the CO2 tables are on)
  void evapotranspiration(const DailyWeather& w) {
    const double kglob = 0.75 * p.kdiftb(dvs);
    const double et0_crop = std::max(0.0, p.cfet * w.et0);
    const double ekl = std::exp(-kglob * lai);
    evwmx = w.e0 * ekl;
    evsmx = std::max(0.0, w.es0 * ekl);
    tramx = et0_crop * (1.0 - ekl);
    if (cfg.co2_tables) tramx = et0_crop * (1.0 - ekl) * p.co2tratb(cfg.co2_ppm);
    const double swdep = sweaf(et0_crop, p.depnr);
    const double smcr = (1.0 - swdep) * (sp.smfcf - sp.smw) + sp.smw;
    rfws = limit(0.0, 1.0, (soil->sm - sp.smw) / (smcr - sp.smw));
    rfos = 1.0;
    if (p.iairdu == 0 && p.iox == 1) {
      const double rfosmx = limit(0.0, 1.0, (sp.sm0 - soil->sm) / sp.crairc);
      rfos = rfosmx + (1.0 - std::min(soil->dsos, 4) / 4.0) * (1.0 - rfosmx);
    }
    rftra = rfos * rfws;
    tra = tramx * rftra;
  }

  // WOFOST_Maintenance_Respiration.__call__: potential maintenance respiration (kg CH2O ha-1 d-1)
  double maintenance_respiration(const DailyWeather& w) const {
    double rmres = p.rmr * wrt + p.rml * wlv + p.rms * wst + p.rmo * wso;
    rmres *= p.rfsetb(dvs);
    const double teff = std::pow(p.q10, (w.temp() - 25.0) / 10.0);
    return rmres * teff;
  }

  // Wofost72.calc_rates
  void calc_rates(const DailyWeather& w) {
    CropToSoil cs;
    wx_e0 = w.e0;
    wx_es0 = w.es0;
    wx_et0 = w.et0;
    rates_valid = false;
    gass = mres = asrc = dmi = admi = 0.0;
    tra = tramx = evwmx = evsmx = 0.0;
    rftra = 1.0;
    if (crop_exists) {
      pheno_calc_rates(w);
      cs.rd = rd;
      if (stage != Stage::Emerging) {
        const double pgass = assimilation(w);
        evapotranspiration(w);
        rates_valid = true;
        gass = pgass * rftra;
        const double pmres = maintenance_respiration(w);
        mres = std::min(gass, pmres);
        asrc = gass - mres;
        // partitioning factors of the last integrate (DVS_Partitioning.calc_rates returns the state PF)
        const double cvf = 1.0 / ((fl / p.cvl + fs / p.cvs + fo / p.cvo) * (1.0 - fr) + fr / p.cvr);
        dmi = cvf * asrc;
        // Wofost72._check_carbon_balance
        const double checksum = (gass - mres - (fr + (fl + fs + fo) * (1.0 - fr)) * dmi / cvf) * 1.0 / std::max(0.0001, gass);
        if (std::abs(checksum) >= 0.0001) throw std::runtime_error("Carbon flows not balanced on " + day.iso());
        // Root_Dynamics.calc_rates
        grrt = fr * dmi;
        drrt = wrt * p.rdrrtb(dvs);
        gwrt = grrt - drrt;
        rr = std::min(rdm - rd, p.rri);
        if (fr == 0.0) rr = 0.0;
        admi = (1.0 - fr) * dmi;
        // Stem_Dynamics.calc_rates
        grst = admi * fs;
        drst = p.rdrstb(dvs) * wst;
        gwst = grst - drst;  // REALLOC_ST = 0
        // Storage_Organ_Dynamics.calc_rates
        grso = admi * fo;
        drso = 0.0;
        gwso = grso - drso;  // REALLOC_SO = 0
        // Leaf_Dynamics.calc_rates
        grlv = admi * fl;
        const double dslv1 = wlv * (1.0 - rftra) * p.perdl;
        const double laicr = 3.2 / p.kdiftb(dvs);
        const double dslv2 = wlv * limit(0.0, 0.03, 0.03 * (lai - laicr) / laicr);
        const double dslv3 = 0.0;  // RF_FROST not modelled
        dslv = std::max({dslv1, dslv2, dslv3});
        double dalv_sum = 0.0;
        for (std::size_t i = 0; i < lv.size(); ++i)
          if (lvage[i] > p.span) dalv_sum += lv[i];
        dalv = dalv_sum;
        drlv = std::max(dslv, dalv);
        fysage = std::max(0.0, (w.temp() - p.tbase) / (35.0 - p.tbase));
        slat = p.slatb(dvs);
        if (laiexp < 6.0) {  // juvenile exponential LAI growth caps the new leaf area
          const double dteff = std::max(0.0, w.temp() - p.tbase);
          glaiex = laiexp * p.rgrlai * dteff;
          const double glasol = grlv * slat;
          const double gla = std::min(glaiex, glasol);
          if (grlv > 0.0) slat = gla / grlv;
        } else {
          glaiex = 0.0;
        }
        cs.has_rates = true;
        cs.tra = tra;
        cs.evwmx = evwmx;
        cs.evsmx = evsmx;
      }
    }
    soil->calc_rates(w, cs);
  }

  // Wofost72.integrate
  void integrate() {
    if (crop_exists) {
      const Stage crop_stage = stage;
      pheno_integrate();
      if (crop_stage != Stage::Emerging) {
        // DVS_Partitioning.integrate (uses the new DVS)
        fr = p.frtb(dvs);
        fl = p.fltb(dvs);
        fs = p.fstb(dvs);
        fo = p.fotb(dvs);
        check_partitioning();
        // Root_Dynamics.integrate
        wrt += gwrt;
        dwrt += drrt;
        twrt = wrt + dwrt;
        rd += rr;
        // Storage_Organ_Dynamics.integrate
        wso += gwso;
        dwso += drso;
        twso = wso + dwso;
        pai = wso * p.spa;
        // Stem_Dynamics.integrate
        wst += gwst;
        dwst += drst;
        twst = wst + dwst;
        sai = wst * p.ssatb(dvs);
        // Leaf_Dynamics.integrate: remove dead leaf weight from the oldest age classes first
        double tdrlv = drlv;
        while (tdrlv > 0.0 && !lv.empty()) {
          if (tdrlv >= lv.back()) {
            tdrlv -= lv.back();
            lv.pop_back();
            lvage.pop_back();
            sla.pop_back();
          } else {
            lv.back() -= tdrlv;
            tdrlv = 0.0;
          }
        }
        for (double& a : lvage) a += fysage;
        lv.push_front(grlv);
        sla.push_front(slat);
        lvage.push_front(0.0);
        lasum = 0.0;
        for (std::size_t i = 0; i < lv.size(); ++i) lasum += lv[i] * sla[i];
        lai = lasum + sai + pai;
        laimax = std::max(lai, laimax);
        laiexp += glaiex;
        wlv = 0.0;
        for (double v : lv) wlv += v;
        dwlv += drlv;
        twlv = wlv + dwlv;
        // Wofost72.integrate bookkeeping
        tagp = twlv + twst + twso;
        gasst += gass;
        mrest += mres;
        ctrat += tra;
        cevst += soil->evs;
      }
    }
    soil->integrate(crop_exists ? rd : 10.0);
  }

  // pcse.agromanager.CropCalendar.__call__
  void crop_calendar(const DailyWeather& w) {
    if (in_crop_cycle) duration += 1;
    if (day_index == 0) {  // day == crop_start_date
      duration = 0;
      in_crop_cycle = true;
      crop_exists = true;
      crop_init();
      (void)w;
    }
    if (in_crop_cycle) {
      std::string ft;
      if ((cfg.end_type == EndType::Harvest || cfg.end_type == EndType::Earliest) && day == cfg.end_date) ft = "harvest";
      if (duration == cfg.max_duration) ft = "max_duration";
      if (!ft.empty()) {
        flag_crop_finish = true;
        finish_type = ft;
      }
    }
  }

  DailyFrame make_frame() const {
    DailyFrame f;
    f.date = day;
    f.day_index = day_index;
    f.stage = stage;
    f.dvs = dvs;
    f.tsum = tsum;
    f.tsume = tsume;
    f.lai = lai;
    f.laiexp = laiexp;
    f.laimax = laimax;
    f.sai = sai;
    f.pai = pai;
    f.wlv = wlv;
    f.wst = wst;
    f.wso = wso;
    f.wrt = wrt;
    f.twlv = twlv;
    f.twst = twst;
    f.twso = twso;
    f.twrt = twrt;
    f.tagp = tagp;
    f.fr = fr;
    f.fl = fl;
    f.fs = fs;
    f.fo = fo;
    f.gass = gass;
    f.mres = mres;
    f.dmi = dmi;
    f.admi = admi;
    f.tra = rates_valid ? tra : 0.0;
    f.tramx = tramx;
    f.rftra = rftra;
    f.evwmx = evwmx;
    f.evsmx = evsmx;
    f.rd = rd;
    f.sm = soil->sm;
    f.w = soil->w;
    f.wlow = soil->wlow;
    f.wwlow = soil->wwlow;
    f.evs = soil->evs;
    f.evw = soil->evw;
    f.rin = soil->rin;
    f.perc = soil->perc;
    f.loss = soil->loss;
    f.ss = soil->ss;
    f.e0 = wx_e0;
    f.es0 = wx_es0;
    f.et0 = wx_et0;
    return f;
  }

  // Wofost72.finalize + CROP_FINISH handling
  void finalize_crop() {
    hi = tagp > 0 ? twso / tagp : -1.0;
    if (finish_type == "harvest" || finish_type == "earliest") sum.doh = day;
    sum.finish_type = finish_type;
    sum.laimax = laimax;
    sum.twso = twso;
    sum.tagp = tagp;
    sum.twlv = twlv;
    sum.twst = twst;
    sum.twrt = twrt;
    sum.hi = hi;
    sum.ctrat = ctrat;
    sum.cevst = cevst;
    sum.gasst = gasst;
    sum.mrest = mrest;
    sum.wbal_root = soil->residual_root_zone();
    sum.wbal_total = soil->residual_profile();
    sum.days = day_index + 1;
    flag_crop_finish = false;
    crop_exists = false;
    in_crop_cycle = false;
    terminated = true;  // AgroManager._on_CROP_FINISH: no further campaign, so the run terminates
  }
};

Engine::Engine(RunConfig cfg, WofostCropParams crop, WofostSoilParams soil)
    : impl_(std::make_unique<Impl>(std::move(cfg), std::move(crop), soil)) {}
Engine::~Engine() = default;
Engine::Engine(Engine&&) noexcept = default;
Engine& Engine::operator=(Engine&&) noexcept = default;

DailyFrame Engine::init(const DailyWeather& w0) {
  auto& s = *impl_;
  if (!(w0.date == s.cfg.start_date)) throw std::invalid_argument("first weather day must equal the crop start date");
  s.day = w0.date;
  s.day_index = 0;
  // pcse.engine.Engine.__init__: soil first (no crop in the kiosk yet), then agromanager starts the crop, then calc_rates
  s.soil = std::make_unique<WaterBalance>(s.cfg.mode, s.sp);
  s.crop_calendar(w0);
  s.calc_rates(w0);
  DailyFrame f = s.make_frame();
  if (s.flag_crop_finish) s.finalize_crop();
  return f;
}

DailyFrame Engine::step(const DailyWeather& w) {
  auto& s = *impl_;
  if (s.terminated) throw std::logic_error("WOFOST run already finished");
  if (w.date.serial() != s.day.serial() + 1) throw std::invalid_argument("weather days must be consecutive (at " + w.date.iso() + ")");
  s.day = w.date;
  s.day_index += 1;
  s.integrate();
  s.crop_calendar(w);
  s.calc_rates(w);
  DailyFrame f = s.make_frame();
  if (s.flag_crop_finish) s.finalize_crop();
  return f;
}

bool Engine::finished() const { return impl_->terminated; }
RunSummary Engine::summary() const { return impl_->sum; }
const WaterBalance& Engine::water() const { return *impl_->soil; }

RunResult run(const RunConfig& cfg, const WofostCropParams& crop, const WofostSoilParams& soil,
              const std::vector<DailyWeather>& weather) {
  if (weather.empty()) throw std::invalid_argument("no weather rows");
  Engine e(cfg, crop, soil);
  RunResult r;
  r.frames.push_back(e.init(weather[0]));
  for (std::size_t i = 1; i < weather.size() && !e.finished(); ++i) r.frames.push_back(e.step(weather[i]));
  r.summary = e.summary();
  if (!e.finished()) {
    // The weather ended before the crop finished.  PCSE would raise; we report it explicitly instead.
    r.summary.finish_type = "weather_exhausted";
    r.summary.days = static_cast<int>(r.frames.size());
    r.summary.twso = r.frames.back().twso;
    r.summary.tagp = r.frames.back().tagp;
    r.summary.laimax = r.frames.back().laimax;
  }
  return r;
}

}  // namespace cropsim::yield::wofost
