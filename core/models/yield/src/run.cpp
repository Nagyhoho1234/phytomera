// Daily commit loop around the fixed-step RK4 core, plus JSON/CSV frame output.
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <sstream>
#include <stdexcept>

#include <nlohmann/json.hpp>

#include "cropsim/yield/io.hpp"

namespace cropsim::yield {

RunResult run(const VanthoorParams& base, const ForcingSeries& forcing, const RunOptions& opt) {
  VanthoorParams p = base;
  for (const auto& [name, value] : opt.overrides) set_param(p, name, value);
  if (opt.n_plants > 0) p.n_plants = opt.n_plants;
  if (opt.lai_max > 0) p.lai_max = opt.lai_max;
  if (opt.dt_s > 0) p.dt_s = opt.dt_s;
  if (opt.smooth) p.smooth = *opt.smooth;
  if (!(p.dt_s > 0 && p.dt_s <= 3600)) throw std::invalid_argument("yield: dt_s must be in (0, 3600]");
  if (!(p.n_plants > 0)) throw std::invalid_argument("yield: n_plants must be positive");
  if (!(p.lai_max > 0)) throw std::invalid_argument("yield: lai_max must be positive");

  int days = opt.days;
  if (days <= 0) days = static_cast<int>(std::floor(forcing.span_s / 86400.0 + 1e-9));
  if (days <= 0) throw std::invalid_argument("yield: forcing covers less than one day");
  if (!forcing.cycle && days * 86400.0 > forcing.span_s + 1e-6)
    throw std::invalid_argument("yield: forcing covers " + std::to_string(forcing.span_s / 86400.0) +
                                " days but " + std::to_string(days) + " were requested");

  VanthoorState s;
  s.c_buf = opt.init.c_buf;
  s.c_leaf = opt.use_lai0 ? opt.init.lai0 / p.sla : opt.init.c_leaf;
  s.c_stem = opt.init.c_stem;
  s.t_can_sum = opt.init.t_can_sum;
  s.n_fruit[0] = opt.init.n_fruit1;
  if (opt.init.t_can24) {
    s.t_can24 = *opt.init.t_can24;
  } else {  // [D] 24 h time-weighted mean of the first 24 h of forcing (T_Can24 is a filter state, not a mean)
    double acc = 0, t = 0;
    while (t < 86400.0 - 1e-9) {
      double nb = 0;
      const auto& f = forcing.at(t, &nb);
      const double h = std::min(nb, 86400.0) - t;
      acc += f.t_can * h;
      t += h;
    }
    s.t_can24 = acc / 86400.0;
  }
  s.total0 = s.c_buf + s.c_leaf + s.c_stem;
  for (int j = 0; j < kNDev; ++j) s.total0 += s.c_fruit[j];

  RunResult res;
  res.n_plants = p.n_plants;
  res.lai_max = p.lai_max;
  res.dt_s = p.dt_s;
  res.smooth = p.smooth;
  double t = 0;
  for (int d = 1; d <= days; ++d) {
    const double day_end = d * 86400.0;
    const double dm0 = s.dm_har, ph0 = s.photo_cum;
    double t_acc = 0, par_acc = 0;
    while (day_end - t > 1e-7) {
      double nb = 0;
      const auto& f = forcing.at(t, &nb);
      double h = std::min({p.dt_s, nb - t, day_end - t});
      if (h <= 1e-9) h = std::min(p.dt_s, day_end - t);
      step(p, s, f, h);
      t_acc += f.t_can * h;
      par_acc += f.par * h;
      t += h;
      if (day_end - t < 1e-7) t = day_end;
    }
    auto fr = make_frame(p, s, d, p.n_plants);
    fr.t_mean = t_acc / 86400.0;
    fr.par_mean = par_acc / 86400.0;
    fr.harvest_g_m2_d = (s.dm_har - dm0) * 1e-3;
    fr.photo_g_m2_d = (s.photo_cum - ph0) * 1e-3;
    res.frames.push_back(fr);
  }
  res.closing = s;
  return res;
}

nlohmann::json frame_to_json(const DailyYieldFrame& f) {
  using nlohmann::json;
  return json{{"day", f.day},
              {"T_mean", f.t_mean},
              {"PAR_mean", f.par_mean},
              {"T24", f.t24},
              {"TSum", f.t_sum},
              {"C_Buf", f.c_buf},
              {"C_Leaf", f.c_leaf},
              {"C_Stem", f.c_stem},
              {"sum_C_Fruit", f.sum_c_fruit},
              {"sum_N_Fruit", f.sum_n_fruit},
              {"LAI", f.lai},
              {"DM_Har_g_m2", f.dm_har_g_m2},
              {"harvest_g_m2_d", f.harvest_g_m2_d},
              {"fresh_yield_kg_m2", f.fresh_yield_kg_m2},
              {"photo_g_m2_d", f.photo_g_m2_d},
              {"pruned_g_m2", f.pruned_g_m2},
              {"carbon_residual", f.carbon_residual},
              {"n_plants_m2", f.n_plants},
              {"per_plant",
               {{"C_Leaf_g", f.per_plant_c_leaf_g},
                {"C_Stem_g", f.per_plant_c_stem_g},
                {"sum_C_Fruit_g", f.per_plant_sum_c_fruit_g},
                {"fruit_n", f.per_plant_fruit_n},
                {"DM_Har_g", f.per_plant_dm_har_g},
                {"leaf_area_m2", f.per_plant_leaf_area_m2}}}};
}

std::string frames_to_csv(const std::vector<DailyYieldFrame>& frames) {
  std::ostringstream o;
  o << std::setprecision(17);
  o << "day,T_mean_degC,PAR_mean_umol_m2_s,T24_degC,TSum_degC_d,C_Buf_mg_m2,C_Leaf_mg_m2,C_Stem_mg_m2,"
       "sum_C_Fruit_mg_m2,sum_N_Fruit_m2,LAI,DM_Har_g_m2,harvest_g_m2_d,fresh_yield_kg_m2,photo_g_m2_d,"
       "pruned_g_m2,carbon_residual\n";
  for (const auto& f : frames)
    o << f.day << ',' << f.t_mean << ',' << f.par_mean << ',' << f.t24 << ',' << f.t_sum << ',' << f.c_buf << ','
      << f.c_leaf << ',' << f.c_stem << ',' << f.sum_c_fruit << ',' << f.sum_n_fruit << ',' << f.lai << ','
      << f.dm_har_g_m2 << ',' << f.harvest_g_m2_d << ',' << f.fresh_yield_kg_m2 << ',' << f.photo_g_m2_d << ','
      << f.pruned_g_m2 << ',' << f.carbon_residual << '\n';
  return o.str();
}

}  // namespace cropsim::yield
