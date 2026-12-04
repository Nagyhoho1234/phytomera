// Vanthoor 2011 tomato yield model: equations 9.1-9.47 and Appendix B [M02 pp. 248-266, 273].
// Page numbers are physical PDF pages of M02 (addendum map M02.md).
#include "cropsim/yield/vanthoor.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <stdexcept>
#include <string>
#include <type_traits>

namespace cropsim::yield {
namespace {

// Logistic switch S = 1/(1+exp(s*(k-kSwitch))) [M02 p. 265 Eq. B.1].
double sw(double k, double s, double k_switch) { return 1.0 / (1.0 + std::exp(s * (k - k_switch))); }

constexpr std::size_t kN = sizeof(VanthoorState) / sizeof(double);
static_assert(sizeof(VanthoorState) == kN * sizeof(double), "VanthoorState must be a packed array of doubles");
static_assert(std::is_trivially_copyable_v<VanthoorState>);
using Vec = std::array<double, kN>;

Vec to_vec(const VanthoorState& s) {
  Vec v;
  std::memcpy(v.data(), &s, sizeof(s));
  return v;
}
VanthoorState from_vec(const Vec& v) {
  VanthoorState s;
  std::memcpy(&s, v.data(), sizeof(s));
  return s;
}

double h_tcansum(const VanthoorParams& p, double tsum) {
  const double x = tsum / p.t_sum_end;
  if (p.smooth) {  // Eq. B.6 [M02 p. 266]; grouping confirmed on the page image (M02 p. 266)
    const double e = p.smooth_eps_b6;
    return 0.5 * (x + std::sqrt(x * x + e)) - 0.5 * ((x - 1.0) + std::sqrt((x - 1.0) * (x - 1.0) + e));
  }
  // Eq. 9.27 [M02 pp. 255-256]
  if (tsum <= p.t_sum_start) return 0.0;
  if (tsum <= p.t_sum_end) return tsum / p.t_sum_end;
  return 1.0;
}

double h_tsum_mn(const VanthoorParams& p, double tsum) {
  // Eq. 9.33 hard / Table 9.2 smooth (s = -5e-2, k_Switch = 0 degC d) [M02 pp. 258, 273]
  if (p.smooth) return sw(tsum, p.s_tsum_mn, 0.0);
  return tsum > p.t_sum_start ? 1.0 : 0.0;
}

struct Gompertz {
  double fgp, m, b;
};
Gompertz gompertz(const VanthoorParams& p, double t24) {
  Gompertz g;
  g.fgp = fgp_days(p, t24);                 // Eq. 9.39
  g.m = p.gm_a + p.gm_b * g.fgp;           // Eq. 9.40
  g.b = 1.0 / std::max(p.gb_a + p.gb_b * g.m, 1e-3);  // Eq. 9.41 (guard against a non-positive denominator)
  return g;
}

}  // namespace

double trapezoid(double t, double base, double opt1, double opt2, double max) {
  if (t <= base || t >= max) return 0.0;
  if (t < opt1) return (t - base) / (opt1 - base);
  if (t <= opt2) return 1.0;
  return (max - t) / (max - opt2);
}

double h_tsum24_final(const VanthoorParams& p, double t_sum) {
  // Righini et al. 2026 Eq. 5 [A2-030 p. 8]: printed with the branches inverted; the text ("halted once T_sum^Final is
  // reached") gives h = 1 before and 0 after [D].  Smoothed with a logistic like the other T_Sum switches [D].
  if (!(p.t_sum_final > 0)) return 1.0;
  if (p.smooth) return sw(t_sum, p.s_tsum_final, p.t_sum_final);
  return t_sum < p.t_sum_final ? 1.0 : 0.0;
}

double h_tcan24(const VanthoorParams& p, double t24) {
  if (p.smooth && p.h24_from_cardinals != 0.0) {
    // [D] Appendix-B smooth form rebuilt from the cardinal temperatures: switch point at the middle of each ramp,
    // slope so that the switch gives 3 % / 97 % at the cardinal temperature.  Reproduces Table 9.2 exactly for the
    // Vanthoor cardinals (12/18/22/27 degC -> s = -1.1587 at 15 degC and 1.3904 at 24.5 degC) [M02 p. 273].
    const double kk = 2.0 * std::log(0.97 / 0.03);
    const double s1 = -kk / (p.t_opt1_24 - p.t_base_24), k1 = 0.5 * (p.t_base_24 + p.t_opt1_24);
    const double s2 = kk / (p.t_max_24 - p.t_opt2_24), k2 = 0.5 * (p.t_opt2_24 + p.t_max_24);
    return sw(t24, s1, k1) * sw(t24, s2, k2);
  }
  if (p.smooth)  // Eq. B.3 with Table 9.2 [M02 pp. 265, 273]
    return sw(t24, p.s_tcan24_min, p.k_tcan24_min) * sw(t24, p.s_tcan24_max, p.k_tcan24_max);
  return trapezoid(t24, p.t_base_24, p.t_opt1_24, p.t_opt2_24, p.t_max_24);  // Fig. 3.3, Table 9.1 p. 272
}

double h_tcan(const VanthoorParams& p, double t) {
  if (p.smooth) return sw(t, p.s_tcan_min, p.k_tcan_min) * sw(t, p.s_tcan_max, p.k_tcan_max);  // Eq. B.2
  return trapezoid(t, p.t_base_inst, p.t_opt1_inst, p.t_opt2_inst, p.t_max_inst);
}

double fruit_set_max(const VanthoorParams& p, double t24, double n_plants) {  // Eq. 9.30 [M02 p. 257]
  return std::max(0.0, n_plants * (p.c1_fruit_set + p.c2_fruit_set * t24));
}

double r_dev(const VanthoorParams& p, double t24) {  // Eq. 9.32 [M02 p. 258]
  return std::max(p.c_dev1 + p.c_dev2 * t24, p.r_dev_floor);
}

double fgp_days(const VanthoorParams& p, double t24) {  // Eq. 9.39 [M02 p. 259]
  return 1.0 / (r_dev(p, t24) * 86400.0);
}

double g_tcan24(const VanthoorParams& p, double t24) {  // Eq. 9.28 [M02 p. 256]
  return std::max(0.0, p.gt_slope * t24 + p.gt_intercept);
}

double w_fruit1_pot(const VanthoorParams& p, double t24) {
  // [D] Eq. 9.35 W_Fruit{1}^Pot = integral of the Gompertz rate over stage 1 (age 0 .. FGP/n_Dev); the thesis
  // gives no number [M02 p. 258, map section 7 item b].  W(t) = G*exp(-exp(-B(t-M))) is the antiderivative of Eq. 9.38.
  const auto g = gompertz(p, t24);
  auto w = [&](double t) { return p.g_max * std::exp(-std::exp(-g.b * (t - g.m))); };
  return w(g.fgp / kNDev) - w(0.0);
}

void derivatives(const VanthoorParams& p, const VanthoorState& s, const HourlyForcing& f, VanthoorState& d,
                 Fluxes* diag) {
  d = VanthoorState{};
  const double c_leaf = std::max(s.c_leaf, 0.0);
  const double lai = p.sla * c_leaf;  // Eq. 9.5 [M02 p. 249]

  // ---- canopy photosynthesis, Eq. 9.10-9.23 [M02 pp. 250-254] -------------------------------------------------
  double par_can;
  if (f.par_is_absorbed) {
    par_can = f.par;
  } else {
    const double par_gh = f.par;  // PAR above canopy, umol photons m-2 s-1 (Eq. 9.19 evaluated by the caller)
    const double e1 = std::exp(-p.k1 * lai);
    const double par_ghcan = par_gh * (1.0 - p.rho_can) * (1.0 - e1);                              // Eq. 9.18
    const double par_flrcan = p.rho_flr * par_gh * (1.0 - p.rho_can) * e1 * (1.0 - std::exp(-p.k2 * lai));  // 9.20
    par_can = par_ghcan + par_flrcan;                                                              // Eq. 9.17
  }
  double pg = 0.0, rr = 0.0;
  if (lai > 1e-9 && par_can > 0.0) {
    const double tk = f.t_can + 273.15;
    const double j25can = lai * p.j25_leaf_max;  // Eq. 9.16
    const double jpot = j25can * std::exp(p.e_j * (tk - p.t25_k) / (p.r_g * tk * p.t25_k)) *
                        (1.0 + std::exp((p.s_entropy * p.t25_k - p.h_deact) / (p.r_g * p.t25_k))) /
                        (1.0 + std::exp((p.s_entropy * tk - p.h_deact) / (p.r_g * tk)));  // Eq. 9.15
    const double a = jpot + p.alpha * par_can;
    const double disc = std::max(a * a - 4.0 * p.theta * jpot * p.alpha * par_can, 0.0);
    const double j = (a - std::sqrt(disc)) / (2.0 * p.theta);  // Eq. 9.14
    const double ratio = p.j25_leaf_max / j25can;
    const double gamma = ratio * p.c_gamma * f.t_can + 20.0 * p.c_gamma * (1.0 - ratio);  // Eq. 9.23
    const double co2_stom = p.eta_co2air_stom * f.co2;                                  // Eq. 9.21
    // Eq. 9.12 as printed, J(C-G)/(4(C+2G)), is the Farquhar (1980, 1988) electron-transport-limited rate that
    // is already NET of photorespiratory CO2 release; subtracting Eq. 9.13 from it counts photorespiration twice.
    // gross_mode 1 [D] uses the gross carboxylation J*C/(4(C+2G)), so that P - R (Eq. 9.10) equals the Farquhar
    // net rate the thesis text describes ("net = gross minus photorespiration", M02 p. 250 (printed p. 246)).
    // 0 = literal print.  Eq. 9.13 R = P*Gamma/CO2_Stom is Farquhar's photorespiration only for P = gross
    // carboxylation J*C/(4(C+2G)) [M02 p. 251]; thesis Ch. 9 is the journal e-appendix [M02 p. 245;
    // YIELD_Y_APPENDIX_CHECK.md section 1].
    pg = p.gross_mode != 0.0 ? j * co2_stom / (4.0 * (co2_stom + 2.0 * gamma))
                             : j * (co2_stom - gamma) / (4.0 * (co2_stom + 2.0 * gamma));  // Eq. 9.12
    rr = pg * gamma / co2_stom;                                                          // Eq. 9.13
  }
  const double h_airbuf = p.smooth ? sw(s.c_buf, p.s_buf_airbuf, p.c_buf_max) : (s.c_buf > p.c_buf_max ? 0.0 : 1.0);
  const double mc_airbuf = p.m_ch2o * h_airbuf * (pg - rr);  // Eq. 9.10

  // ---- buffer outflow potentials, Eq. 9.24-9.28 [M02 pp. 254-256] ----------------------------------------------
  const double h_buforg = p.smooth ? sw(s.c_buf, p.s_buf_buforg, p.c_buf_min) : (s.c_buf <= p.c_buf_min ? 0.0 : 1.0);
  const double h_t = h_tcan(p, f.t_can), h_t24 = h_tcan24(p, s.t_can24);
  const double h_sum = h_tcansum(p, s.t_can_sum);
  const double gt = g_tcan24(p, s.t_can24);
  const double h_fin = h_tsum24_final(p, s.t_can_sum);  // Righini Eq. 4/6 factor, 1 when t_sum_final is off
  const double mc_pot_fruit = h_buforg * h_t * h_t24 * h_sum * gt * p.rg_fruit * h_fin;  // Eq. 9.24 (x Righini Eq. 4)
  const double mc_leaf = h_buforg * h_t24 * gt * p.rg_leaf * h_fin;                       // Eq. 9.25 (x Righini Eq. 6)
  const double mc_stem = h_buforg * h_t24 * gt * p.rg_stem * h_fin;

  // ---- fruit set, Eq. 9.29-9.30 / B.4 [M02 pp. 257, 266] ------------------------------------------------------
  const double mn1_max = fruit_set_max(p, s.t_can24, f.n_plants > 0 ? f.n_plants : p.n_plants) * h_fin;  // Righini Eq. 3
  const double set_frac = p.smooth ? sw(mc_pot_fruit, p.s_fruitset, p.k_fruitset)
                                   : std::min(1.0, mc_pot_fruit / p.r_maxfrtset);
  const double mn_set = mn1_max * set_frac;

  // ---- fruit development and carbohydrate allocation, Eq. 9.31-9.42 [M02 pp. 257-260] --------------------------
  const double rd = r_dev(p, s.t_can24);
  const double rate = rd * kNDev;  // stage transfer rate, s-1
  const double h_mn = h_tsum_mn(p, s.t_can_sum);
  const auto g = gompertz(p, s.t_can24);
  const double mc_fruit1 = w_fruit1_pot(p, s.t_can24) * mn_set;  // Eq. 9.35
  std::array<double, kNDev> alloc{};
  alloc[0] = mc_fruit1;
  std::array<double, kNDev> gr{};
  double sum_ng = 0.0;
  for (int j = 0; j < kNDev; ++j) {
    const double t_j = (j + 0.5) * g.fgp / kNDev;  // Eq. 9.42 (j-1+0.5 with 1-based j)
    const double e = std::exp(-g.b * (t_j - g.m));
    gr[j] = p.g_max * std::exp(-e) * g.b * e;      // Eq. 9.38 (mg CH2O fruit-1 d-1)
    if (j >= 1) sum_ng += std::max(s.n_fruit[j], 0.0) * gr[j];  // Eq. 9.37: j = 2..n_Dev as printed beside the equation [M02 p. 259]
  }
  const double remainder = std::max(mc_pot_fruit - mc_fruit1, 0.0);
  if (sum_ng > 1e-12) {
    const double eta = 1.0 / sum_ng;
    for (int j = 1; j < kNDev; ++j) alloc[j] = eta * std::max(s.n_fruit[j], 0.0) * gr[j] * remainder;  // Eq. 9.36
  }
  double mc_fruit = 0.0;  // carbohydrate actually drawn from the buffer into fruits [D: keeps closure exact]
  for (int j = 0; j < kNDev; ++j) mc_fruit += alloc[j];

  // ---- respiration, Eq. 9.43-9.45 [M02 p. 260] -----------------------------------------------------------------
  const double q10f = std::pow(p.q10_m, 0.1 * (s.t_can24 - 25.0));
  // RGR of Eq. 9.45 is not defined in the thesis [?]; rgr_mode selects the [D] rule (see VanthoorParams).
  const int rgr_mode = static_cast<int>(p.rgr_mode);
  const double rgr_crop = std::max(s.rgr_avg, 0.0);
  auto maint = [&](double c_m, double c_org, double inflow) {
    if (c_org <= 1e-12) return 0.0;
    double rgr = p.rgr_const;
    if (rgr_mode == 1) rgr = std::max(inflow / c_org, 0.0);
    else if (rgr_mode == 2) rgr = rgr_crop;
    return c_m * q10f * c_org * (1.0 - std::exp(-p.c_rgr * rgr));
  };
  double maint_total = 0.0;
  std::array<double, kNDev> maint_f{};
  double c_fruit_tot = 0.0;
  for (int j = 0; j < kNDev; ++j) {
    maint_f[j] = maint(p.c_fruit_m, s.c_fruit[j], alloc[j]);
    maint_total += maint_f[j];
    c_fruit_tot += std::max(s.c_fruit[j], 0.0);
  }
  const double maint_leaf = maint(p.c_leaf_m, c_leaf, mc_leaf);
  const double maint_stem = maint(p.c_stem_m, s.c_stem, mc_stem);
  maint_total += maint_leaf + maint_stem;
  if (rgr_mode == 2) {
    // Net relative growth rate of the standing crop (organ inflow minus maintenance, per organ carbohydrate),
    // averaged over the preceding tau_rgr; over the actual period while t < tau_rgr (Heuvelink 1996 p. 113, 237).
    const double w = c_leaf + std::max(s.c_stem, 0.0) + c_fruit_tot;
    const double rgr_inst = w > 1e-9 ? (mc_fruit + mc_leaf + mc_stem - maint_total) / w : 0.0;
    const double tau = std::max(std::min(s.time_s, p.tau_rgr), 3600.0);
    d.rgr_avg = (rgr_inst - s.rgr_avg) / tau;
  }
  const double mc_buf_air = p.c_fruit_g * mc_fruit + p.c_leaf_g * mc_leaf + p.c_stem_g * mc_stem;  // 9.43-9.44

  // ---- state derivatives, Eq. 9.1-9.9 --------------------------------------------------------------------------
  d.c_buf = mc_airbuf - mc_fruit - mc_leaf - mc_stem - mc_buf_air;  // Eq. 9.1
  double out_c_prev = 0.0, out_n_prev = 0.0, mc_har = 0.0;
  for (int j = 0; j < kNDev; ++j) {
    const double out_c = rate * s.c_fruit[j];            // Eq. 9.34
    const double out_n = rate * s.n_fruit[j] * h_mn;     // Eq. 9.31
    d.c_fruit[j] = alloc[j] + out_c_prev - out_c - maint_f[j];  // Eq. 9.2
    d.n_fruit[j] = (j == 0 ? mn_set : out_n_prev) - out_n;       // Eq. 9.3
    out_c_prev = out_c;
    out_n_prev = out_n;
    if (j == kNDev - 1) mc_har = out_c;
  }
  d.c_leaf = mc_leaf - maint_leaf;                  // Eq. 9.4 (pruning applied after the step)
  d.c_stem = mc_stem - maint_stem;                  // Eq. 9.6
  d.dm_har = p.eta_c_dm * mc_har;                   // Eq. 9.7
  // Eq. 9.8; Righini Eq. 2 is printed without a base temperature, so t_base_dev defaults to 0 (see params note) [D]
  d.t_can_sum = (p.t_base_dev > 0 ? std::max(f.t_can - p.t_base_dev, 0.0) : f.t_can) / 86400.0;
  d.t_can24 = (p.k_24 * f.t_can - s.t_can24) / p.tau_24;  // Eq. 9.9 / A.2
  d.photo_cum = mc_airbuf;
  d.resp_growth_cum = mc_buf_air;
  d.resp_maint_cum = maint_total;
  d.time_s = 1.0;

  if (diag) {
    *diag = Fluxes{pg, rr, mc_airbuf, mc_fruit, mc_leaf, mc_stem, mc_buf_air, mn_set, mc_har, lai, par_can, rd};
  }
}

double carbon_residual(const VanthoorState& s) {
  double pools = s.c_buf + s.c_leaf + s.c_stem;
  for (int j = 0; j < kNDev; ++j) pools += s.c_fruit[j];
  // dm_har accumulates eta_c_dm * carbohydrate; the identity is stated in carbohydrate units (eta = 1 [M02 p. 269]).
  const double lhs = s.total0 + s.photo_cum;
  const double rhs = pools + s.resp_growth_cum + s.resp_maint_cum + s.dm_har + s.pruned_cum;
  return std::abs(lhs - rhs) / std::max(1.0, std::abs(lhs));
}

void step(const VanthoorParams& p, VanthoorState& s, const HourlyForcing& f, double dt) {
  const Vec y0 = to_vec(s);
  Vec k1, k2, k3, k4, tmp;
  VanthoorState d, st;
  auto eval = [&](const Vec& y, Vec& k) {
    st = from_vec(y);
    derivatives(p, st, f, d);
    k = to_vec(d);
  };
  eval(y0, k1);
  for (std::size_t i = 0; i < kN; ++i) tmp[i] = y0[i] + 0.5 * dt * k1[i];
  eval(tmp, k2);
  for (std::size_t i = 0; i < kN; ++i) tmp[i] = y0[i] + 0.5 * dt * k2[i];
  eval(tmp, k3);
  for (std::size_t i = 0; i < kN; ++i) tmp[i] = y0[i] + dt * k3[i];
  eval(tmp, k4);
  Vec y1;
  for (std::size_t i = 0; i < kN; ++i) y1[i] = y0[i] + dt / 6.0 * (k1[i] + 2.0 * k2[i] + 2.0 * k3[i] + k4[i]);
  const double total0 = s.total0;  // constant of the run, not an integrated quantity
  s = from_vec(y1);
  s.total0 = total0;

  // Leaf pruning, Eq. 9.46-9.47 [M02 p. 261], applied as an instantaneous post-step clamp in both switch modes [D].
  // Eq. B.5 [M02 p. 266, Table 9.2 p. 273, s = -5e-5] is NOT used: as printed it is two-sided (S > 0 below
  // C_Leaf^Max gives a negative pruning flow that creates leaf C) and would pin LAI at LAI_max from day 1,
  // contradicting the V1 results; GreenLight also uses a one-sided form (YIELD_Y_APPENDIX_CHECK.md section 2).
  const double c_leaf_max = p.lai_max / p.sla;
  if (s.c_leaf > c_leaf_max) {
    s.pruned_cum += s.c_leaf - c_leaf_max;
    s.c_leaf = c_leaf_max;
  }

  // Closure and non-negativity checks at every step.
  const double res = carbon_residual(s);
  if (!(res < 1e-8))
    throw std::runtime_error("yield: carbon closure violated, relative residual " + std::to_string(res));
  auto neg = [](double v, double scale) { return v < -1e-9 * std::max(1.0, scale) - 1e-9; };
  double fsum = 0.0, nsum = 0.0;
  for (int j = 0; j < kNDev; ++j) {
    fsum += s.c_fruit[j];
    nsum += s.n_fruit[j];
  }
  for (int j = 0; j < kNDev; ++j)
    if (neg(s.c_fruit[j], fsum) || neg(s.n_fruit[j], nsum))
      throw std::runtime_error("yield: negative fruit pool in stage " + std::to_string(j + 1));
  if (neg(s.c_leaf, s.c_leaf) || neg(s.c_stem, s.c_stem) || !(s.c_buf > -p.c_buf_max))
    throw std::runtime_error("yield: negative leaf/stem/buffer pool");
  if (!std::isfinite(s.c_buf) || !std::isfinite(s.t_can24))
    throw std::runtime_error("yield: non-finite state");
}

DailyYieldFrame make_frame(const VanthoorParams& p, const VanthoorState& s, int day, double n_plants) {
  DailyYieldFrame fr;
  fr.day = day;
  fr.t24 = s.t_can24;
  fr.t_sum = s.t_can_sum;
  fr.c_buf = s.c_buf;
  fr.c_leaf = s.c_leaf;
  fr.c_stem = s.c_stem;
  for (int j = 0; j < kNDev; ++j) {
    fr.sum_c_fruit += s.c_fruit[j];
    fr.sum_n_fruit += s.n_fruit[j];
  }
  fr.lai = p.sla * s.c_leaf;
  fr.dm_har_g_m2 = s.dm_har * 1e-3;
  fr.fresh_yield_kg_m2 = p.eta_dmfm * s.dm_har;  // Ch. 5 Eq. 5.4 / Table 5.1 [M02 pp. 126-128]
  fr.pruned_g_m2 = s.pruned_cum * 1e-3;
  fr.n_plants = n_plants;
  fr.carbon_residual = carbon_residual(s);
  const double np = n_plants > 0 ? n_plants : 1.0;
  fr.per_plant_c_leaf_g = fr.c_leaf * 1e-3 / np;
  fr.per_plant_c_stem_g = fr.c_stem * 1e-3 / np;
  fr.per_plant_sum_c_fruit_g = fr.sum_c_fruit * 1e-3 / np;
  fr.per_plant_fruit_n = fr.sum_n_fruit / np;
  fr.per_plant_dm_har_g = fr.dm_har_g_m2 / np;
  fr.per_plant_leaf_area_m2 = fr.lai / np;
  return fr;
}

}  // namespace cropsim::yield
