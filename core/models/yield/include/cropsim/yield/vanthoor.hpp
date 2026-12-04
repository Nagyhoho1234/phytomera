// Vanthoor (2011) tomato yield model, stand model per m2 of ground (CropSim yield model Y, profile
// "yield-vanthoor").  Equations: Vanthoor 2011 PhD thesis Ch. 9 pp. 245-273 [M02] (journal version Vanthoor
// et al. 2011, Biosyst. Eng. 110:378 [M03]).  Units are those of the thesis: mg CH2O m-2 (ground), seconds.
// Paper content is data; every equation below cites map id + physical PDF page.  Provenance flags:
// [M] mapped from a paper, [E] estimate, [D] design decision, [?] unknown.
#pragma once

#include <array>
#include <cstddef>
#include <string>
#include <vector>

namespace cropsim::yield {

inline constexpr int kNDev = 50;  // fruit development stages (n_Dev), assumption of the thesis [M02 p. 271 T9.1]

// Every Table 9.1 / 9.2 symbol, SI-like units as printed.  Values come only from the parameter YAML
// (data/params/yield/tomato/vanthoor2011.yaml), see params_io.hpp.
struct VanthoorParams {
  // --- photosynthesis (Eq. 9.10-9.23) [M02 pp. 250-254, 269-272]
  double alpha = 0, theta = 0, rho_can = 0, rho_flr = 0, eta_co2air_stom = 0, eta_glob_par = 0, tau_gh = 0;
  double c_gamma = 0, e_j = 0, h_deact = 0, s_entropy = 0, j25_leaf_max = 0, k1 = 0, k2 = 0, m_ch2o = 0;
  double r_g = 0, t25_k = 0, sla = 0;
  // --- buffer and carbohydrate allocation (Eq. 9.11, 9.24-9.28)
  double c_buf_max = 0, c_buf_min = 0, rg_fruit = 0, rg_leaf = 0, rg_stem = 0;
  double gt_slope = 0, gt_intercept = 0;  // Eq. 9.28 g_Tcan24 = slope*T24 + intercept
  double t_sum_start = 0, t_sum_end = 0;
  double t_base_24 = 0, t_opt1_24 = 0, t_opt2_24 = 0, t_max_24 = 0;
  double t_base_inst = 0, t_opt1_inst = 0, t_opt2_inst = 0, t_max_inst = 0;
  // --- fruit boxcar (Eq. 9.29-9.42)
  double c1_fruit_set = 0, c2_fruit_set = 0, r_maxfrtset = 0, c_dev1 = 0, c_dev2 = 0, g_max = 0;
  double gm_a = 0, gm_b = 0, gb_a = 0, gb_b = 0;  // M = gm_a + gm_b*FGP ; B = 1/(gb_a + gb_b*M)
  // --- respiration (Eq. 9.43-9.45)
  double c_fruit_m = 0, c_fruit_g = 0, c_leaf_m = 0, c_leaf_g = 0, c_stem_m = 0, c_stem_g = 0;
  double q10_m = 0, c_rgr = 0;
  // --- misc
  double eta_c_dm = 0, tau_24 = 0, k_24 = 0, eta_dmfm = 0;
  // --- smooth switches (Appendix B, Table 9.2 [M02 pp. 265-266, 273])
  double s_buf_airbuf = 0, s_buf_buforg = 0, s_tsum_mn = 0;
  double s_tcan_min = 0, k_tcan_min = 0, s_tcan_max = 0, k_tcan_max = 0;
  double s_tcan24_min = 0, k_tcan24_min = 0, s_tcan24_max = 0, k_tcan24_max = 0;
  double s_fruitset = 0, k_fruitset = 0, smooth_eps_b6 = 0;
  // --- scenario defaults (overridable by the run spec)
  double n_plants = 0;  // plants m-2
  double lai_max = 0;   // m2 m-2 (management)
  // --- numerics [D]
  double r_dev_floor = 0;  // s-1, numerical lower bound of r_Dev at very low T24
  double rgr_const = 0;    // s-1 [D]: constant RGR in Eq. 9.45 (GreenLight value 3e-6), used when rgr_mode == 0
  // RGR rule of Eq. 9.45 [D]: 0 = constant rgr_const (GreenLight); 1 = organ buffer inflow / organ C (C1 memo);
  // 2 = net relative growth rate of the crop averaged over the preceding tau_rgr (Heuvelink 1996, the source
  // Vanthoor cites for Eq. 9.45, with f = 33 d = c_RGR [tomato-072 pp. 113, 237; M02 p. 260]).
  double rgr_mode = 0;
  double gross_mode = 0;   // [D] Eq. 9.12: 0 = as printed (P already net, R subtracted again); 1 = gross J*C/(4(C+2G))
  double tau_rgr = 0;      // s, averaging period of the crop RGR (Heuvelink: 5 d) for rgr_mode == 2

  // --- determinate-habit / dwarf-cultivar extension (Righini et al. 2026, A2-030 p. 8, Eqs. 2-6, Table 4) [D].
  // All four default to "off", so the Vanthoor 2011 behaviour is unchanged unless a parameter set enables them.
  double t_base_dev = 0;           // degC; > 0: dT_CanSum/dt = max(T_Can - t_base_dev, 0)/86400 (default 0: Eq. 9.8, T_Can/86400)
  double t_sum_final = 0;          // degC d; > 0: fruit set, fruit and organ growth stop beyond this T_CanSum (Eqs. 3, 4, 6)
  double s_tsum_final = 0.05;      // 1/(degC d), logistic slope of h_Tsum24Final: S = 1/(1+exp(s (T_Sum - T_Sum^Final))), 0.05 = |s_Tsum_MN| of Table 9.2 mirrored [D]
  double h24_from_cardinals = 0;   // 1: smooth h_Tcan24 switches rebuilt from t_*_24 so that they give 3 %/97 % at the cardinal temperatures

