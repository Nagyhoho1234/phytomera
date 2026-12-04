// Reduced dry-matter model S, version 2 (track E, docs/science/BASELINE_MODEL_AUDIT.md section 5, fixes P0-1..P0-5).
//
//  - Propagule reserve is released gradually after emergence: k_seed x pool per day (maize-009 p4 Table 1: seed supply
//    rate 0.15 d-1). A mother tuber stops supplying at canopy LAI 0.75 (potato-031 p2). Unreleased reserve stays in a
//    separate seed pool, never in the free assimilate pool.
//  - Assimilation is net production: LUE is derived from measured dry-matter gain (tomato-072 p45, potato-031 p5), so no
//    separate maintenance term is subtracted. respired_dry_g stays 0 (the conservation identity keeps its term).
//  - Organ demand is a potential growth RATE (increment of the organ's potential dry mass today), not the full final
//    mass: every organ receives R x its rate with R = min(1, supply/demand) (maize-009 p12 Eqs. 33-34). Sinks are
//    therefore proportional, the fruit share rises with fruit number, and nothing dumps the reserve into one organ.
//    Root demand is limited to a fraction of the aboveground vegetative demand (tomato-072 p238: 15%).
//  - Leaf area follows carbon: new leaf dry matter x SLA(light), bounded by the leaf's potential area, with SLA between
//    a high-light and a low-light value (tomato-017 p5; tomato-072 p31). A source-limited leaf stays smaller.
#include <algorithm>
#include <cmath>

#include "simulation_detail.hpp"

