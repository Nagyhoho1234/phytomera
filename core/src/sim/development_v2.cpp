// Model version 2 development (track E, docs/science/BASELINE_MODEL_AUDIT.md section 5).
//
// Differences from the frozen version 1 (development.cpp), each with its provenance recorded as a crop record in
// `phenology.simulation_v2`:
//  - first true leaf appears only after a thermal lag since emergence (tomato-038 p11 Fig. 6 consistency) [D];
//  - internodes elongate logistically in thermal time since appearance (tomato-038 p8 Table 3, p10 Eq. 4) and every
//    organ above an elongating internode is translated with it;
//  - leaf blade size depends on rank (maize-057 p3, maize-052 p7; tomato [E]); leaves expand and age in thermal time;
//  - lateral and fractal roots grow over a thermal-time duration instead of appearing at full length;
//  - potato carries 18 leaves on the main stem, capped by the first inflorescence, and continues in successive
//    sympodial levels of 5, 6, 3 (and a final [E] level) leaves (potato-002 p8 Fig. 3.8);
//  - tomato leaves below the lowest ripening truss are picked when leaf removal is enabled (tomato-072 p31);
//  - water/nitrogen limits act on production only (no mapped source for an effect on appearance or maturation);
//  - S only: the number of fruits per truss follows the vegetative-unit dry weight (tomato-056 p53) and the recent
//    source/sink ratio;
//  - S only: the carbon-built live leaf area follows the same thermal-time lifespan as the blade (relative daily change),
//    so the canopy keeps senescing after a single harvest and after the last truss; in tomato each leaf also carries the
//    TOMSIM vegetative-unit stage, advancing at the fruit development rate from leaf appearance (tomato-072 p191), which
//    sets its sink strength in resources_v2.cpp;
//  - potato N4 (2026-12-04): a potato seed tuber draws all its main stems (propagule.axes_per_propagule, 3 [E]) on a small base
//    circle, created together by rank; stolons leave the stem bases and tubers stay on the stolon tips;
//  - successive sympodial levels are spread by the golden angle 2.399963 rad (sympodium_azimuth_step_rad [D]).
//  - tomato S only (v2.2, docs/science/V2_2_SEEDLING_DESIGN.md): each true leaf and its internode are BORN at initiation on the
//    leaf initiation clock (3 x the truss rate, tomato-056 p31/p47, from emergence) and are COUNTED (leaf count, truss node,
//    internode elongation, ages, picking) when the unchanged appearance counter passes their rank. The 270 degCd lag stays
//    the count rule (tomato-038 counts leaves of at least 5 cm, p11 Fig. 6A); it is no longer the birth of the leaf.
//    Uncounted internodes have zero length. Counted leaves have exactly the pose of the B/F leaf of the same rank. After the
//    counter stops (topping, maturity, cessation) already initiated leaves stay uncounted.
// No new random streams are introduced (the potato N4 change draws the extra potato stems 1-2 from new keys of the
// existing streams, n + 1e6 x axis, so they stay deterministic): elongation, ageing, sympodial placement and removal are deterministic
// functions of the state (the version 1 random streams 1-5 keep their meaning).
#include <algorithm>
#include <array>
#include <cmath>

#include "cropsim/lsystem/lsystem.hpp"

#include "simulation_detail.hpp"