  bool smooth = true;      // smooth (thesis, default) or hard switches
  double dt_s = 60.0;      // fixed RK4 inner step [D, memo section 3]
};

// 106 states of the thesis plus the carbon ledger used for the closure check.
struct VanthoorState {
  double c_buf = 0, c_leaf = 0, c_stem = 0, dm_har = 0, t_can24 = 0, t_can_sum = 0;
  std::array<double, kNDev> c_fruit{}, n_fruit{};
  // Ledger (integrated together with the states by the same RK4 scheme), mg CH2O m-2 unless noted.
  double photo_cum = 0;        // integral of MC_AirBuf
  double resp_growth_cum = 0;  // integral of MC_BufAir (growth respiration, Eq. 9.43)
  double resp_maint_cum = 0;   // integral of sum of MC_OrgAir (Eq. 9.45)
  double pruned_cum = 0;       // leaf carbohydrate removed by pruning (Eq. 9.47)
  double total0 = 0;           // C_Buf + organs at t0
  double rgr_avg = 0;          // s-1, running mean of the crop net RGR (rgr_mode 2; auxiliary, not a carbon pool)
  double time_s = 0;           // model time since start
};

struct HourlyForcing {
  double t_can = 20;      // degC canopy temperature
  double par = 0;         // umol photons m-2 s-1: above canopy, or absorbed by the canopy if par_is_absorbed
  double co2 = 370;       // umol mol-1
  bool par_is_absorbed = false;  // [D] V2 feeds the thesis "PAR absorbed by the crop" directly as PAR_Can
  double n_plants = 0;    // plants (stems) m-2; 0 = use VanthoorParams::n_plants (optional forcing column n_plants_m2) [D]
};

struct Fluxes {  // diagnostic instantaneous fluxes, mg CH2O m-2 s-1 unless noted
  double p = 0, r = 0, mc_airbuf = 0, mc_buf_fruit = 0, mc_buf_leaf = 0, mc_buf_stem = 0, mc_buf_air = 0;
  double mn_set = 0, mc_fruit_har = 0, lai = 0, par_can = 0, r_dev = 0;
};

// Right-hand side of Eq. 9.1-9.9 (+ ledger derivatives).  d is overwritten.
void derivatives(const VanthoorParams& p, const VanthoorState& s, const HourlyForcing& f, VanthoorState& d,
                 Fluxes* diag = nullptr);

// One RK4 step of length dt (s) with forcing constant over the step.  Pruning (Eq. 9.47) is applied as an
// exact post-step clamp (instantaneous removal, the s -> inf limit of the smooth form B.5) [D].
// Throws std::runtime_error when the carbon identity or non-negativity of a pool is violated.
void step(const VanthoorParams& p, VanthoorState& s, const HourlyForcing& f, double dt_s);

// Relative carbon-identity residual:  |C0 + int(P-R) - (sum pools + resp + harvest + pruned)| / scale.
double carbon_residual(const VanthoorState& s);

// Helper functions exposed for unit tests (V0 anchors).
double trapezoid(double t, double base, double opt1, double opt2, double max);
double h_tcan24(const VanthoorParams& p, double t24);   // Fig. 3.3, smooth/hard according to p.smooth
double h_tsum24_final(const VanthoorParams& p, double t_sum);  // Righini Eq. 5 (1 before t_sum_final, 0 after) [D]
double h_tcan(const VanthoorParams& p, double t);
double fruit_set_max(const VanthoorParams& p, double t24, double n_plants);   // fruits m-2 s-1, Eq. 9.30
double r_dev(const VanthoorParams& p, double t24);                           // s-1, Eq. 9.32
double fgp_days(const VanthoorParams& p, double t24);                        // Eq. 9.39
double g_tcan24(const VanthoorParams& p, double t24);                        // Eq. 9.28
double w_fruit1_pot(const VanthoorParams& p, double t24);                    // mg CH2O fruit-1 [D]

struct DailyYieldFrame {
  int day = 0;                // 1-based day index since start
  double t_mean = 0, par_mean = 0;
  double t24 = 0, t_sum = 0;  // degC, degC d
  double c_buf = 0, c_leaf = 0, c_stem = 0;   // mg CH2O m-2
  double sum_c_fruit = 0, sum_n_fruit = 0;    // mg CH2O m-2, fruits m-2
  double lai = 0;
  double dm_har_g_m2 = 0;       // cumulative harvested dry matter
  double harvest_g_m2_d = 0;    // harvest during this day
  double fresh_yield_kg_m2 = 0;
  double photo_g_m2_d = 0;      // gross P - R during this day, g CH2O
  double pruned_g_m2 = 0;       // cumulative
  double n_plants = 0;
  double carbon_residual = 0;
  // per plant
  double per_plant_c_leaf_g = 0, per_plant_c_stem_g = 0, per_plant_sum_c_fruit_g = 0, per_plant_fruit_n = 0,
         per_plant_dm_har_g = 0, per_plant_leaf_area_m2 = 0;
};

DailyYieldFrame make_frame(const VanthoorParams& p, const VanthoorState& s, int day, double n_plants);

}  // namespace cropsim::yield