namespace cropsim::sim {
using detail::number;
using detail::pi;

void Simulation::realize_resources_v2(StepDraft& draft, const Json& env, double stress) {
  auto& d = draft.day;
  const auto& opening = days_.back();
  const auto param = [&](std::string_view key, double fallback) {
    return resolve_parameter(key, fallback, draft.parameters);
  };
  const auto opt = [&](std::string_view key, double fallback) {
    return parameter_block().contains(std::string(key)) ? param(key, fallback) : fallback;
  };
  for (auto& o : d.organs) {
    if (o.harvested || o.removed) continue;
    if (o.type == "stem" || o.type == "root" || o.type == "stolon")
      o.potential_mass = pi * o.radius * o.radius *
                         std::sqrt((o.b.x - o.a.x) * (o.b.x - o.a.x) + (o.b.y - o.a.y) * (o.b.y - o.a.y) +
                                   (o.b.z - o.a.z) * (o.b.z - o.a.z)) *
                         param("structural_fresh_density_g_m3", 1e6);
    if (!carbon_enabled_) {
      o.mass = o.potential_mass;
      o.dry_mass = o.mass * dry_fraction(o, draft.parameters);
    }
  }
  if (!carbon_enabled_) return;

  const double par = number(env, "par_mj_m2_day",
                            number(env, "radiation_mj_m2_day", 15) * param("global_radiation_to_par_fraction", .5));
  const double rue = param("assimilation_rue_g_mj", 2.5);
  const double ground_area = number(env, "ground_area_m2", opt("ground_area_m2", .4));
  double source_area = 0;
  if (draft.post_prune_opening) {
    source_area = draft.post_prune_opening->leaf_area;
  } else {
    for (const auto& leaf : opening.organs)
      if ((leaf.type == "leaf" || leaf.type == "cotyledon") && !leaf.removed) source_area += leaf.area;
  }
  const double gross = std::max(0., par * ground_area *
                                        (1 - std::exp(-param("light_extinction_coefficient", .65) * source_area /
                                                      std::max(.001, ground_area))) *
                                        rue * stress);

  // Gradual propagule supply from emergence on.
  const double pool_open = opening.seed_pool_dry_g;
  const double free_open = std::max(0., opening.reserve_dry_g - pool_open);
  double release = 0;
  if (d.emergence_day > 0 && d.day >= d.emergence_day) {
    const double supply_end_lai = opt("mother_tuber_supply_end_lai", 0);
    const bool supply_ended = supply_end_lai > 0 && source_area / ground_area >= supply_end_lai;
    if (!supply_ended) release = pool_open * std::clamp(param("propagule_release_rate_per_day", .15), 0., 1.);
  }
  const double available = free_open + release + gross;

  // Specific leaf area of today's new leaf tissue: rises towards the low-light value in dim conditions.
  const double lma_reference = param("leaf_mass_per_area_dm_g_m2", 80);
  double sla = 1. / lma_reference;
  if (parameter_block().contains("specific_leaf_area_low_light_cm2_g") &&
      parameter_block().contains("specific_leaf_area_high_light_cm2_g")) {
    const double low = param("specific_leaf_area_low_light_cm2_g", 1e4 / lma_reference) * 1e-4,
                 high = param("specific_leaf_area_high_light_cm2_g", 1e4 / lma_reference) * 1e-4,
                 par_low = param("sla_par_low_mj_m2_day", 3), par_high = param("sla_par_high_mj_m2_day", 10);
    const double w = std::clamp((par_high - par) / std::max(1e-9, par_high - par_low), 0., 1.);
    sla = high + (low - high) * w;
  }

  struct Sink {
    size_t index;
    int group;  // 0 leaf, 1 reproductive, 2 stem, 3 root
    double rate;
  };
  const double recovery = std::clamp(param("organ_deficit_recovery_per_day", .25), 0., 1.);
  const double canopy_lai = source_area / std::max(.001, ground_area);
  const double catchup_until_lai = opt("leaf_catchup_until_lai", 1e9);
  // Storage-organ sinks grow with the established canopy: a seedling with a tiny canopy puts its carbon into leaves first
  // (LINTUL-POTATO keeps the leaf allocation high until the canopy intercepts light, potato-031 p3) [E].
  const double repro_lai_full = opt("reproductive_sink_full_at_lai", 0);
  const double repro_factor =
      repro_lai_full > 0 ? std::clamp(source_area / std::max(.001, ground_area) / repro_lai_full, 0., 1.) : 1.;
  std::vector<Sink> sinks;
  std::array<double, 4> demand{};
  double root_weight_sum = 0, stem_weight_sum = 0;
  for (size_t i = 0; i < d.organs.size(); ++i) {
    auto& o = d.organs[i];
    if (o.harvested || o.removed) continue;
    const Organ* prev = o.id <= opening.organs.size() ? &opening.organs[o.id - 1] : nullptr;
    double rate = 0;
    int group = -1;
    if (o.type == "leaf" || o.type == "cotyledon") {
      group = 0;
      const double prev_area = prev ? prev->potential_area : 0;
      // today's potential growth plus a fraction of the accumulated shortfall (organs expand later when carbon allows)
      // an expanded leaf does not catch up: the shortfall is only made good while the blade is still expanding, so a
      // shaded canopy keeps a smaller leaf area (LAI elasticity to light 0.51-0.92, tomato-018 p4) [E]
      const double growth = std::max(0., o.potential_area - prev_area);
      const bool catch_up = growth > 1e-9 || canopy_lai < catchup_until_lai;
      rate = (growth + (catch_up ? recovery * std::max(0., prev_area - o.area) : 0.)) / sla;
      o.potential_mass = o.potential_area / sla / dry_fraction(o, draft.parameters);
    } else {
      const double dry_f = dry_fraction(o, draft.parameters);
      const double now = o.potential_mass * dry_f;
      const double before = prev ? prev->potential_mass * dry_f : 0;
      group = o.type == "fruit" || o.type == "tuber" || o.type == "kernel" ? 1
              : o.type == "root" || o.type == "stolon"                       ? 3
              : o.type == "stem"                                             ? 2
                                                                             : -1;
      if (group == 3) {
        if (o.potential_mass > 0) {  // fine-root mass is not tied to the segment geometry: weight only
          root_weight_sum += o.potential_mass;
          sinks.push_back({i, 3, o.potential_mass});
        }
        continue;
      }
      rate = std::max(0., now - before) + recovery * std::max(0., before - o.dry_mass);
      if (group == 2) {  // stem sink strength is a fixed fraction of the leaf sink; the segment rate is only a weight
        stem_weight_sum += rate;
        if (rate > 0) sinks.push_back({i, 2, rate});
        continue;
      }
    }
    if (group == 1) rate *= repro_factor;
    if (group < 0 || rate <= 0) continue;
    sinks.push_back({i, group, rate});
    demand[static_cast<size_t>(group)] += rate;
  }
  // Stem sink strength = fraction of the leaf sink (leaf:stem 7:3, tomato-072 p33; tomato-056 p137).
  demand[2] = stem_weight_sum > 0 ? opt("stem_to_leaf_sink_ratio", 3. / 7.) * demand[0] : 0.;
  // Root sink strength = fraction of the aboveground vegetative sink (tomato-072 p238).
  const double root_demand = root_weight_sum > 0
                                 ? param("root_sink_fraction_of_aboveground_vegetative", .15) * (demand[0] + demand[2])
                                 : 0.;
  const double total_demand = demand[0] + demand[1] + demand[2] + root_demand;
  const double satisfaction = total_demand > 0 ? std::min(1., available / total_demand) : 1.;
  double allocated = 0;
  for (const auto& s : sinks) {
    auto& o = d.organs[s.index];
    const double give = s.group == 3   ? satisfaction * root_demand * s.rate / root_weight_sum
                        : s.group == 2 ? satisfaction * demand[2] * s.rate / stem_weight_sum
                                       : satisfaction * s.rate;
    o.dry_mass += give;
    allocated += give;
    o.mass = o.dry_mass / dry_fraction(o, draft.parameters);
    if (o.type == "leaf" || o.type == "cotyledon") o.area = std::min(o.potential_area, o.area + give * sla);
  }
  for (auto& o : d.organs) {
    if (o.harvested || o.removed) continue;
    if (o.type == "leaf" || o.type == "cotyledon") {
      const double full_area = std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65;
      o.area = std::min(o.area, o.potential_area);
      o.growth = std::sqrt(std::clamp(o.area / std::max(1e-12, full_area), 0., 1.));
    }
    if (o.type == "fruit" || o.type == "tuber" || o.type == "kernel")
      o.radius = param("fruit_radius_m", .035) * std::cbrt(std::clamp(o.mass / param("fruit_mass_g", 100), 0., 1.));
  }
  // Feedback inhibition: a sink-limited plant cannot bank unlimited assimilate. Production above the capacity of the
  // free pool is not realized (non-structural carbohydrate cap, a fraction of the standing dry mass) [E].
  double free_new = available - allocated, realized_gross = gross;
  const double cap = opt("reserve_pool_max_fraction_of_dry_biomass", 1e9) * opening.dry_biomass_g +
                     opt("reserve_pool_min_capacity_g", 0.);
  double returned = 0;
  if (free_new > cap) {
    // surplus first stays in the propagule (seed supply is demand-driven), only then is assimilation not realized
    returned = std::min(release, free_new - cap);
    free_new -= returned;
    const double excess = std::min(gross, std::max(0., free_new - cap));
    realized_gross -= excess;
    free_new -= excess;
  }
  d.assimilated_dry_g += realized_gross;
  d.seed_pool_dry_g = pool_open - release + returned;
  d.reserve_dry_g = free_new + d.seed_pool_dry_g;
  d.sink_satisfaction = satisfaction;
  draft.continuation.carbon = d.assimilated_dry_g;
}
}  // namespace cropsim::sim
