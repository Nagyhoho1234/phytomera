// Reduced dry-matter model S, version 2 (track E, docs/science/BASELINE_MODEL_AUDIT.md section 5, fixes P0-1..P0-5).
//
//  - Propagule reserve is released gradually after emergence: k_seed x pool per day (maize-009 p4 Table 1: seed supply
//    rate 0.15 d-1). A mother tuber stops supplying at canopy LAI 0.75 (potato-031 p2, latched). Unreleased reserve
//    stays in a separate seed pool, never in the free assimilate pool.
//  - Assimilation is net production: LUE is derived from measured dry-matter gain (tomato-072 p45, potato-031 p5), so no
//    separate maintenance term is subtracted. respired_dry_g stays 0 (the conservation identity keeps its term).
//  - Sink strength of every organ is its POTENTIAL GROWTH RATE taken from a mapped organ potential, and every organ
//    receives R x its rate with R = min(1, supply / total demand) (TOMSIM f_i = S_i / sum S, tomato-072 p189 eqn 1;
//    GRAAL, maize-009 p12 Eqs. 33-34). The architecture of B is not a cap on S:
//      tomato (TOMSIM, tomato-072): fruit potential growth rate = derivative of the Richards curve on the fruit stage
//        (p190 eqn 5, a 0.138, b 4.34, c 0.278, d 1.31); a vegetative unit (3 leaves + internodes) has 2.96 x the sink of
//        one fruit (p152-153, p191 eqn 6) at its own stage, which advances at the fruit development rate from leaf
//        appearance; leaf:stem 7:3 within the unit (p33); roots 15% of the vegetative sink (p238);
//      maize: kernel potential filling rate G5 8.7 mg kernel-1 d-1 after the 170 degCd lag from silking (maize-032 p21,
//        p9); leaves: the mapped rank profile of blade area (maize-052 p7, maize-057 p3) x the mapped LMA (maize-004 p8);
//      potato: tuber sink strength = rgr_tb x E_T x W_tb with W_tb >= W_tb0 (LINTUL-POTATO, potato-033 p58 eqn 3.1a,
//        rgr 0.37 d-1 p59/p123, W_tb0 1 g m-2 p55, E_T Fig. 6.3D p117); leaves: the mapped final area by rank of one
//        stem system (potato-002 p8 Fig. 3.8) for each main stem of the plant (propagule.axes_per_propagule).
//    Cotyledons have no mapped potential [?]: their demand is the template blade expansion x the reference LMA [E].
//  - Leaf area is carbon x SLA(light), SLA between a high-light and a low-light value (tomato-072 p31; tomato-017 p5),
//    with no cap by the B blade; a source-limited leaf stays permanently smaller, a sink-limited one follows its
//    mapped potential. Senescence (thermal lifespan) and picking shrink the live area (development_v2.cpp).
//  - Non-structural reserve: surplus assimilate stays in the free reserve and is available to every sink the next day
//    (TOMSIM, tomato-072 p189). It is bounded at 30% of the leaf dry mass (TOMGRO end-product feedback, tomato-065 p3;
//    TOMSIM's simulated store 170-420 mg g-1 vegetative DW vs measured starch 140-590, tomato-072 p195; maize and potato
//    [E transfer]). Above the bound the propagule release is reduced first (demand-driven mobilisation [E]), then net
//    assimilation, so nothing is discarded and the mass balance closes. The free reserve is reported
//    (nonstructural_reserve_dry_g; total_dry_matter_g = standing structural DM + free reserve, state.cpp).
//  - tomato S (v2.2, docs/science/V2_2_SEEDLING_DESIGN.md): leaves are initiated before they are counted and are sinks from
//    initiation. The Richards rate of a young leaf is evaluated on its lower tail s in [s_init, 1) (domain extension [D]),
//    the cotyledon area never exceeds the template blade (the excess carbon stays in the free reserve), the drawn
//    blade scale equals the exported area (no display clamp), and the propagule release serves the cotyledon demand
//    first (fallback F1 [D], epigeal cotyledon expansion is reserve-fed), then the common pool.
//  - A single-harvest crop stops growing and assimilating after its harvest (season end).
#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <vector>

