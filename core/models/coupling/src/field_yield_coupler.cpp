// WOFOST 7.2 -> v2 architecture coupling (track C6b).  See field_yield_coupler.hpp and docs/YIELD_COUPLING.md section 6.
#include "cropsim/coupling/field_yield_coupler.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>

namespace cropsim::coupling {
namespace W = cropsim::yield::wofost;
using Json = nlohmann::json;

namespace {
constexpr double kPi = 3.14159265358979323846;

void require(bool ok, const std::string& what) {
  if (!ok) throw std::invalid_argument(what);
}

// Architecture development rate per day (development_v2.cpp): max(0, min(T, 35) - base) / (20 - base).
double dev_rate(double t, double base) { return std::max(0.0, std::min(t, 35.0) - base) / (20.0 - base); }

// Distributes `total` over a set in proportion to the weights; equal shares when all weights are zero.
std::vector<double> distribute(const std::vector<const FieldOrganIn*>& set, double total) {
  std::vector<double> share(set.size(), 0.0);
  double sum = 0;
  for (const auto* o : set) sum += std::max(0.0, o->weight);
  for (std::size_t i = 0; i < set.size(); ++i)
    share[i] = sum > 0 ? total * std::max(0.0, set[i]->weight) / sum : total / static_cast<double>(set.size());
  return share;
}

double rel(double a, double b) { return std::abs(a - b) / std::max(1e-300, std::abs(b)); }
}  // namespace

FieldYieldCoupler::FieldYieldCoupler(W::PreparedRun prepared, FieldOptions options)
    : prep_(std::move(prepared)), opt_(std::move(options)) {
  crop_ = W::wofost_profile_crop(prep_.profile_id);
  leaf_size_sourced_ = (crop_ == "maize");  // [M] rank profile
  n_ = opt_.n_plants > 0 ? opt_.n_plants : (crop_ == "potato" ? 4.4 : 7.9);
  dvsend_ = prep_.loaded.crop.dvsend > 1.0 ? prep_.loaded.crop.dvsend : 2.0;
  require(opt_.leaf_area_cap_ratio >= 1.0, "leaf_area_cap_ratio must be >= 1");
  require(opt_.kernel_rule == "ceres_maize" || opt_.kernel_rule == "andrade1999",
          "yield.kernel_rule must be ceres_maize or andrade1999");
  result_ = W::run(prep_.cfg, prep_.loaded.crop, prep_.loaded.soil, prep_.rows);
  require(!result_.frames.empty(), "the yield model produced no day");
}

double FieldYieldCoupler::mean_temperature(int arch_day) const {
  require(arch_day >= 1 && arch_day <= static_cast<int>(prep_.rows.size()), "no forcing for architecture day " + std::to_string(arch_day));
  return prep_.rows[static_cast<std::size_t>(arch_day - 1)].temp();
}

int FieldYieldCoupler::day_of(const std::optional<W::Date>& d) const {
  if (!d) return 0;
  return static_cast<int>(d->serial() - prep_.cfg.start_date.serial()) + 1;
}

Json FieldYieldCoupler::kernel_rule(int silking_day, int* count) const {
  const auto& frames = result_.frames;
  const int n_frames = static_cast<int>(frames.size());
  // CERES-Maize stage 4 [M maize-095 p. 86]: silking until 170 degC d (base 8 degC) have accumulated.
  double sumdtt = 0, dm_sum = 0;
  int idurp = 0, k = silking_day;
  for (; k <= n_frames && sumdtt < 170.0; ++k) {
    const double tm = prep_.rows[static_cast<std::size_t>(k - 1)].temp();
    sumdtt += std::max(0.0, std::min(tm, 34.0) - 8.0);  // DTT without the supra-optimal decline [D simplification]
    dm_sum += frames[static_cast<std::size_t>(k - 1)].dmi * 0.1 / n_;  // g DM per plant per day
    ++idurp;
  }
  const bool window_complete = sumdtt >= 170.0;
  const double g2 = opt_.kernel_g2;
  // PSKER (mg plant-1 d-1).  CERES: SUMP * 1000 / IDURP * 3.4 / 5.0 [M maize-095 p. 86, p. 90].  The factor converts the RUE-5.0
  // carbon supply to the older RUE-3.4 basis on which the constants 195 and 1213.2 were fitted, so it is applied to WOFOST's
  // DMI as well (review E5/C6b: omitting it raised PSKER by 47 % and the kernel count from 422 to 488).  Both are reported.
  const double psker_unscaled = idurp > 0 ? dm_sum * 1000.0 / idurp : 0.0;
  const double psker = psker_unscaled * 3.4 / 5.0;
  const double gpp_unscaled = std::max(0.0, g2 * (psker_unscaled - 195.0) / (1213.2 + psker_unscaled - 195.0));
  const double gpp = std::max(0.0, g2 * (psker - 195.0) / (1213.2 + psker - 195.0));
  double ears = 1.0;  // ears per plant: CERES barrenness EARS/PLANTS
  if (gpp < 0.55 * g2) ears = gpp < 50.0 ? 0.0 : std::pow((gpp - 50.0) / (g2 - 50.0), 0.33);
  // Andrade et al. 1999 [M maize-082 p. 4 Fig. 4]: K = 567 - 1531 exp(-PGR/1.2), PGR over -10..+20 d around silking.
  double pgr_sum = 0;
  int pgr_n = 0;
  for (int d = silking_day - 10; d <= silking_day + 20; ++d) {
    if (d < 1 || d > n_frames) continue;
    pgr_sum += frames[static_cast<std::size_t>(d - 1)].dmi * 0.1 / n_;
    ++pgr_n;
  }
  const double pgr = pgr_n > 0 ? pgr_sum / pgr_n : 0.0;
  const double k_andrade = std::clamp(567.0 - 1531.0 * std::exp(-pgr / 1.2), 0.0, 700.0);
  const bool ceres = opt_.kernel_rule == "ceres_maize";
  const double chosen = ceres ? gpp : k_andrade;
  *count = std::max(1, static_cast<int>(std::lround(chosen)));  // never 0: the ear and its yield anchor stay [D]
  return Json{{"rule", opt_.kernel_rule},
              {"silking_day", silking_day},
              {"window_days", idurp},
              {"window_complete", window_complete},
              {"sum_dtt_degC_d", sumdtt},
              {"psker_mg_plant_d", psker},
              {"psker_without_3p4_5p0_mg_plant_d", psker_unscaled},
              {"ceres_gpp_without_3p4_5p0_kernels_plant", gpp_unscaled},
              {"g2_kernels_plant", g2},
              {"ceres_gpp_kernels_plant", gpp},
              {"ceres_ears_per_plant", ears},
              {"ceres_ears_applied", false},  // computed only: the single-ear anchor wins (rule 4)
              {"andrade_pgr_basis", "total DMI incl. roots (Andrade's PGR is a shoot growth rate) [D]"},
              {"pgr_g_plant_d", pgr},
              {"andrade_kernels_plant", k_andrade},
              {"kernel_count", *count}};
}

TimingPlan FieldYieldCoupler::plan_timing(const ArchClock& clock) const {
  const auto& frames = result_.frames;
  const int n = static_cast<int>(frames.size());
  const auto& sum = result_.summary;
  const double base = clock.base_temp;
  TimingPlan plan;
  plan.last_day = n;

  std::vector<double> rate(static_cast<std::size_t>(n) + 1, 0.0), germ(static_cast<std::size_t>(n) + 1, 0.0);
  for (int k = 1; k <= n; ++k) {
    rate[static_cast<std::size_t>(k)] = dev_rate(mean_temperature(k), base);
    germ[static_cast<std::size_t>(k)] = germ[static_cast<std::size_t>(k) - 1] + rate[static_cast<std::size_t>(k)];
  }
  const int e_y = day_of(sum.doe);
  require(e_y >= 1 && e_y <= n, "the yield model crop did not emerge within the weather window");

  // Emergence: choose the integer reference so that the architecture's germination clock fires on the Y emergence day.
  const auto arch_emerge = [&](int r) {
    for (int k = 1; k <= n; ++k)
      if (germ[static_cast<std::size_t>(k)] >= r - 1e-9) return k;
    return n + 1000;
  };
  int best_r = 0, best_diff = std::numeric_limits<int>::max();
  const int r_lo = std::max(0, static_cast<int>(std::floor(germ[static_cast<std::size_t>(e_y)])) - 1);
  const int r_hi = static_cast<int>(std::ceil(germ[static_cast<std::size_t>(e_y)])) + 1;
  for (int r = r_lo; r <= r_hi; ++r) {
    const int diff = std::abs(arch_emerge(r) - e_y);
    if (diff < best_diff) {
      best_diff = diff;
      best_r = r;
    }
  }
  plan.emergence_ref_day = best_r;
  const int e_a = arch_emerge(best_r);
  plan.events.push_back({{"event", "emergence"}, {"y_day", e_y}, {"y_date", sum.doe->iso()}, {"architecture_day", e_a},
                         {"offset_days", e_a - e_y}});

  // Architecture development-day clock after emergence (development_v2.cpp: accumulates on days after emergence).
  std::vector<double> dev(static_cast<std::size_t>(n) + 1, 0.0);
  for (int k = 1; k <= n; ++k)
    dev[static_cast<std::size_t>(k)] =
        k > e_a ? dev[static_cast<std::size_t>(k) - 1] + rate[static_cast<std::size_t>(k)] : 0.0;
  const auto first_day_reaching = [&](double threshold) {  // first day with dev >= threshold - 1e-9
    for (int k = 1; k <= n; ++k)
      if (dev[static_cast<std::size_t>(k)] >= threshold - 1e-9) return k;
    return n + 1000;
  };
  const auto date_of = [&](int k) { return W::Date::from_serial(prep_.cfg.start_date.serial() + k - 1).iso(); };
  const auto first_dvs1 = [&]() {
    for (int k = 1; k <= n; ++k)
      if (frames[static_cast<std::size_t>(k) - 1].dvs >= 1.0 - 1e-9) return k;
    return 0;
  };
  // Integer reference day (flowering_day, physiological_maturity_day): the candidate whose architecture trigger day is
  // closest to the Y day.
  const auto integer_reference = [&](int y_day, const std::string& name) {
    const double target = dev[static_cast<std::size_t>(y_day)] + best_r;
    int best_v = static_cast<int>(std::floor(target + 1e-9)), best = std::numeric_limits<int>::max(), best_pred = 0;
    for (int v = static_cast<int>(std::floor(target + 1e-9)) - 1; v <= static_cast<int>(std::ceil(target)) + 1; ++v) {
      const int pred = first_day_reaching(v - best_r);
      const int diff = std::abs(pred - y_day);
      if (diff < best) {
        best = diff;
        best_v = v;
        best_pred = pred;
      }
    }
    plan.events.push_back({{"event", name}, {"y_day", y_day}, {"y_date", date_of(y_day)},
                           {"architecture_day", best_pred}, {"offset_days", best_pred - y_day}});
    return best_v;
  };

  const int k1 = first_dvs1();
  if (crop_ == "potato") {
    if (k1 > 0) {
      // BBCH 40 tuber induction = first day with DVS >= 1 (FOTB becomes non-zero) [D]; exact double reference.
      const double v = best_r + dev[static_cast<std::size_t>(k1)] - 1e-9;
      plan.tuber_initiation = v;
      plan.events.push_back({{"event", "tuber_initiation"}, {"y_day", k1}, {"y_date", date_of(k1)},
                             {"architecture_day", first_day_reaching(v - best_r)},
                             {"offset_days", first_day_reaching(v - best_r) - k1}});
    } else {
      plan.events.push_back({{"event", "tuber_initiation"}, {"y_day", nullptr}, {"note", "DVS 1 not reached in the run"}});
    }
  } else if (k1 > 0) {
    plan.flowering_day = integer_reference(k1, "silking");
    int count = 0;
    plan.kernel_rule = kernel_rule(k1, &count);
    plan.kernel_count = count;
  } else {
    plan.events.push_back({{"event", "silking"}, {"y_day", nullptr}, {"note", "DVS 1 not reached in the run"}});
  }
  if (sum.finish_type == "maturity")
    plan.maturity_day = integer_reference(n, "physiological_maturity");
  else
    plan.events.push_back({{"event", "physiological_maturity"}, {"y_day", nullptr},
                           {"note", "run ended by " + sum.finish_type + " before DVS 2; the architecture's own maturity "
                                    "reference is disabled"}});
  return plan;
}

Json FieldYieldCoupler::parameters_json() const {
  auto p = [](const char* name, Json v, const char* unit, const char* conf, const char* src, const char* note) {
    return Json{{"name", name}, {"v", std::move(v)}, {"unit", unit}, {"conf", conf}, {"src", src}, {"note", note}};
  };
  Json out = Json::array();
  out.push_back(p("n_plants_m2", n_, "plants m-2", opt_.n_plants > 0 ? "D" : "M",
                  crop_ == "potato" ? "potato-033 p. 123" : "maize-092 p. 6",
                  opt_.n_plants > 0 ? "run spec value" : "crop default density"));
  out.push_back(p("leaf_area_cap_ratio", opt_.leaf_area_cap_ratio, "-", "D", "resources_v2.cpp growth clamp",
                  "largest drawn / template leaf area per leaf (E5)"));
  if (crop_ == "potato") {
    out.push_back(p("tuber_dmc_intercept", opt_.tuber_dmc_intercept, "g g-1", "M", "potato-031 p. 8 Eq. 4", "Tdmc = a*HI + 11 %"));
    out.push_back(p("tuber_dmc_slope", opt_.tuber_dmc_slope, "g g-1 per HI", "M", "potato-031 p. 8",
                    "a = 15 %, example inside the printed range 6-20"));
    out.push_back(p("tuber_dmc_max", opt_.tuber_dmc_max, "g g-1", "M", "potato-031 p. 8", "upper end of the 16-26 % range"));
    out.push_back(p("tuber_density_g_cm3", opt_.tuber_density_g_cm3, "g cm-3", "E", "", "specific gravity of potato tubers, displayed radius only"));
    out.push_back(p("tuber_count", "architecture template", "count", "E", "potato.yaml tuber_count",
                    "Y does not predict tuber number (potato-031 p. 7)"));
  } else {
    out.push_back(p("kernel_rule", opt_.kernel_rule, "", "D", "maize-095 p. 86 / maize-082 p. 4", "kernel number rule"));
    out.push_back(p("kernel_g2", opt_.kernel_g2, "kernels plant-1", "E", "maize-095 Table 3.4 pp. 61-62",
                    "about the mean (699) of the 21 printed values, range 520-834; the WOFOST maize case names no cultivar"));
    out.push_back(p("kernel_dmc", opt_.kernel_dmc, "g g-1", "D", "", "standard 14 % moisture grain basis; black-layer moisture not modelled"));
  }
  return out;
}

FieldDayResult FieldYieldCoupler::advance(int arch_day, const std::vector<FieldOrganIn>& organs) {
  require(arch_day >= 1 && arch_day <= last_day(), "architecture day " + std::to_string(arch_day) + " is outside the yield run");
  work_ = committed_;
  require(arch_day == work_.last_day + 1, "days must be advanced consecutively");
  State& s = work_;
  s.last_day = arch_day;
  const auto& f = result_.frames[static_cast<std::size_t>(arch_day) - 1];
  const double c = 0.1 / n_;  // kg ha-1 -> g plant-1

  FieldDayResult r;
  r.frame = f;
  r.leaf_dm_y = f.wlv * c;
  r.stem_dm_y = f.wst * c;
  r.root_dm_y = f.wrt * c;
  r.storage_dm_y = f.wso * c;
  r.leaf_area_y_m2 = f.lai / n_;
  r.harvest_index = f.tagp > 0 ? f.twso / f.tagp : 0.0;
  const double dead_now = std::max(0.0, f.twlv - f.wlv) * c;
  const double dead_before = arch_day >= 2 ? std::max(0.0, result_.frames[static_cast<std::size_t>(arch_day) - 2].twlv -
                                                              result_.frames[static_cast<std::size_t>(arch_day) - 2].wlv) * c
                                           : 0.0;
  r.dead_leaf_dm_g = dead_now;
  s.dead_debt_g += std::max(0.0, dead_now - dead_before);

  std::vector<const FieldOrganIn*> leaves, stems, roots, storage;
  for (const auto& o : organs) {
    switch (o.kind) {
      case FieldOrganKind::leaf: leaves.push_back(&o); break;
      case FieldOrganKind::stem: stems.push_back(&o); break;
      case FieldOrganKind::root: roots.push_back(&o); break;
      case FieldOrganKind::storage: storage.push_back(&o); break;
    }
  }

  // ---- leaf removal: dead leaf matter of Y (SPAN classes) removes the oldest live leaves whole [D], never the last one.
  if (s.dead_debt_g > 0 && leaves.size() > 1) {
    std::vector<const FieldOrganIn*> by_age = leaves;
    std::stable_sort(by_age.begin(), by_age.end(), [](const FieldOrganIn* a, const FieldOrganIn* b) {
      return a->birth_day != b->birth_day ? a->birth_day < b->birth_day : a->id < b->id;
    });
    for (const auto* leaf : by_age) {
      if (leaves.size() - r.remove_leaves.size() <= 1 || leaf->prev_dry_g <= 0 || leaf->prev_dry_g > s.dead_debt_g) break;
      s.dead_debt_g -= leaf->prev_dry_g;
      r.remove_leaves.push_back(leaf->id);
    }
    s.leaves_removed += static_cast<int>(r.remove_leaves.size());
    std::vector<const FieldOrganIn*> kept;
    for (const auto* leaf : leaves)
      if (std::find(r.remove_leaves.begin(), r.remove_leaves.end(), leaf->id) == r.remove_leaves.end()) kept.push_back(leaf);
    leaves.swap(kept);
  }

  // ---- leaves: dry matter in proportion to the potential area; area = Y's LAI / n water-filled over the leaves with the
  // cap ratio of E5 (the drawn leaf may exceed the template leaf up to the cap), the rest is unplaced.
  r.leaf_count = static_cast<int>(leaves.size());
  double dm_sum = 0;
  if (!leaves.empty()) {
    const auto dm = distribute(leaves, r.leaf_dm_y);
    std::vector<double> weights, caps;
    for (const auto* l : leaves) {
      weights.push_back(l->weight);
      // E5/B1: [E]-sized leaves (potato) may be enlarged up to the [D] ratio of their template size; maize leaf sizes
      // are mapped [M] (maize-052 p7, maize-057 p3), so a leaf is never drawn beyond its sourced size at its current age.
      double cap = l->full_area_m2 > 0 ? l->full_area_m2 * opt_.leaf_area_cap_ratio : 0.0;
      if (leaf_size_sourced_) cap = std::max(1e-12, std::min(cap > 0 ? cap : l->weight, l->weight));
      caps.push_back(cap);
    }
    const auto area = allocate_leaf_area(r.leaf_area_y_m2, weights, caps, &r.leaf_area_unplaced_m2);
    for (std::size_t i = 0; i < leaves.size(); ++i) {
      FieldOrganOut o;
      o.id = leaves[i]->id;
      o.dry_g = dm[i];
      o.area_m2 = area[i];
      r.leaf_area_placed_m2 += area[i];
      if (leaf_size_sourced_ && leaves[i]->weight > 0) r.leaf_ratio_vs_current_max = std::max(r.leaf_ratio_vs_current_max, area[i] / leaves[i]->weight);
      if (leaves[i]->full_area_m2 > 0) r.leaf_ratio_max = std::max(r.leaf_ratio_max, area[i] / leaves[i]->full_area_m2);
      dm_sum += dm[i];
      r.organs.push_back(o);
    }
    r.leaf_dm_unplaced = r.leaf_dm_y - dm_sum;
  } else {
    r.leaf_dm_unplaced = r.leaf_dm_y;
    r.leaf_area_unplaced_m2 = r.leaf_area_y_m2;
  }
  r.closure.leaf = rel(dm_sum + r.leaf_dm_unplaced, r.leaf_dm_y);

  // ---- stems and roots: potential structural mass weights
  const auto place = [&](const std::vector<const FieldOrganIn*>& set, double total, double* unplaced, double* residual) {
    if (set.empty()) {
      *unplaced = total;
      *residual = 0;
      return;
    }
    const auto share = distribute(set, total);
    double sum_dm = 0;
    for (std::size_t i = 0; i < set.size(); ++i) {
      FieldOrganOut o;
      o.id = set[i]->id;
      o.dry_g = share[i];
      sum_dm += share[i];
      r.organs.push_back(o);
    }
    *unplaced = 0;
    *residual = rel(sum_dm, total);
  };
  double res = 0;
  place(stems, r.stem_dm_y, &r.stem_dm_unplaced, &res);
  r.closure.stem = res;
  place(roots, r.root_dm_y, &r.root_dm_unplaced, &res);
  r.closure.root = res;

  // ---- storage organs: tubers (potato) or kernels (maize); Y's WSO per plant
  r.storage_count = static_cast<int>(storage.size());
  const double maturity = std::clamp((f.dvs - 1.0) / std::max(1e-9, dvsend_ - 1.0), 0.0, 1.0);
  if (crop_ == "potato") {
    const double dmc = std::min(opt_.tuber_dmc_max, opt_.tuber_dmc_intercept + opt_.tuber_dmc_slope * r.harvest_index);
    r.storage_fresh_per_dry = 1.0 / dmc;
  } else {
    r.storage_fresh_per_dry = 1.0 / opt_.kernel_dmc;
  }
  if (storage.empty()) {
    r.storage_dm_unplaced = r.storage_dm_y;
  } else {
    // Weights: equal at initiation, then each tuber's existing mass^(2/3) [D]; a new organ enters at the smallest
    // existing weight.  Kernels share equally.
    std::vector<double> w(storage.size(), 1.0);
    if (crop_ == "potato") {
      double smallest = std::numeric_limits<double>::max();
      for (std::size_t i = 0; i < storage.size(); ++i)
        if (storage[i]->prev_dry_g > 0) smallest = std::min(smallest, std::pow(storage[i]->prev_dry_g, 2.0 / 3.0));
      for (std::size_t i = 0; i < storage.size(); ++i)
        w[i] = storage[i]->prev_dry_g > 0 ? std::pow(storage[i]->prev_dry_g, 2.0 / 3.0)
                                          : (smallest < std::numeric_limits<double>::max() ? smallest : 1.0);
    }
    double wsum = 0;
    for (double x : w) wsum += x;
    double sum_dm = 0;
    for (std::size_t i = 0; i < storage.size(); ++i) {
      FieldOrganOut o;
      o.id = storage[i]->id;
      o.dry_g = r.storage_dm_y * w[i] / wsum;
      o.fresh_g = o.dry_g * r.storage_fresh_per_dry;
      o.maturity = maturity;
      if (crop_ == "potato" && o.fresh_g > 0)
        o.radius_m = std::cbrt(3.0 * (o.fresh_g / opt_.tuber_density_g_cm3) / (4.0 * kPi)) / 100.0;
      sum_dm += o.dry_g;
      r.organs.push_back(o);
    }
    r.storage_dm_unplaced = r.storage_dm_y - sum_dm;
    r.closure.storage = rel(sum_dm + r.storage_dm_unplaced, r.storage_dm_y);
  }
  return r;
}

}  // namespace cropsim::coupling
