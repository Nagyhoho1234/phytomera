// Y -> architecture coupling.  See the header and docs/YIELD_COUPLING.md for the rules and their provenance.
#include "cropsim/coupling/yield_coupler.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <string>

#include "cropsim/coupling/leaf_area.hpp"

namespace cropsim::coupling {
namespace Y = cropsim::yield;

namespace {

// De Koning / Gompertz potential cumulative fruit mass W(t) (mg CH2O) at age t days: the antiderivative of Eq. 9.38,
// the same function Y uses for w_fruit1_pot [M: M02 pp. 258-259 Eq. 9.35, 9.38-9.41].  Duplicated here because Y keeps
// its Gompertz helper internal; parameters come from the same VanthoorParams.
struct Gomp {
  double fgp, m, b, gmax;
  double w(double t) const { return gmax * std::exp(-std::exp(-b * (t - m))); }
};
Gomp gomp(const Y::VanthoorParams& p, double t24) {
  Gomp g;
  g.fgp = Y::fgp_days(p, t24);
  g.m = p.gm_a + p.gm_b * g.fgp;
  g.b = 1.0 / std::max(p.gb_a + p.gb_b * g.m, 1e-3);
  g.gmax = p.g_max;
  return g;
}

void require(bool ok, const std::string& what) {
  if (!ok) throw std::invalid_argument("yield coupling: " + what);
}

}  // namespace

YieldArchitectureCoupler::YieldArchitectureCoupler(Y::LoadedParams params, Y::ForcingSeries forcing, Options options)
    : loaded_(std::move(params)), p_(loaded_.p), forcing_(std::move(forcing)), opt_(std::move(options)) {
  for (const auto& [name, value] : opt_.overrides) Y::set_param(p_, name, value);
  if (opt_.n_plants > 0) p_.n_plants = opt_.n_plants;
  if (opt_.lai_max > 0) p_.lai_max = opt_.lai_max;
  if (opt_.dt_s > 0) p_.dt_s = opt_.dt_s;
  if (opt_.smooth) p_.smooth = *opt_.smooth;
  require(p_.dt_s > 0 && p_.dt_s <= 3600, "dt_s must be in (0, 3600]");
  require(p_.n_plants > 0, "n_plants must be positive");
  require(p_.lai_max > 0, "lai_max must be positive");
  require(opt_.start_day >= 1, "start_day must be >= 1");
  int days = opt_.days;
  if (days <= 0) days = static_cast<int>(std::floor(forcing_.span_s / 86400.0 + 1e-9));
  require(days > 0, "forcing covers less than one day");
  require(forcing_.cycle || days * 86400.0 <= forcing_.span_s + 1e-6,
          "forcing covers " + std::to_string(forcing_.span_s / 86400.0) + " days but " + std::to_string(days) +
              " were requested");
  last_day_ = opt_.start_day + days - 1;
}

double YieldArchitectureCoupler::mean_temperature(int arch_day) const {
  require(active(arch_day), "architecture day " + std::to_string(arch_day) + " is outside the forcing window");
  const double t0 = (arch_day - opt_.start_day) * 86400.0, t1 = t0 + 86400.0;
  double acc = 0, t = t0;
  while (t1 - t > 1e-7) {
    double nb = 0;
    const auto& f = forcing_.at(t, &nb);
    double h = std::min(nb, t1) - t;
    if (h <= 1e-9) h = t1 - t;
    acc += f.t_can * h;
    t += h;
  }
  return acc / 86400.0;
}

void YieldArchitectureCoupler::initialise(State& s, const InitHint& hint) const {
  Y::VanthoorState y;
  y.c_buf = opt_.c_buf_mg_m2.value_or(0.0);
  if (opt_.c_leaf_mg_m2) {
    y.c_leaf = *opt_.c_leaf_mg_m2;
  } else {  // [D] leaf carbohydrate from the architecture's own leaf area at the transplant day
    require(hint.leaf_area_m2_plant > 0,
            "the architecture has no leaf area on start_day; start Y after emergence or give initial.c_leaf_mg_m2");
    y.c_leaf = hint.leaf_area_m2_plant * p_.n_plants / p_.sla;
  }
  y.c_stem = opt_.c_stem_mg_m2 ? *opt_.c_stem_mg_m2 : hint.stem_root_dry_g_plant * p_.n_plants * 1e3 / p_.eta_c_dm;
  y.t_can_sum = opt_.t_can_sum.value_or(-550.0);
  y.n_fruit[0] = opt_.n_fruit1_m2.value_or(0.0);
  if (opt_.t_can24) {
    y.t_can24 = *opt_.t_can24;
  } else {  // 24 h mean of the first forcing day (same default as the standalone run)
    double acc = 0, t = 0;
    while (t < 86400.0 - 1e-9) {
      double nb = 0;
      const auto& f = forcing_.at(t, &nb);
      const double h = std::min(nb, 86400.0) - t;
      acc += f.t_can * h;
      t += h;
    }
    y.t_can24 = acc / 86400.0;
  }
  y.total0 = y.c_buf + y.c_leaf + y.c_stem;
  for (int j = 0; j < Y::kNDev; ++j) y.total0 += y.c_fruit[j];
  s.y = y;
  s.initialised = true;
  s.last_arch_day = opt_.start_day - 1;
}

double YieldArchitectureCoupler::run_one_day(State& s, int k, double* t_mean) const {
  const double t_begin = k * 86400.0, day_end = t_begin + 86400.0;
  double t = t_begin, t_acc = 0, dev = 0;
  while (day_end - t > 1e-7) {
    double nb = 0;
    const auto& f = forcing_.at(t, &nb);
    double h = std::min({p_.dt_s, nb - t, day_end - t});
    if (h <= 1e-9) h = std::min(p_.dt_s, day_end - t);
    dev += Y::r_dev(p_, s.y.t_can24) * h;  // stage progress of a fruit set at the start of this step
    Y::step(p_, s.y, f, h);
    t_acc += f.t_can * h;
    t += h;
    if (day_end - t < 1e-7) t = day_end;
  }
  if (t_mean) *t_mean = t_acc / 86400.0;
  return dev;
}

DayResult YieldArchitectureCoupler::advance(int arch_day, const std::vector<OrganIn>& organs, const InitHint& hint) {
  require(active(arch_day), "architecture day " + std::to_string(arch_day) + " is outside the forcing window");
  work_ = committed_;
  if (!work_.initialised) {
    require(arch_day == opt_.start_day, "first advance must be on start_day");
    initialise(work_, hint);
  }
  require(arch_day == work_.last_arch_day + 1, "days must be advanced consecutively");
  State& s = work_;
  const double n = p_.n_plants;
  const double dm0 = s.y.dm_har;

  DayResult r;
  r.dev_today = run_one_day(s, arch_day - opt_.start_day, nullptr);
  s.last_arch_day = arch_day;
  r.frame = Y::make_frame(p_, s.y, arch_day - opt_.start_day + 1, n);
  r.fresh_per_dry = p_.eta_dmfm * 1e6;
  const double eta = p_.eta_c_dm;
  r.y_fruit_dm_g_plant = r.frame.sum_c_fruit * eta * 1e-3 / n;
  r.y_leaf_dm_g_plant = r.frame.c_leaf * eta * 1e-3 / n;
  r.y_stem_dm_g_plant = r.frame.c_stem * eta * 1e-3 / n;
  r.harvest_dm_g_plant_today = (s.y.dm_har - dm0) * 1e-3 / n;
  r.dm_har_g_plant = s.y.dm_har * 1e-3 / n;
  r.fw_har_g_plant = r.frame.fresh_yield_kg_m2 * 1e3 / n;
  r.leaf_area_y_m2 = r.frame.per_plant_leaf_area_m2;

  // Split the organs; deterministic order = the caller's order (ascending id).
  std::vector<const OrganIn*> leaves, stems, fruits;
  for (const auto& o : organs)
    (o.kind == OrganKind::leaf ? leaves : o.kind == OrganKind::stem_root ? stems : fruits).push_back(&o);

  // ---- leaf pruning: Y removes leaf carbohydrate above LAI_max (Eq. 9.46-9.47) -> remove the oldest leaves [D].
  // Guard [D]: never remove more leaves than the architecture has produced since Y started, so a topped plant (no new
  // leaves) is not stripped by a growth model that has no notion of topping.
  for (const auto* leaf : leaves)
    if (s.leaf_seen.insert(leaf->id).second && arch_day > opt_.start_day) ++s.leaves_born;
  const double pruned_new_mg = s.y.pruned_cum - s.pruned_seen_mg;
  s.pruned_seen_mg = s.y.pruned_cum;
  s.prune_debt_g += pruned_new_mg * eta * 1e-3 / n;
  if (s.prune_debt_g > 0 && leaves.size() > 1) {
    std::vector<const OrganIn*> by_age = leaves;
    std::stable_sort(by_age.begin(), by_age.end(), [](const OrganIn* a, const OrganIn* b) {
      return a->birth_day != b->birth_day ? a->birth_day < b->birth_day : a->id < b->id;
    });
    std::vector<std::uint32_t> removed;
    for (const auto* leaf : by_age) {
      if (leaves.size() - removed.size() <= 1 || leaf->prev_dry_g > s.prune_debt_g ||
          s.leaves_removed + static_cast<int>(removed.size()) >= s.leaves_born)
        break;
      s.prune_debt_g -= leaf->prev_dry_g;
      removed.push_back(leaf->id);
    }
    s.leaves_removed += static_cast<int>(removed.size());
    r.prune_leaves = removed;
    std::vector<const OrganIn*> kept;
    for (const auto* leaf : leaves)
      if (std::find(removed.begin(), removed.end(), leaf->id) == removed.end()) kept.push_back(leaf);
    leaves.swap(kept);
  }
  require(!leaves.empty(), "the architecture has no live leaf to carry Y's leaf pool");
  require(!stems.empty(), "the architecture has no live stem/root to carry Y's stem pool");

  auto distribute = [](const std::vector<const OrganIn*>& set, double total) {
    std::vector<double> share(set.size(), 0.0);
    double sum = 0;
    for (const auto* o : set) sum += std::max(0.0, o->weight);
    for (std::size_t i = 0; i < set.size(); ++i)
      share[i] = sum > 0 ? total * std::max(0.0, set[i]->weight) / sum : total / static_cast<double>(set.size());
    return share;
  };

  // ---- leaves: dry matter in proportion to the architecture's potential area.  E5 [D]: the area is Y's own leaf area
  // (SLA * leaf carbohydrate [M02 p. 249] = LAI / n_Plants), water-filled over the leaves in proportion to their potential
  // area and drawn by enlarging each leaf beyond its template size up to cap_ratio times (leaf_area.hpp); the remainder is
  // reported as unplaced.  Drawn and Y leaf area are therefore the same number unless every leaf is at the cap.
  const auto leaf_dm = distribute(leaves, r.y_leaf_dm_g_plant);
  std::vector<double> leaf_w, leaf_caps;
  for (const auto* leaf : leaves) {
    leaf_w.push_back(leaf->weight);
    leaf_caps.push_back(leaf->full_area_m2 > 0 ? leaf->full_area_m2 * opt_.leaf_area_cap_ratio : 0.0);
  }
  const double y_area = p_.sla * (r.y_leaf_dm_g_plant / eta) * 1e3;  // mg CH2O * m2 mg-1
  const auto leaf_area = allocate_leaf_area(y_area, leaf_w, leaf_caps, &r.leaf_area_unplaced_m2);
  double leaf_sum = 0;
  for (std::size_t i = 0; i < leaves.size(); ++i) {
    OrganOut o;
    o.id = leaves[i]->id;
    o.dry_g = leaf_dm[i];
    o.area_m2 = leaf_area[i];
    r.leaf_area_placed_m2 += o.area_m2;
    if (leaves[i]->full_area_m2 > 0) r.leaf_ratio_max = std::max(r.leaf_ratio_max, o.area_m2 / leaves[i]->full_area_m2);
    leaf_sum += o.dry_g;
    r.organs.push_back(o);
  }
  r.leaf_count = static_cast<int>(leaves.size());
  r.closure.leaf = std::abs(leaf_sum - r.y_leaf_dm_g_plant) / std::max(1e-300, r.y_leaf_dm_g_plant);

  // ---- stem + root: Y's C_Stem includes the root; shared by potential structural mass [D]
  const auto stem_dm = distribute(stems, r.y_stem_dm_g_plant);
  double stem_sum = 0;
  for (std::size_t i = 0; i < stems.size(); ++i) {
    OrganOut o;
    o.id = stems[i]->id;
    o.dry_g = stem_dm[i];
    stem_sum += o.dry_g;
    r.organs.push_back(o);
  }
  r.closure.stem = std::abs(stem_sum - r.y_stem_dm_g_plant) / std::max(1e-300, r.y_stem_dm_g_plant);

  // ---- fruit: stage clock per fruit, weights = Gompertz potential mass at the fruit's own stage [D, memo section 5]
  for (const auto* f : fruits) {
    auto it = s.fruit_stage.find(f->id);
    if (it == s.fruit_stage.end())
      s.fruit_stage.emplace(f->id, 0.0);  // set today (or before transplant): stage 0 [D]
    else
      it->second += r.dev_today;
  }
  const auto g = gomp(p_, s.y.t_can24);
  const double w0 = g.w(0.0), w1 = Y::w_fruit1_pot(p_, s.y.t_can24);
  std::vector<double> weight(fruits.size(), 0.0);
  double wsum = 0;
  for (std::size_t i = 0; i < fruits.size(); ++i) {
    const double st = s.fruit_stage[fruits[i]->id];
    weight[i] = std::max(0.0, g.w(st * g.fgp) - w0) + w1;  // + w1: mass of the first boxcar stage at fruit set
    wsum += weight[i];
  }
  r.fruit_count = static_cast<int>(fruits.size());
  double placed = 0;
  for (std::size_t i = 0; i < fruits.size(); ++i) {
    OrganOut o;
    o.id = fruits[i]->id;
    o.dry_g = wsum > 0 ? r.y_fruit_dm_g_plant * weight[i] / wsum : 0.0;
    o.fresh_g = o.dry_g * r.fresh_per_dry;
    o.stage = s.fruit_stage[o.id];
    o.ripe = o.stage >= 1.0 - 1e-12;
    if (o.ripe) ++r.ripe_count;
    placed += o.dry_g;
    r.organs.push_back(o);
  }
  r.fruit_dm_placed_g = placed;
  r.fruit_dm_unplaced_g = r.y_fruit_dm_g_plant - placed;
  r.closure.fruit =
      std::abs(placed + r.fruit_dm_unplaced_g - r.y_fruit_dm_g_plant) / std::max(1e-300, r.y_fruit_dm_g_plant);
  r.closure.carbon = r.frame.carbon_residual;
  return r;
}

}  // namespace cropsim::coupling