#include "cropsim/coupling/leaf_area.hpp"
#include "simulation_detail.hpp"

namespace cropsim::sim {
using detail::number;
using detail::pi;

namespace {
// Richards growth-rate curve of TOMSIM (tomato-072 p190 eqn 5): potential growth (g DM d-1) of one fruit at stage s.
double richards_rate(double s, double a, double b, double c, double d, double s_min = 0) {
  if (s < s_min || s >= 1 || d <= 1) return 0;
  const double u = b * (s - c);
  return a * b * std::pow(1 + std::exp(-u), 1 / (1 - d)) / ((d - 1) * (std::exp(u) + 1));
}
// Trapezoid temperature response (0 below t0 and above t3, 1 between t1 and t2), LINTUL-POTATO Fig. 6.3D style.
double trapezoid(double t, double t0, double t1, double t2, double t3) {
  if (t <= t0 || t >= t3) return 0;
  if (t < t1) return (t - t0) / std::max(1e-9, t1 - t0);
  if (t <= t2) return 1;
  return (t3 - t) / std::max(1e-9, t3 - t2);
}
}  // namespace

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
                         param("structural_fresh_density_g_cm3", 1.) * 1e6;
    if (!carbon_enabled_) {
      o.mass = o.potential_mass;
      o.dry_mass = o.mass * dry_fraction(o, draft.parameters);
    }
  }
  if (!carbon_enabled_) return;
  // A single-harvest crop is finished once it has been harvested (managed season end, CLAUDE.md rule 9): nothing grows
  // or assimilates any more, the stocks are carried over unchanged (leaves still senesce, development_v2.cpp).
  if (crop_ != "tomato" && opening.harvest_dry_g > 0) {
    d.seed_pool_dry_g = opening.seed_pool_dry_g;
    d.seed_supply_ended = opening.seed_supply_ended;
    d.reserve_dry_g = opening.reserve_dry_g;
    d.sink_satisfaction = 1;
    draft.continuation.carbon = d.assimilated_dry_g;
    return;
  }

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
  double gross = std::max(0., par * ground_area *
                                  (1 - std::exp(-param("light_extinction_coefficient", .65) * source_area /
                                                std::max(.001, ground_area))) *
                                  rue * stress);

  // Gradual propagule supply from emergence on.
  const double pool_open = opening.seed_pool_dry_g;
  const double free_open = std::max(0., opening.reserve_dry_g - pool_open);
  double release = 0;
  if (d.emergence_day > 0 && d.day >= d.emergence_day) {
    const double supply_end_lai = opt("mother_tuber_supply_end_lai", 0);
    // the supply stops once, when the canopy first reaches the threshold (latched, potato-031 p2)
    const bool supply_ended = opening.seed_supply_ended > 0 || (supply_end_lai > 0 && source_area / ground_area >= supply_end_lai);
    d.seed_supply_ended = supply_ended ? 1. : 0.;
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

  // Organ potentials (sink strengths). Each family is active when its records are present.
  const bool initiation = leaf_initiation_active();  // v2.2 tomato S
  const double stage_origin = initiation ? opt("leaf_initiation_stage_offset", 0) : 0.;
  const double unit_ratio = opt("vegetative_unit_to_fruit_sink_ratio", 0);  // tomato TOMSIM
  const bool tomsim = unit_ratio > 0;
  const double ra = opt("fruit_potential_richards_a_g", .138), rb = opt("fruit_potential_richards_b", 4.34),
               rc = opt("fruit_potential_richards_c", .278), rd = opt("fruit_potential_richards_d", 1.31);
  const double phytomers_per_unit = std::max(1., param("leaves_per_reproductive_unit", 3));
  const double stem_ratio = opt("stem_to_leaf_sink_ratio", 3. / 7.);
  const double kernel_rate = opt("kernel_potential_growth_mg_per_day", 0) * 1e-3;  // maize G5, g d-1 kernel-1
  const double kernel_lag = opt("kernel_growth_lag_degC_day", 0);
  const double tuber_rgr = opt("tuber_relative_growth_rate_per_day", 0);  // potato LINTUL
  double tuber_w0 = 0, tuber_temp = 0;
  if (tuber_rgr > 0) {
    int tubers = 0;
    for (const auto& o : d.organs)
      if (o.type == "tuber" && !o.harvested && !o.removed) ++tubers;
    tuber_w0 = opt("tuber_initial_dry_mass_g_m2", 1.) * ground_area / std::max(1, tubers);
    tuber_temp = trapezoid(d.temperature, opt("tuber_growth_temp_min_degC", 2), opt("tuber_growth_temp_opt_low_degC", 19),
                           opt("tuber_growth_temp_opt_high_degC", 21), opt("tuber_growth_temp_max_degC", 26));
  }
  // Mapped final leaf area by rank of one stem system (potato), applied to every main stem of the plant.
  std::vector<double> rank_area;
  double axes = 1;
  if (parameter_block().contains("leaf_final_area_by_rank_cm2")) {
    const auto& record = parameter_block()["leaf_final_area_by_rank_cm2"];
    if (record.contains("v") && record["v"].is_array())
      for (const auto& value : record["v"]) rank_area.push_back(value.get<double>() * 1e-4);
    draft.parameters.records["leaf_final_area_by_rank_cm2"] = record;
    // main stems per plant (propagule.axes_per_propagule: seed tuber 3 [E], true seed 1 [L Gu24]). Potato N4:
    // the architecture draws every main stem (development_v2.cpp), so each drawn stem carries one mapped stem system
    // (multiplier 1) and the plant total is unchanged; a template without the branched architecture keeps the former
    // single drawn stem with the plant total multiplied by the number of stems.
    axes = std::max(1., number(template_.value("propagule", Json::object()), "axes_per_propagule", 1));
  }
  const bool stems_drawn = crop_ == "potato" && opt("main_stem_leaf_count", 0) > 0;
  const int drawn_axes = stems_drawn ? static_cast<int>(std::clamp(axes, 1., 5.)) : 1;
  const double area_multiplier = stems_drawn ? 1. : axes;
  // leaf rank = position along a stem system; the drawn main stems are created together, interleaved by axis
  std::vector<int> rank_of(d.organs.size() + 1, 0);
  {
    int ordinal = 0;
    for (const auto& o : d.organs)
      if (o.type == "stem" && (o.parent == 0 || crop_ == "potato")) rank_of[o.id] = (ordinal++) / drawn_axes + 1;
  }

  struct Sink {
    size_t index;
    int group;  // 0 leaf, 1 reproductive, 2 stem, 3 root
    double rate;
  };
  std::vector<Sink> sinks;
  std::array<double, 4> demand{};  // leaf, reproductive, stem, root
  double root_weight_sum = 0, stem_weight_sum = 0;
  std::vector<Sink> stem_weights;
  for (size_t i = 0; i < d.organs.size(); ++i) {
    auto& o = d.organs[i];
    if (o.harvested || o.removed) continue;
    const Organ* prev = o.id <= opening.organs.size() ? &opening.organs[o.id - 1] : nullptr;
    if (o.type == "leaf" || o.type == "cotyledon") {
      const double prev_area = prev ? prev->potential_area : 0;
      o.potential_mass = o.potential_area / sla / dry_fraction(o, draft.parameters);
      if (tomsim && o.type == "leaf") {
        // TOMSIM vegetative unit: phytomer sink = 2.96 / 3 x one fruit's potential rate at the unit stage (o.maturity),
        // split leaf:stem by the 7:3 ratio; the stem part goes to the internode that carries the leaf.
        const double unit = unit_ratio / phytomers_per_unit * richards_rate(initiation ? o.unit_stage : o.maturity, ra, rb, rc, rd, stage_origin);
        const double leaf_rate = unit / (1 + stem_ratio), stem_rate = unit - leaf_rate;
        if (leaf_rate > 0) {
          sinks.push_back({i, 0, leaf_rate});
          demand[0] += leaf_rate;
        }
        if (stem_rate > 0 && o.parent > 0 && o.parent <= d.organs.size()) {
          const auto& stem = d.organs[o.parent - 1];
          if (stem.type == "stem" && !stem.removed && !stem.harvested) {
            sinks.push_back({o.parent - 1, 2, stem_rate});
            demand[2] += stem_rate;
          }
        }
        continue;
      }
      double rate = 0;
      if (!rank_area.empty() && o.type == "leaf" && o.parent > 0 && rank_of[o.parent] > 0) {
        // mapped final area of this rank x today's expansion fraction of the blade (f^2 = potential / full blade)
        const double full = std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65;
        const double target = rank_area[std::min(rank_area.size(), static_cast<size_t>(rank_of[o.parent])) - 1] * area_multiplier;
        const double now = target * std::clamp(o.potential_area / std::max(1e-12, full), 0., 1.),
                     before = prev ? target * std::clamp(prev_area / std::max(1e-12, full), 0., 1.) : 0;
        rate = std::max(0., now - before) * lma_reference;
      } else {
        // mapped blade potential of the architecture (maize rank profile) or template cotyledon [E] x reference LMA
        rate = std::max(0., o.potential_area - prev_area) * lma_reference;
      }
      if (rate > 0) {
        sinks.push_back({i, 0, rate});
        demand[0] += rate;
      }
      continue;
    }
    const double dry_f = dry_fraction(o, draft.parameters);
    if (o.type == "root" || o.type == "stolon") {
      if (o.potential_mass > 0) {  // fine-root mass is not tied to the segment geometry: weight only
        root_weight_sum += o.potential_mass;
        sinks.push_back({i, 3, o.potential_mass});
      }
      continue;
    }
    if (o.type == "stem") {
      if (tomsim) continue;  // tomato stems are part of the vegetative-unit sink above
      // stem sink strength is a fixed fraction of the leaf sink; the segment's geometric rate is only a weight
      const double now = o.potential_mass * dry_f, before = prev ? prev->potential_mass * dry_f : 0;
      const double weight = std::max(0., now - before);
      stem_weight_sum += weight;
      if (weight > 0) stem_weights.push_back({i, 2, weight});
      continue;
    }
    if (o.type != "fruit" && o.type != "tuber" && o.type != "kernel") continue;
    double rate = 0;
    if (tomsim && o.type == "fruit") {
      rate = richards_rate(o.maturity, ra, rb, rc, rd);
    } else if (kernel_rate > 0 && o.type == "kernel") {
      rate = o.maturity < 1 && o.thermal_age >= kernel_lag ? kernel_rate : 0;
    } else if (tuber_rgr > 0 && o.type == "tuber") {
      rate = tuber_rgr * tuber_temp * std::max(o.dry_mass, tuber_w0);
    } else {  // no mapped potential for this crop: increment of the template potential mass
      rate = std::max(0., o.potential_mass * dry_f - (prev ? prev->potential_mass * dry_f : 0));
    }
    if (rate > 0) {
      sinks.push_back({i, 1, rate});
      demand[1] += rate;
    }
  }
  if (!tomsim && stem_weight_sum > 0) {
    // Stem sink strength = fraction of the leaf sink (maize, potato [E]).
    demand[2] = stem_ratio * demand[0];
    for (const auto& s : stem_weights) sinks.push_back({s.index, 2, demand[2] * s.rate / stem_weight_sum});
  }
  // Root sink strength = fraction of the aboveground vegetative sink (tomato-072 p238).
  const double root_demand = root_weight_sum > 0
                                 ? param("root_sink_fraction_of_aboveground_vegetative", .15) * (demand[0] + demand[2])
                                 : 0.;
  const double total_demand = demand[0] + demand[1] + demand[2] + root_demand;
  // v2.2 fallback F1 [D] (tomato S): epigeal cotyledon expansion is reserve-fed, so today's propagule release serves the
  // cotyledon demand first and only the remainder goes to the common pool (no new number). The root demand keeps its
  // 0.15 rule on the full aboveground demand.
  double cot_demand = 0;
  const bool cotyledon_first = initiation && opt("cotyledon_reserve_first", 0) > 0;
  if (cotyledon_first)
    for (const auto& s : sinks)
      if (d.organs[s.index].type == "cotyledon") cot_demand += s.rate;
  const double cot_priority = std::min(cot_demand, release);
  const double pool_demand = total_demand - cot_priority;
  const double satisfaction = pool_demand > 0 ? std::min(1., (available - cot_priority) / pool_demand) : 1.;
  const double cot_priority_share = cot_demand > 0 ? cot_priority / cot_demand : 0.;
  double allocated = 0;
  for (const auto& s : sinks) {
    auto& o = d.organs[s.index];
    const double rate = s.group == 3 ? root_demand * s.rate / root_weight_sum : s.rate;
    double give = (cotyledon_first && o.type == "cotyledon" ? cot_priority_share + (1 - cot_priority_share) * satisfaction : satisfaction) * rate;
    if (initiation && o.type == "cotyledon") {
      // v2.2 D4: the cotyledon pair never exceeds the template blade; the carbon that would exceed it stays in the free reserve
      const double full_area = std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65;
      give = std::min(give, std::max(0., full_area - o.area) / sla);
    }
    o.dry_mass += give;
    allocated += give;
    o.mass = o.dry_mass / dry_fraction(o, draft.parameters);
    if (o.type == "leaf" || o.type == "cotyledon") o.area += give * sla;  // carbon x SLA, no cap by the B blade
  }
  double leaf_dry = 0;
  for (auto& o : d.organs) {
    if (o.harvested || o.removed) continue;
    if (o.type == "leaf" || o.type == "cotyledon") {
      leaf_dry += o.dry_mass;
      const double full_area = std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65;
      // display scale of the blade; an S leaf may outgrow the template blade (drawn at most twice as long) [D]
      // v2.2 tomato S: no display clamp, so the drawn blade scale squared times the full blade equals the exported area
      o.growth = std::sqrt(std::clamp(o.area / std::max(1e-12, full_area), 0.,
                                      initiation ? std::numeric_limits<double>::infinity() : cropsim::coupling::kLeafAreaCapRatio));
    }
    if (o.type == "fruit" || o.type == "tuber" || o.type == "kernel")
      o.radius = param("fruit_radius_m", .035) * std::cbrt(std::clamp(o.mass / param("fruit_mass_g", 100), 0., 2.));
  }
  // Non-structural reserve bound (TOMGRO end-product feedback, tomato-065 p3): above 30% of the leaf dry mass the
  // surplus is not produced. The propagule reserve is mobilised on demand first: today's release is reduced before net
  // assimilation is (sugar feedback on reserve mobilisation [E]); the unmobilised part stays in the seed pool and the
  // downregulated production is never assimilated, so nothing is lost and the mass balance closes.
  double free_reserve = available - allocated;
  const double reserve_fraction = opt("reserve_max_fraction_of_leaf_dm", 0);
  if (reserve_fraction > 0 && free_reserve > reserve_fraction * leaf_dry) {
    double excess = free_reserve - reserve_fraction * leaf_dry;
    const double kept = std::min(release, excess);
    release -= kept;
    excess -= kept;
    const double cut = std::min(gross, excess);
    gross -= cut;
    free_reserve -= kept + cut;
  }
  d.assimilated_dry_g += gross;
  d.seed_pool_dry_g = pool_open - release;
  d.reserve_dry_g = free_reserve + d.seed_pool_dry_g;
  d.sink_satisfaction = satisfaction;
  draft.continuation.carbon = d.assimilated_dry_g;
}
}  // namespace cropsim::sim
