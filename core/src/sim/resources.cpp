#include <algorithm>
#include <cmath>

#include "simulation_detail.hpp"

namespace cropsim::sim {
using detail::invalid;
using detail::number;
using detail::pi;

double Simulation::dry_fraction(const Organ& o, ParameterUpdates& updates) {
  return resolve_parameter(o.type == "leaf" || o.type == "cotyledon" ? "leaf_dry_matter_fraction"
                           : o.type == "root" || o.type == "stolon"  ? "root_dry_matter_fraction"
                           : o.type == "fruit" || o.type == "tuber" || o.type == "kernel"
                               ? "fruit_dry_matter_fraction"
                               : "stem_dry_matter_fraction",
                           o.type == "fruit"    ? .056
                           : o.type == "tuber"  ? .20
                           : o.type == "kernel" ? .85
                           : o.type == "stem"   ? .15
                                                : .1,
                           updates);
}

void Simulation::realize_resources(StepDraft& draft, const Json& env, double stress) {
  auto& d = draft.day;
  const auto& opening = days_.back();
  const auto param = [&](std::string_view key, double fallback) {
    return resolve_parameter(key, fallback, draft.parameters);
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
  // S: daily dry-matter source/sink allocation. All fluxes and reserves are gDM.
  if (carbon_enabled_) {
    const double par =
        number(env, "par_mj_m2_day",
               number(env, "radiation_mj_m2_day", 15) * param("global_radiation_to_par_fraction", .5));
    const double rue = param("assimilation_rue_g_mj", 2.5), ground_area = number(env, "ground_area_m2", .4);
    double source_area = 0;
    double opening_dry_biomass = opening.dry_biomass_g;
    if (draft.post_prune_opening) {
      source_area = draft.post_prune_opening->leaf_area;
      opening_dry_biomass = draft.post_prune_opening->dry_biomass;
    } else {
      for (const auto& leaf : opening.organs)
        if ((leaf.type == "leaf" || leaf.type == "cotyledon") && !leaf.removed) source_area += leaf.area;
    }
    const double gross = std::max(0., par * ground_area *
                                          (1 - std::exp(-param("light_extinction_coefficient", .65) *
                                                        source_area / std::max(.001, ground_area))) *
                                          rue * stress);
    const double maintenance = std::min(
        d.reserve_dry_g + gross, param("maintenance_respiration_per_day", .015) * opening_dry_biomass);
    const double available = std::max(0., d.reserve_dry_g + gross - maintenance);
    auto group = [](const Organ& o) {
      return o.type == "leaf" || o.type == "cotyledon"                      ? 0
             : o.type == "fruit" || o.type == "tuber" || o.type == "kernel" ? 1
             : o.type == "root" || o.type == "stolon"                       ? 3
                                                                            : 2;
    };
    std::array<double, 4> demands{}, allocations{};
    for (const auto& o : d.organs)
      if (!o.harvested && !o.removed)
        demands[static_cast<size_t>(group(o))] +=
            std::max(0., o.potential_mass * dry_fraction(o, draft.parameters) - o.dry_mass);
    // E stage-dependent partition quotas protect the seedling photosynthetic source from root sink demand.
    const bool filling = demands[1] > 0;
    double leaf_share = param("allocation_leaf_fraction_vegetative", .6),
           root_share = param("allocation_root_fraction", .2);
    if (filling) {
      leaf_share = param("allocation_leaf_fraction_filling", .2);
      root_share = param("allocation_root_fraction_filling", .1);
    }
    std::array<double, 4> fractions{leaf_share, filling ? param("allocation_reproductive_fraction", .6) : 0.,
                                    filling ? .1 : .2, root_share};
    double sum_fraction = 0;
    for (double v : fractions) {
      if (v < 0) invalid("carbon allocation fractions must be nonnegative");
      sum_fraction += v;
    }
    if (sum_fraction <= 0) invalid("carbon allocation requires a positive total fraction");
    double allocated = 0;
    for (size_t g = 0; g < 4; ++g) {
      allocations[g] = std::min(demands[g], available * fractions[g] / sum_fraction);
      allocated += allocations[g];
    }
    double remaining_demand = 0;
    for (size_t g = 0; g < 4; ++g) remaining_demand += demands[g] - allocations[g];
    const double redistribute = std::min(available - allocated, remaining_demand);
    if (remaining_demand > 0)
      for (size_t g = 0; g < 4; ++g)
        allocations[g] += (demands[g] - allocations[g]) * redistribute / remaining_demand;
    allocated += redistribute;
    for (auto& o : d.organs)
      if (!o.harvested && !o.removed) {
        size_t g = static_cast<size_t>(group(o));
        double demand = std::max(0., o.potential_mass * dry_fraction(o, draft.parameters) - o.dry_mass);
        o.dry_mass += demands[g] > 0 ? demand * allocations[g] / demands[g] : 0;
        o.mass = o.dry_mass / dry_fraction(o, draft.parameters);
      }
    for (auto& o : d.organs)
      if (!o.harvested && !o.removed) {
        if (o.type == "leaf" || o.type == "cotyledon") {
          o.area = std::min(o.area, o.dry_mass / param("leaf_mass_per_area_dm_g_m2", 80));
          const double full_area = std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65;
          o.growth = std::sqrt(std::clamp(o.area / std::max(1e-12, full_area), 0., 1.));
        }
        if (o.type == "fruit" || o.type == "tuber" || o.type == "kernel")
          o.radius = param("fruit_radius_m", .035) *
                     std::cbrt(std::clamp(o.mass / param("fruit_mass_g", 100), 0., 1.));
      }
    d.assimilated_dry_g += gross;
    d.respired_dry_g += maintenance;
    d.reserve_dry_g = available - allocated;
    draft.continuation.carbon = d.assimilated_dry_g;
  }
}
} // namespace cropsim::sim
