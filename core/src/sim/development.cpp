#include <algorithm>
#include <cmath>

#include "cropsim/lsystem/lsystem.hpp"

#include "simulation_detail.hpp"

namespace cropsim::sim {
using detail::append_organ;
using detail::number;
using detail::pi;
using detail::text;

Simulation::Development Simulation::advance_development(StepDraft& draft, double t, double stress) {
  auto& d = draft.day;
  const auto& opening = days_.back();
  const auto& crop_data = template_;
  const auto param = [&](std::string_view key, double fallback) {
    return resolve_parameter(key, fallback, draft.parameters);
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
  double base = param("leaf_base_temp", crop_ == "maize" ? 8 : crop_ == "potato" ? 0 : 4);
  double thermal = std::max(0., t - base);
  d.lifecycle_thermal_time += std::max(0., std::min(t, 35.) - lifecycle_base);
  d.thermal_time = d.lifecycle_thermal_time;
  double rate = param("leaf_appearance_per_day", crop_ == "maize" ? .34 : crop_ == "potato" ? .6 : .42);
  std::string clock = text(crop_data["phenology"].value("simulation", Json::object()), "leaf_clock",
                           crop_ == "tomato"  ? "tomato_log_rate"
                           : crop_ == "maize" ? "maize_apsim_bilinear"
                                              : "potato_linear_base0");
  if (clock == "tomato_log_rate") {
    for (const auto& c : crop_data["clocks"])
      if (c.value("id", std::string{}) == "truss_appearance")
        rate = 3 * clock_rate(c, t, std::max(0., (draft.continuation.leaf_progress - 9) / 3));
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
  }
  if (d.day > emerge) draft.continuation.development_days += development_rate;
  for (auto& o : d.organs) o.development_age += development_rate;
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
  if (d.day >= emerge && capped == 0 && d.maturity_day == 0)
    draft.continuation.leaf_progress += rate * std::sqrt(stress);
  int maxleaf = static_cast<int>(param("max_leaf_count", crop_ == "maize"    ? 20
                                                         : crop_ == "potato" ? 35
                                                                             : 120));
  double cessation = number(life, "shoot_cessation_day", 0);
  if (cessation > 0 && d.day > cessation) draft.continuation.leaf_progress = opening.leaf_count;
  int count = std::min(maxleaf, static_cast<int>(draft.continuation.leaf_progress));
  d.leaf_count = count;
  double internode = param("internode_length_m", crop_ == "maize"    ? .12
                                                 : crop_ == "potato" ? .035
                                                                     : .065),
         stemradius = param("stem_radius_m", .005);
  int firstnode = static_cast<int>(param("first_reproductive_node", crop_ == "tomato"  ? 9
                                                                    : crop_ == "maize" ? 15
                                                                                       : 12));
  int perunit = std::max(1, static_cast<int>(param("leaves_per_reproductive_unit", 3)));
  double divergence = crop_ == "maize" ? pi : 140 * pi / 180;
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
  for (int n = static_cast<int>(opening.leaf_count) + 1; n <= count; ++n) {
    double angle = divergence * n + (uniform(seed_, 1, static_cast<uint64_t>(n)) - .5) * .15;
    auto height = [&](int rank) {
      double h = 0;
      for (int k = 1; k <= rank; ++k)
        h += internode * (group_variant("shoot") == "F"
                              ? 1 + param("fractal_internode_variation", .2) *
                                        (uniform(seed_, 5, static_cast<uint64_t>(k)) - .5)
                              : 1);
      return h;
    };
    Vec a{0, 0, height(n - 1)}, b{0, 0, height(n)};
    auto stem = append_organ(d, "stem", 0, a, b, stemradius);
    double len = param("leaf_length_m", crop_ == "maize"    ? .65
                                        : crop_ == "potato" ? .18
                                                            : .4),
           w = param("leaf_width_m", crop_ == "maize" ? .06 : .14);
    if (group_variant("leaves") == "F") {
      len *= .88 + .24 * uniform(seed_, 2, static_cast<uint64_t>(n));
    }
    append_organ(d, "leaf", stem, b, {std::cos(angle) * len, std::sin(angle) * len, b.z + len * .22}, .001,
                 w);
    if (crop_ == "tomato" && n >= firstnode && (n - firstnode) % perunit == 0) {
      auto truss = append_organ(d, "inflorescence", stem, b,
                                {.15 * std::cos(angle + .8), .15 * std::sin(angle + .8), b.z + .025}, .003);
      d.events.push_back({{"kind", "truss_initiation"}, {"organ_id", truss}, {"node", n}});
    }
    if (crop_ == "maize" && n == maxleaf - static_cast<int>(param("ear_node_offset_from_top", 5))) {
      append_organ(d, "ear", stem, b, {.07, 0, b.z + param("ear_length_m", .18)}, param("ear_radius_m", .025),
                   .055);
      d.events.push_back({{"kind", "ear_initiation"}, {"node", n}});
    }
    if (crop_ == "maize" && n == maxleaf) append_organ(d, "tassel", stem, b, {0, 0, b.z + .22}, .003, .14);
    if (crop_ == "tomato" && !management_enabled("side_shoot_removal", true) && n % 4 == 0) {
      Vec tip{.25 * std::cos(angle), .25 * std::sin(angle), b.z + .15};
      auto branch = append_organ(d, "stem", stem, b, tip, stemradius * .6);
      append_organ(d, "leaf", branch, tip,
                   {tip.x + .15 * std::cos(angle + .6), tip.y + .15 * std::sin(angle + .6), tip.z + .05},
                   .001, w * .7);
    }
    if (crop_ == "potato" && n == firstnode)
      append_organ(d, "inflorescence", stem, b, {.06, 0, b.z + .06}, .003);
  }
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
        o.development_age >= param("anthesis_delay_days", 25)) {
      d.organs[o.id - 1].reproductive_started = true;
      auto flower = append_organ(d, "flower", o.id, o.b, {o.b.x + .012, o.b.y, o.b.z}, .012);
      d.events.push_back({{"kind", "anthesis"}, {"organ_id", flower}});
      if (crop_ == "tomato") {
        int fruits = static_cast<int>(param("fruit_per_truss", 5));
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
      auto stolon = append_organ(d, "stolon", 1, {0, 0, -.04}, p, .002);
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
  for (auto& o : d.organs) {
    double age = d.day - o.birth;
    if (o.harvested || o.removed) continue;
    if (o.type == "root" && o.parent == 0) {
      double f =
          std::min(1., static_cast<double>(std::max(0, d.day - emerge)) / param("root_growth_days", 90));
      o.b.z = -param("root_depth_m", crop_ == "maize" ? 1.5 : .8) * f;
    }
    if (o.type == "leaf" || o.type == "cotyledon") {
      if (management_enabled("leaf_removal", false) && age > param("leaf_senescence_days", 80) + 30)
        o.removed = true;
      double f = o.type == "cotyledon" ? std::clamp(age / param("cotyledon_expansion_days", 4), .2, 1.)
                                       : std::clamp(age / param("leaf_expansion_days", 12), .03, 1.);
      double senescence = param("leaf_senescence_days", 80);
      if (age > senescence) f *= std::max(.05, 1 - (age - senescence) / 30);
      o.growth = f;
      o.area = o.removed ? 0 : std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65 * f * f;
      o.potential_mass = o.area * param("leaf_mass_per_area_dm_g_m2", 80) / dry_fraction(o, draft.parameters);
    }
    if (o.type == "fruit" || o.type == "tuber" || o.type == "kernel") {
      double duration = param("fruit_growth_days", crop_ == "tomato" ? 59 : crop_ == "potato" ? 70 : 65);
      if (crop_ == "tomato")
        for (const auto& c : crop_data["clocks"])
          if (c.value("id", std::string{}) == "fruit_period_de_koning") duration = clock_rate(c, t);
      o.maturity = std::min(1., o.maturity + (stress > 0 ? stress : 0) / std::max(1., duration));
      double growth = o.maturity * o.maturity * (3 - 2 * o.maturity);
      o.radius = param("fruit_radius_m", crop_ == "tomato"   ? .035
                                         : crop_ == "potato" ? .035
                                                             : .03) *
                 std::cbrt(std::max(.0001, growth));
      o.potential_mass = param("fruit_mass_g", crop_ == "maize" ? .3 : 100) * growth;
    }
  }
  return {emerge, count, firstnode};
}
} // namespace cropsim::sim