namespace cropsim::sim {
using detail::append_organ;
using detail::number;
using detail::pi;
using detail::text;

namespace {
Vec plus_v(Vec a, Vec b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
Vec minus_v(Vec a, Vec b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
Vec scale_v(Vec a, double s) { return {a.x * s, a.y * s, a.z * s}; }
double smoothstep(double x) {
  x = std::clamp(x, 0., 1.);
  return x * x * (3 - 2 * x);
}
}  // namespace

Simulation::Development Simulation::advance_development_v2(StepDraft& draft, double t, double stress) {
  auto& d = draft.day;
  const auto& opening = days_.back();
  const auto& crop_data = template_;
  const auto param = [&](std::string_view key, double fallback) {
    return resolve_parameter(key, fallback, draft.parameters);
  };
  // Version 2 records that a crop template may omit: absent means "feature off" and is not logged as a fallback.
  const auto opt = [&](std::string_view key, double fallback) {
    return parameter_block().contains(std::string(key)) ? param(key, fallback) : fallback;
  };
  const auto& life = crop_data["phenology"]["lifecycle"];
  int reference_emerge = static_cast<int>(number(life, "emergence_day", 7));
  const double lifecycle_base = param("lifecycle_base_temp", crop_ == "maize"    ? 10
                                                             : crop_ == "potato" ? 0
                                                                                 : 4);
  const double development_rate = std::max(0., std::min(t, 35.) - lifecycle_base) / (20. - lifecycle_base);
  if (d.emergence_day == 0) {
    draft.continuation.germination_progress += development_rate;
    if (draft.continuation.germination_progress >= reference_emerge - 1e-9) d.emergence_day = d.day;
  }
  int emerge = d.emergence_day > 0 ? d.emergence_day : 5001;
  const double base = param("leaf_base_temp", crop_ == "maize" ? 8 : crop_ == "potato" ? 0 : 4);
  const double thermal = std::max(0., t - base);
  d.lifecycle_thermal_time += std::max(0., std::min(t, 35.) - lifecycle_base);
  d.thermal_time = d.lifecycle_thermal_time;
  double rate = param("leaf_appearance_per_day", crop_ == "maize" ? .34 : crop_ == "potato" ? .6 : .42);
  const auto clock = effective_leaf_clock();
  if (clock == "tomato_log_rate") {
    for (const auto& c : crop_data["clocks"])
      if (c.value("id", std::string{}) == "truss_appearance")
        rate = 3 * clock_rate(c, t, std::max(0., (draft.continuation.leaf_progress - 9) / 3));
    if (d.day >= emerge) d.leaf_thermal_time += thermal;
  } else if (clock == "maize_apsim_bilinear") {
    double tt = t <= 0 || t >= 44 ? 0 : t <= 18 ? (10. / 18.) * t : t <= 34 ? t - 8 : 26 - 2.6 * (t - 34);
    const auto appearance = crop_data["leaves"].value("appearance", Json::object());
    double ph = draft.continuation.leaf_progress < number(appearance, "switch_leaf", 9.8)
                    ? number(appearance, "phyllochron_phase1", 57.9)
                    : number(appearance, "phyllochron_phase2", 30.9);
    rate = tt / ph;
    if (d.day >= emerge) d.leaf_thermal_time += tt;
  } else if (clock != "fixed_daily_rate") {
    rate = thermal / param("leaf_phyllochron", crop_ == "potato" ? 28 : 32.5);
    if (d.day >= emerge) d.leaf_thermal_time += thermal;
  } else if (d.day >= emerge) {
    d.leaf_thermal_time += thermal;
  }
  if (d.day > emerge) draft.continuation.development_days += development_rate;
  const size_t existing_organs = d.organs.size();
  const bool initiation = leaf_initiation_active();
  for (auto& o : d.organs) {
    if (initiation && o.type == "leaf") o.initiation_tt += thermal;
    if (!o.counted) continue;  // an uncounted leaf or internode has no age until the count
    o.development_age += development_rate;
    o.thermal_age += thermal;
  }
  if (maturity_ > 0 && d.maturity_day == 0 &&
      draft.continuation.development_days >= maturity_ - reference_emerge - 1e-9) {
    d.maturity_day = d.day;
    d.events.push_back({{"kind", "physiological_maturity"},
                        {"day", d.day},
                        {"plant_terminated", false},
                        {"clock_conf", "E"}});
  }
  double capped = 0;
  if (management_enabled("topping", false)) {
    int trusses = 0;
    for (const auto& organ : d.organs)
      if (organ.type == "inflorescence") ++trusses;
    double limit = number(crop_data["phenology"].value("stop_rule", Json::object()), "truss_limit", 7);
    const double cap_leaf = param("first_reproductive_node", 9) +
                            (limit - 1) * param("leaves_per_reproductive_unit", 3) +
                            param("leaves_above_final_truss", 2);
    if (trusses >= limit && opening.leaf_count >= cap_leaf) capped = opening.leaf_count;
  }
  // First true leaf: thermal lag since emergence. The lag is zero for crops that need none.
  const double first_leaf_delay = opt("first_leaf_delay_degC_day", 0);
  const bool leaf_gate_open = opening.leaf_thermal_time >= first_leaf_delay - 1e-9;
  if (d.day >= emerge && capped == 0 && d.maturity_day == 0 && !draft.continuation.primary_shoot_topped &&
      leaf_gate_open)
    draft.continuation.leaf_progress += rate;  // v2: stress does not slow appearance (no mapped source)
  int maxleaf = static_cast<int>(param("max_leaf_count", crop_ == "maize"    ? 20
                                                         : crop_ == "potato" ? 35
                                                                             : 120));
  double cessation = number(life, "shoot_cessation_day", 0);
  if (cessation > 0 && d.day > cessation) draft.continuation.leaf_progress = opening.leaf_count;
  int count = std::min(maxleaf, static_cast<int>(draft.continuation.leaf_progress));
  d.leaf_count = count;
  // v2.2 leaf initiation counter I(t): the same rate law as the counted leaf rate, from emergence and not gated by the lag.
  int initiated_target = 0;
  if (initiation) {
    double& progress = draft.continuation.leaf_initiation_progress;
    // Same rate expression as the counted leaf rate of the active leaf clock: the log-rate law with its own truss number, or
    // (a paramset that selects the thermal-time phyllochron, e.g. Merlice) the unchanged phyllochron rate.
    double init_rate = rate;
    if (clock == "tomato_log_rate")
      for (const auto& c : crop_data["clocks"])
        if (c.value("id", std::string{}) == "truss_appearance") init_rate = 3 * clock_rate(c, t, std::max(0., (progress - 9) / 3));
    // Optional sensitivity S2 (record absent in the shipped template, so off): Paul's seedling primordium initiation rate
    // per degCd (tomato-048 p5 Table 4) until the first truss node is initiated, then the rate law above.
    const double early_rate = opt("leaf_initiation_early_rate_per_degC_day", 0);
    if (early_rate > 0 && progress < param("first_reproductive_node", 9)) init_rate = early_rate * thermal;
    bool stop = false;
    if (management_enabled("topping", false)) {
      const double cap_leaf = param("first_reproductive_node", 9) +
                              (number(crop_data["phenology"].value("stop_rule", Json::object()), "truss_limit", 7) - 1) *
                                  param("leaves_per_reproductive_unit", 3) +
                              param("leaves_above_final_truss", 2);
      stop = std::floor(progress) >= cap_leaf;
    }
    if (d.day >= emerge && !stop && capped == 0 && d.maturity_day == 0 && !draft.continuation.primary_shoot_topped)
      progress += init_rate;
    if (cessation > 0 && d.day > cessation) progress = std::floor(progress);
    progress = std::max(progress, draft.continuation.leaf_progress);  // the counter can never run ahead of initiation
    initiated_target = std::min(maxleaf, static_cast<int>(progress));
  }
  const double internode_max = param("internode_length_m", crop_ == "maize"    ? .12
                                                           : crop_ == "potato" ? .035
                                                                               : .065),
               stemradius = param("stem_radius_m", .005);
  const double klen = opt("internode_elongation_klen", .02),
               tmlen = opt("internode_elongation_tmlen_degC_day", 116);
  const int firstnode = static_cast<int>(param("first_reproductive_node", crop_ == "tomato"  ? 9
                                                                          : crop_ == "maize" ? 15
                                                                                             : 12));
  const int perunit = std::max(1, static_cast<int>(param("leaves_per_reproductive_unit", 3)));
  const double divergence = crop_ == "maize" ? pi : 140 * pi / 180;
  const bool potato_branched = crop_ == "potato" && opt("main_stem_leaf_count", 0) > 0;
  const int main_leaves = static_cast<int>(opt("main_stem_leaf_count", 1e9));
  const std::array<int, 4> level_leaves = {static_cast<int>(opt("potato_sympodial_level_1_leaves", 5)),
                                           static_cast<int>(opt("potato_sympodial_level_2_leaves", 6)),
                                           static_cast<int>(opt("potato_sympodial_level_3_leaves", 3)),
                                           static_cast<int>(opt("potato_sympodial_level_4_leaves", 6))};
  const double branch_angle = opt("branch_angle_from_vertical_deg", 35) * pi / 180;
  // Potato N4: a potato seed tuber carries propagule.axes_per_propagule main stems (3 [E], true seed 1 [L]),
  // all drawn. Every stem system follows the same rank sequence; the stems are created together (interleaved by axis)
  // and the whole-plant blade area of the template is shared between them (linear blade scale 1/sqrt(axes) [D]).
  const int drawn_axes =
      potato_branched
          ? static_cast<int>(std::clamp(number(crop_data.value("propagule", Json::object()), "axes_per_propagule", 1), 1., 5.))
          : 1;
  const double stem_blade_share = 1. / std::sqrt(static_cast<double>(drawn_axes));
  const double stem_base_radius = drawn_axes > 1 ? opt("potato_stem_base_radius_m", .03) : 0.;
  const auto axis_base = [&](int axis) {
    const double phi = 2 * pi * axis / drawn_axes;
    return Vec{stem_base_radius * std::cos(phi), stem_base_radius * std::sin(phi), 0.};
  };

  // Rank maps: ordinal of each elongating stem (main axis; potato branches) in creation order equals its leaf rank.
  const auto elongating = [&](const Organ& o) {
    return o.type == "stem" && (o.parent == 0 || (crop_ == "potato" && potato_branched));
  };
  std::vector<uint32_t> stem_by_rank;  // creation ordinal ((rank - 1) x axes + axis) -> stem organ id
  std::vector<int> rank_of(d.organs.size() + 1, 0), axis_of(d.organs.size() + 1, 0);
  for (const auto& o : d.organs)
    if (elongating(o)) {
      const int ordinal = static_cast<int>(stem_by_rank.size());
      stem_by_rank.push_back(o.id);
      rank_of[o.id] = ordinal / drawn_axes + 1;
      axis_of[o.id] = ordinal % drawn_axes;
    }
  const auto max_length = [&](int rank) {
    double m = internode_max;
    if (group_variant("shoot") == "F")
      m *= 1 + param("fractal_internode_variation", .2) * (uniform(seed_, 5, static_cast<uint64_t>(rank)) - .5);
    if (crop_ == "maize" && rank <= static_cast<int>(opt("stem_elongation_start_rank", 0)))
      m *= opt("compressed_internode_fraction", 1);
    return m;
  };
  const auto logistic_length = [&](int rank, double age) {
    return max_length(rank) / (1 + std::exp(-klen * (age - tmlen)));
  };
  // Stem radius grows with the internode: a young internode is thin, so seedling stems do not outcompete leaves
  // for carbon (sink strength is proportional to r^2 L). Final radius is the template value [E].
  const double young_fraction = opt("stem_young_radius_fraction", .25);
  const double branch_radius_fraction = opt("branch_radius_fraction", .8);
  const auto young_radius = [&](double target, int rank, double length) {
    return target * (young_fraction + (1 - young_fraction) * std::sqrt(std::clamp(length / std::max(1e-9, max_length(rank)), 0., 1.)));
  };

  // Leaf blade scale for a rank: area profile (maize), or linear length ramp (tomato). Returns the area factor
  // relative to the template's nominal blade, applied to length and width by its square root.
  const double leaf_length_nominal = param("leaf_length_m", crop_ == "maize" ? .65 : crop_ == "potato" ? .18 : .4),
               leaf_width_nominal = param("leaf_width_m", crop_ == "maize" ? .06 : .14);
  const double nominal_area = leaf_length_nominal * leaf_width_nominal * .65;
  const auto size_scale = [&](int rank) {  // linear scale factor of the blade (length and width)
    const double peak = opt("leaf_area_rank_peak_m2", 0);
    if (peak > 0) {
      const double position = opt("leaf_area_rank_peak_position", 13.8), width = opt("leaf_area_rank_width", 4.5);
      const int linear_until = static_cast<int>(opt("leaf_area_rank_linear_until", 4));
      double area = rank <= linear_until
                        ? opt("leaf_area_rank_linear_m2_per_rank", 9.8e-4) * rank
                        : peak * std::exp(-.5 * (rank - position) * (rank - position) / (width * width));
      return std::sqrt(area / std::max(1e-9, nominal_area));
    }
    const double first = opt("leaf_rank_first_length_fraction", 1), full = opt("leaf_rank_full_size_rank", 1);
    if (full <= 1 || first >= 1) return 1.;
    return std::min(1., first + (1 - first) * (rank - 1) / (full - 1));
  };

  std::vector<Vec> axis_top(static_cast<size_t>(drawn_axes));
  const auto refresh_axis_top = [&]() {
    for (int k = 0; k < drawn_axes; ++k) axis_top[static_cast<size_t>(k)] = axis_base(k);
    for (const auto& o : d.organs)
      if (o.type == "stem" && o.parent == 0) axis_top[static_cast<size_t>(axis_of[o.id])] = o.b;
  };
  struct NodeInfo {
    uint32_t stem;
    Vec b;
    double angle;
  };
  const auto node_angle = [&](int n, int axis) {
    const uint64_t key = static_cast<uint64_t>(n) + 1000000ULL * static_cast<uint64_t>(axis);
    return divergence * n + 2 * pi * axis / drawn_axes + (uniform(seed_, 1, key) - .5) * .15;
  };
  // Stem + leaf of node n on one axis. `uncounted` (v2.2 tomato S) creates the internode with zero length.
  const auto make_node = [&](int n, int axis, bool uncounted) -> NodeInfo {
    // random-stream key: axis 0 keeps the single-stem key n, further axes use a disjoint key range
    const uint64_t key = static_cast<uint64_t>(n) + 1000000ULL * static_cast<uint64_t>(axis);
    const double axis_azimuth = 2 * pi * axis / drawn_axes;
    const double angle = node_angle(n, axis);
    const double l0 = uncounted ? 0. : logistic_length(n, 0);
    Vec a{}, b{};
    uint32_t stem = 0;
    if (potato_branched && n > main_leaves) {
      // Successive sympodial levels (potato-002 p8): each level continues from the last stem of the previous one and
      // leans away from the vertical at a level-specific azimuth (golden angle, deterministic).
      const int idx = n - main_leaves - 1;
      int level = 0, begin = 0;
      while (level < 3 && idx >= begin + level_leaves[static_cast<size_t>(level)])
        begin += level_leaves[static_cast<size_t>(level++)];
      const uint32_t parent = stem_by_rank.at(static_cast<size_t>((n - 2) * drawn_axes + axis));
      a = d.organs[parent - 1].b;
      Vec dir{};
      if (idx > begin) {
        const Vec ax = minus_v(d.organs[parent - 1].b, d.organs[parent - 1].a);
        const double len = std::sqrt(ax.x * ax.x + ax.y * ax.y + ax.z * ax.z);
        dir = len > 0 ? scale_v(ax, 1 / len) : Vec{0, 0, 1};
      } else {
        // golden angle 2.399963 rad = pi (3 - sqrt 5) between successive sympodial levels: a deterministic spread of
        // the level directions [D] (template record sympodium_azimuth_step_rad)
        const double phi = opt("sympodium_azimuth_step_rad", 2.399963) * (level + 1) + axis_azimuth;
        dir = {std::cos(phi) * std::sin(branch_angle), std::sin(phi) * std::sin(branch_angle), std::cos(branch_angle)};
      }
      b = plus_v(a, scale_v(dir, l0));
      stem = append_organ(d, "stem", parent, a, b, young_radius(stemradius * branch_radius_fraction, n, l0));
    } else {
      a = axis_top[static_cast<size_t>(axis)];
      b = {a.x, a.y, a.z + l0};
      axis_top[static_cast<size_t>(axis)] = b;
      stem = append_organ(d, "stem", 0, a, b, young_radius(stemradius, n, l0));
    }
    stem_by_rank.push_back(stem);
    rank_of.resize(d.organs.size() + 1, 0);
    axis_of.resize(d.organs.size() + 1, 0);
    rank_of[stem] = n;
    axis_of[stem] = axis;
    double scale = size_scale(n) * stem_blade_share;
    double len = leaf_length_nominal * scale, w = leaf_width_nominal * scale;
    if (group_variant("leaves") == "F") len *= .88 + .24 * uniform(seed_, 2, key);
    const uint32_t leaf = append_organ(d, "leaf", stem, b,
                                       {b.x + std::cos(angle) * len, b.y + std::sin(angle) * len, b.z + len * .22}, .001, w);
    if (uncounted) {
      // v2.2: born at initiation, counted later. Stage of the TOMSIM unit starts on the lower tail of the Richards curve.
      for (const uint32_t id : {stem, leaf}) d.organs[id - 1].counted = false;
      d.organs[leaf - 1].unit_stage = opt("leaf_initiation_stage_offset", 0);
    }
    rank_of.resize(d.organs.size() + 1, 0);
    return NodeInfo{stem, b, angle};
  };
  // Reproductive and side organs of node n, created when the node is counted.
  const auto finish_node = [&](int n, int axis, uint32_t stem, Vec b, double angle) {
    (void)axis;
    (void)stem;
    if (crop_ == "tomato" && n >= firstnode && (n - firstnode) % perunit == 0) {
      auto truss = append_organ(d, "inflorescence", stem, b,
                                {b.x + .15 * std::cos(angle + .8), b.y + .15 * std::sin(angle + .8), b.z + .025},
                                .003);
      d.events.push_back({{"kind", "truss_initiation"}, {"organ_id", truss}, {"node", n}});
    }
    if (crop_ == "maize" && n == maxleaf - static_cast<int>(param("ear_node_offset_from_top", 5))) {
      append_organ(d, "ear", stem, b, {b.x + .07, b.y, b.z + param("ear_length_m", .18)},
                   param("ear_radius_m", .025), .055);
      d.events.push_back({{"kind", "ear_initiation"}, {"node", n}});
    }
    if (crop_ == "maize" && n == maxleaf) append_organ(d, "tassel", stem, b, {b.x, b.y, b.z + .22}, .003, .14);
    if (crop_ == "tomato" && !management_enabled("side_shoot_removal", true) && n % 4 == 0) {
      Vec tip{b.x + .25 * std::cos(angle), b.y + .25 * std::sin(angle), b.z + .15};
      auto branch = append_organ(d, "stem", stem, b, tip, stemradius * .6);
      append_organ(d, "leaf", branch, tip,
                   {tip.x + .15 * std::cos(angle + .6), tip.y + .15 * std::sin(angle + .6), tip.z + .05}, .001,
                   leaf_width_nominal * .7);
    }
    if (crop_ == "potato" && n == (potato_branched ? main_leaves : firstnode))
      append_organ(d, "inflorescence", stem, b, {b.x + .06, b.y, b.z + .06}, .003);
    };
  refresh_axis_top();
  if (initiation) {
    // v2.2: leaves initiated since the last day (uncounted), then hand-over of the leaves the counter just passed.
    for (int n = static_cast<int>(stem_by_rank.size()) / drawn_axes + 1; n <= std::max(initiated_target, count); ++n)
      make_node(n, 0, true);
  }
  for (int n = static_cast<int>(opening.leaf_count) + 1; initiation && n <= count; ++n) {
    const uint32_t stem_id = stem_by_rank.at(static_cast<size_t>(n - 1));
    for (auto& o : d.organs)
      if ((o.type == "leaf" && o.parent == stem_id) || o.id == stem_id) {
        o.counted = true;
        o.thermal_age = 0;
        o.development_age = 0;
        if (o.type == "leaf") o.count_tt = o.initiation_tt;
      }
  }

  // (1) Elongate existing internodes and translate everything attached above them.
  {
    std::vector<Vec> tip(d.organs.size() + 1);
    std::vector<Vec> last_main_tip(static_cast<size_t>(drawn_axes));
    for (auto& o : d.organs) {
      if (o.harvested || o.removed) {
        // Detached organs keep their pose but still define the chain for later organs on the same axis.
      }
      if (elongating(o)) {
        const Vec base_shift = o.parent == 0 ? last_main_tip[static_cast<size_t>(axis_of[o.id])] : tip[o.parent];
        const Vec axis = minus_v(o.b, o.a);
        const double old_length = std::sqrt(axis.x * axis.x + axis.y * axis.y + axis.z * axis.z);
        const Vec dir = old_length > 0 ? scale_v(axis, 1 / old_length) : Vec{0, 0, 1};
        const Vec a = plus_v(o.a, base_shift);
        const double length = o.counted ? logistic_length(rank_of[o.id], o.thermal_age) : 0.;
        const Vec b = plus_v(a, scale_v(dir, length));
        o.radius = young_radius(o.parent == 0 ? stemradius : stemradius * branch_radius_fraction, rank_of[o.id], length);
        tip[o.id] = minus_v(b, o.b);
        o.a = a;
        o.b = b;
        if (o.parent == 0) last_main_tip[static_cast<size_t>(axis_of[o.id])] = tip[o.id];
      } else if (o.parent > 0 && o.type != "root" && o.type != "stolon") {
        const Vec shift = tip[o.parent];
        o.a = plus_v(o.a, shift);
        o.b = plus_v(o.b, shift);
        tip[o.id] = shift;
      }
    }
  }
  refresh_axis_top();

  if (d.day == emerge) {
    append_organ(d, "root", 0, {0, 0, 0}, {0, 0, -.01}, .002);
    if (crop_ == "tomato" || (crop_ == "potato" && text(crop_data["propagule"], "type", "") == "true_seed")) {
      append_organ(d, "cotyledon", 0, {0, 0, .01}, {.025, 0, .01}, .001, .012);
      append_organ(d, "cotyledon", 0, {0, 0, .01}, {-.025, 0, .01}, .001, .012);
    } else if (crop_ == "maize")
      append_organ(d, "coleoptile", 0, {0, 0, -.015}, {0, 0, .025}, .003);
    else if (crop_ == "potato")
      append_organ(d, "mother_tuber", 0, {0, 0, -.08}, {0, 0, -.08}, .025);
    d.events.push_back({{"kind", "emergence"}, {"day", d.day}});
  }

  if (initiation) {
    for (int n = static_cast<int>(opening.leaf_count) + 1; n <= count; ++n) {
      const uint32_t stem_id = stem_by_rank.at(static_cast<size_t>(n - 1));
      const Organ& stem_organ = d.organs[stem_id - 1];
      finish_node(n, 0, stem_id, stem_organ.b, node_angle(n, 0));
    }
  } else {
    for (int n = static_cast<int>(opening.leaf_count) + 1; n <= count; ++n)
      for (int axis = 0; axis < drawn_axes; ++axis) {
        const auto node = make_node(n, axis, false);
        finish_node(n, axis, node.stem, node.b, node.angle);
      }
  }
  rank_of.resize(d.organs.size() + 1, 0);

  int flowerday = static_cast<int>(param("flowering_day", crop_ == "tomato"  ? 55
                                                          : crop_ == "maize" ? 65
                                                                             : 45));
  if (d.flowering_day == 0 && draft.continuation.development_days >= flowerday - reference_emerge - 1e-9) {
    d.flowering_day = d.day;
    d.events.push_back({{"kind", "flowering_threshold"}, {"day", d.day}, {"clock_conf", "E"}});
  }
  if (crop_ == "maize" && d.flowering_day > 0) {
    const auto prior_organs = d.organs;
    for (const auto& ear : prior_organs)
      if (ear.type == "ear" && !ear.reproductive_started) {
        d.organs[ear.id - 1].reproductive_started = true;
        int kernels = static_cast<int>(param("kernel_count", 400));
        double radius = param("ear_radius_m", .025), length = param("ear_length_m", .18);
        for (int k = 0; k < kernels; ++k) {
          double angle = 2 * pi * (k % 16) / 16;
          double along = (static_cast<double>(k / 16) + .5) / std::ceil(static_cast<double>(kernels) / 16);
          Vec p{ear.b.x + radius * std::cos(angle), ear.b.y + radius * std::sin(angle),
                ear.a.z + length * along};
          append_organ(d, "kernel", ear.id, p, p, .001);
        }
        d.events.push_back({{"kind", "silking_and_kernel_set"}, {"organ_id", ear.id}});
      }
  }
  const auto prior = d.organs;
  for (const auto& o : prior)
    if (o.type == "inflorescence" && !o.reproductive_started && d.flowering_day > 0 &&
        (!versioned_management_ || !o.removed) && o.development_age >= param("anthesis_delay_days", 25)) {
      d.organs[o.id - 1].reproductive_started = true;
      auto flower = append_organ(d, "flower", o.id, o.b, {o.b.x + .012, o.b.y, o.b.z}, .012);
      d.events.push_back({{"kind", "anthesis"}, {"organ_id", flower}});
      if (crop_ == "tomato") {
        int fruits = static_cast<int>(param("fruit_per_truss", 5));
        if (carbon_enabled_ && opt("fruit_set_flowers_intercept", 0) > 0) {
          // Flowers per truss FLPT = 7.1 + 0.37 VW, VW = dry weight (g) of the vegetative unit below the truss
          // (tomato-056 p53 eqn 3.3.2); fruits = FLPT x PFS(T)/100 with PFS = 97.2 - 1.70 (T-20) - 1.174 (T-20)^2
          // (p50 eqn 3.3.1, valid 17-23 degC, so the temperature is clamped to that range [E]). The truss is then
          // limited by the template maximum (round tomato about 10 flowers, p187), not by the version 1 fixed count.
          double unit_dw = 0;
          const int truss_rank = rank_of[o.parent];
          for (const auto& other : d.organs)
            if (!other.removed && !other.harvested) {
              int rank = 0;
              if (other.type == "stem" && other.parent == 0) rank = rank_of[other.id];
              else if (other.type == "leaf") rank = rank_of[other.parent];
              if (rank > 0 && rank > truss_rank - perunit && rank <= truss_rank) unit_dw += other.dry_mass;
            }
          const double dt = std::clamp(t, opt("fruit_set_pfs_temp_min_degC", 17), opt("fruit_set_pfs_temp_max_degC", 23)) -
                            opt("fruit_set_pfs_reference_temp_degC", 20);
          const double pfs = std::clamp(opt("fruit_set_pfs_intercept_pct", 97.2) + opt("fruit_set_pfs_linear_pct_per_degC", -1.70) * dt +
                                            opt("fruit_set_pfs_quadratic_pct_per_degC2", -1.174) * dt * dt,
                                        0., 100.) / 100;
          const double flowers = opt("fruit_set_flowers_intercept", 7.1) +
                                 opt("fruit_set_flowers_per_g_vegetative", .37) * unit_dw;
          fruits = std::min(static_cast<int>(opt("fruit_set_max_fruits_per_truss", 10)),
                            static_cast<int>(std::floor(flowers * pfs + .5)));
          // Source/sink abortion [E]: trailing mean of supply/demand below the full-set threshold.
          const int window = static_cast<int>(opt("fruit_set_trailing_days", 7));
          double sum = 0;
          int days = 0;
          for (size_t k = days_.size(); k > 0 && days < window; --k, ++days) sum += days_[k - 1].sink_satisfaction;
          const double mean_ratio = days > 0 ? sum / days : 1.;
          const double full = opt("fruit_set_sink_satisfaction_full", .7);
          fruits = std::max(static_cast<int>(opt("fruit_set_min_fruits_per_truss", 1)),
                            static_cast<int>(std::floor(fruits * std::min(1., mean_ratio / full) + .5)));
        }
        for (int f = 0; f < fruits; ++f) {
          double a = f * 2 * pi / std::max(1, fruits);
          Vec p{o.b.x + .035 * std::cos(a), o.b.y + .035 * std::sin(a), o.b.z - .04};
          append_organ(d, "fruit", o.id, p, p, .003);
        }
      }
    }
  if (crop_ == "potato" && !draft.continuation.tubers_initiated &&
      draft.continuation.development_days >= param("tuber_initiation_day", 35) - reference_emerge) {
    draft.continuation.tubers_initiated = true;
    int n = static_cast<int>(param("tuber_count", 8));
    double depth = param("tuber_depth_m", .15);
    for (int i = 0; i < n; ++i) {
      double a = 2 * pi * i / std::max(1, n), r = .12 + .08 * uniform(seed_, 3, static_cast<uint64_t>(i));
      Vec p{r * std::cos(a), r * std::sin(a), -depth};
      // each stolon leaves the underground base of one main stem (axis i mod axes); tubers stay on the stolon tips
      const Vec base = axis_base(i % drawn_axes);
      auto stolon = append_organ(d, "stolon", 1, {base.x, base.y, -.04}, p, .002);
      append_organ(d, "tuber", stolon, p, p, .006);
    }
    d.events.push_back({{"kind", "tuber_initiation"}});
  }
  if (d.day > emerge && (d.day - emerge) % 7 == 0 && d.day < emerge + 90) {
    double angle = 2 * pi * uniform(seed_, 4, static_cast<uint64_t>(d.day)),
           depth = param("root_depth_m", .8) * std::min(1., static_cast<double>(d.day - emerge) / 90) * .7,
           spread = param("root_spread_m", .35);
    uint32_t root = 0;
    for (const auto& o : d.organs)
      if (o.type == "root" && o.parent == 0) {
        root = o.id;
        break;
      }
    append_organ(d, "root", root, {0, 0, -depth},
                 {spread * std::cos(angle), spread * std::sin(angle), -depth - .08}, .0015);
  }
  if (group_variant("roots") == "F" && d.day == emerge + 28) {
    const double scale = param("fractal_root_scale", .62);
    const int depth = static_cast<int>(param("fractal_root_iterations", 3));
    lsystem::Rules rules{{'F',
                          {{1,
                            {{'F', scale, scale, 1},
                             {'[', 1, 1, 1},
                             {'+', 1, 1, 1},
                             {'&', 1, 1, 1},
                             {'F', scale, scale, 1},
                             {']', 1, 1, 1},
                             {'[', 1, 1, 1},
                             {'-', 1, 1, 1},
                             {'^', 1, 1, 1},
                             {'F', scale, scale, 1},
                             {']', 1, 1, 1}}}}}};
    auto word = lsystem::derive({{'F', param("root_spread_m", .35), .003, 1}}, rules, depth, seed_);
    auto segments = lsystem::interpret(word, {0, 0, -.04}, {0, 0, -1}, .55);
    uint32_t parent = 0;
    for (const auto& o : d.organs)
      if (o.type == "root" && o.parent == 0) {
        parent = o.id;
        break;
      }
    std::vector<uint32_t> ids;
    for (const auto& segment : segments) {
      auto id = append_organ(d, "root", segment.parent ? ids.at(segment.parent - 1) : parent, segment.start,
                             segment.end, segment.radius);
      ids.push_back(id);
    }
  }

  // Lateral and fractal roots grow over a thermal-time duration. A segment tree scales about the origin of its
  // first segment (the point where it leaves the primary root), so chained segments stay connected.
  {
    const double duration = opt("root_elongation_degC_day", 0), root_floor = opt("root_initial_length_fraction", .02);
    if (duration > 0) {
      std::vector<Vec> origin(d.organs.size() + 1);
      for (auto& o : d.organs) {
        if (o.type != "root" || o.parent == 0) continue;
        const bool top = d.organs[o.parent - 1].parent == 0;
        origin[o.id] = top ? o.a : origin[o.parent];
        const double target = std::max(root_floor, smoothstep(o.thermal_age / duration));
        const double ratio = target / std::max(1e-9, o.elongation);
        o.a = plus_v(origin[o.id], scale_v(minus_v(o.a, origin[o.id]), ratio));
        o.b = plus_v(origin[o.id], scale_v(minus_v(o.b, origin[o.id]), ratio));
        o.elongation = target;
      }
    }
  }

  // Lowest ripening truss for truss-linked leaf picking: leaves on nodes below it (minus a margin) are removed.
  int pick_below_rank = 0;
  if (crop_ == "tomato" && management_enabled("leaf_removal", false)) {
    for (const auto& o : d.organs) {
      if (o.type != "inflorescence" || o.removed) continue;
      bool ripening = false;
      for (const auto& f : d.organs)
        if (f.type == "fruit" && f.parent == o.id && !f.harvested && !f.removed && f.maturity >= opt("leaf_removal_ripening_maturity", .5)) {
          ripening = true;
          break;
        }
      if (ripening) {
        pick_below_rank = rank_of[o.parent] - static_cast<int>(opt("leaf_removal_margin_leaves", 0));
        break;  // inflorescences are created in node order, so the first ripening one is the lowest
      }
    }
  }

  const double ref_thermal_rate = std::max(1., opt("thermal_reference_temp_degC", 20) - base);  // degC d per reference day
  const bool picking_enabled = management_enabled("leaf_removal", false);
  // S tomato: vegetative units advance at the fruit development rate (TOMSIM, resources_v2.cpp)
  const bool unit_stage_clock = carbon_enabled_ && opt("vegetative_unit_to_fruit_sink_ratio", 0) > 0;
  double fruit_period_days = 1;
  if (unit_stage_clock) {
    fruit_period_days = param("fruit_growth_days", crop_ == "tomato" ? 59 : crop_ == "potato" ? 70 : 65);
    if (crop_ == "tomato")
      for (const auto& c : crop_data["clocks"])
        if (c.value("id", std::string{}) == "fruit_period_de_koning") fruit_period_days = clock_rate(c, t);
  }
  for (auto& o : d.organs) {
    double age = d.day - o.birth;
    if (o.harvested || o.removed) continue;
    if (o.type == "root" && o.parent == 0) {
      double f =
          std::min(1., static_cast<double>(std::max(0, d.day - emerge)) / param("root_growth_days", 90));
      o.b.z = -param("root_depth_m", crop_ == "maize" ? 1.5 : .8) * f;
    }
    if (o.type == "leaf" || o.type == "cotyledon") {
      // A managed (leaf-picking) canopy is not left to senesce: leaves are picked below the ripening truss first.
      const double senescence_days = picking_enabled ? opt("leaf_senescence_days_with_picking", param("leaf_senescence_days", 80))
                                                     : param("leaf_senescence_days", 80);
      const double senescence_tt = senescence_days * ref_thermal_rate,
                   decline_tt = opt("leaf_decline_days", 30) * ref_thermal_rate;
      if (management_enabled("leaf_removal", false)) {
        const bool aged = o.thermal_age > senescence_tt + decline_tt;
        const bool picked = o.type == "leaf" && pick_below_rank > 0 && rank_of[o.parent] > 0 &&
                            rank_of[o.parent] <= pick_below_rank;
        if (aged || picked) o.removed = true;
      }
      const double expansion_tt =
          (o.type == "cotyledon" ? param("cotyledon_expansion_days", 4) : param("leaf_expansion_days", 12)) *
          ref_thermal_rate;
      double f = o.type == "cotyledon" ? std::clamp(o.thermal_age / expansion_tt, .2, 1.)
                                       : std::clamp(o.thermal_age / expansion_tt, .03, 1.);
      if (o.thermal_age > senescence_tt) f *= std::max(.05, 1 - (o.thermal_age - senescence_tt) / decline_tt);
      const double potential_area =
          o.removed ? 0 : std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65 * f * f;
      o.growth = f;
      o.potential_area = potential_area;
      if (!carbon_enabled_) {
        o.area = potential_area;
        o.potential_mass =
            o.area * param("leaf_mass_per_area_dm_g_m2", 80) / dry_fraction(o, draft.parameters);
      } else if (o.removed) {
        o.area = 0;
      } else {
        // S: the carbon-built live area follows the same thermal-time lifespan as the blade (decline factor squared,
        // as for the potential area), applied as today's relative change, so senescence continues after harvest
        // or after the last truss.
        const auto live = [&](double age_tt) {
          const double g = age_tt > senescence_tt ? std::max(.05, 1 - (age_tt - senescence_tt) / decline_tt) : 1.;
          return g * g;
        };
        o.area *= live(o.thermal_age) / live(o.thermal_age - thermal);
        // TOMSIM vegetative-unit stage (tomato-072 p191: same development rate as the fruits), from leaf appearance
        if (o.type == "leaf" && unit_stage_clock) {
          if (initiation) {  // the stage may be below 0 before the count; `maturity` stays inside its 0-1 contract
            o.unit_stage = std::min(1., o.unit_stage + 1. / std::max(1., fruit_period_days));
            o.maturity = std::max(0., o.unit_stage);
          } else {
            o.maturity = std::min(1., o.maturity + 1. / std::max(1., fruit_period_days));
          }
        }
      }
      (void)age;
    }
    if (o.type == "fruit" || o.type == "tuber" || o.type == "kernel") {
      double duration = param("fruit_growth_days", crop_ == "tomato" ? 59 : crop_ == "potato" ? 70 : 65);
      if (crop_ == "tomato")
        for (const auto& c : crop_data["clocks"])
          if (c.value("id", std::string{}) == "fruit_period_de_koning") duration = clock_rate(c, t);
      o.maturity = std::min(1., o.maturity + 1. / std::max(1., duration));  // v2: stress does not slow maturation
      double growth = o.maturity * o.maturity * (3 - 2 * o.maturity);
      o.radius = param("fruit_radius_m", crop_ == "tomato"   ? .035
                                         : crop_ == "potato" ? .035
                                                             : .03) *
                 std::cbrt(std::max(.0001, growth));
      o.potential_mass = param("fruit_mass_g", crop_ == "maize" ? .3 : 100) * growth;
    }
  }
  (void)stress;
  (void)existing_organs;
  return {emerge, count, firstnode};
}
}  // namespace cropsim::sim
