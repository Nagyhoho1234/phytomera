#include <algorithm>
#include <cmath>
#include <numbers>
#include <stdexcept>
#include <tuple>

#include "cropsim/sim/w4_plant.hpp"

namespace cropsim::sim::w4_plant_v1::detail {

double stem_length_m(const OrganRecord& organ) {
  if (!organ.attached || organ.kind != OrganKind::internode) return 0.0;
  const bool basal = organ.axis_id == 0 && organ.rank <= 5;
  return (0.001 * (basal ? 5.07 : 12.85)) * std::pow(organ.structural_dm_mg, basal ? 0.24 : 0.21);
}

double stem_diameter_m(const OrganRecord& organ) {
  if (!organ.attached || organ.kind != OrganKind::internode) return 0.0;
  return (0.001 * 4.85) * std::pow(organ.structural_dm_mg, 0.11);
}

namespace {

Vec add(Vec a, Vec b) {
  return {a.x + b.x, a.y + b.y, a.z + b.z};
}
Vec scale(Vec a, double s) {
  return {a.x * s, a.y * s, a.z * s};
}

Vec azimuth(unsigned degrees) {
  switch (degrees % 360) {
  case 0:
    return {1, 0, 0};
  case 90:
    return {0, 1, 0};
  case 180:
    return {-1, 0, 0};
  case 270:
    return {0, -1, 0};
  default:
    const double radians = static_cast<double>(degrees % 360) * (std::numbers::pi / 180.0);
    return {std::cos(radians), std::sin(radians), 0};
  }
}

unsigned main_azimuth(unsigned rank) {
  return rank == 0 ? 0 : (90 + (rank - 1) * 137) % 360;
}

Vec stem_direction(std::uint32_t axis) {
  if (axis == 0) return {0, 0, 1};
  const auto horizontal = azimuth(main_azimuth(axis));
  return {0.5 * horizontal.x, 0.5 * horizontal.y, std::sqrt(3.0) * 0.5};
}

Vec leaf_azimuth(const OrganRecord& organ) {
  if (organ.kind == OrganKind::cotyledon) return azimuth(organ.slot == 2 ? 180 : 0);
  if (organ.axis_id == 0) return azimuth(main_azimuth(organ.rank) + (organ.slot == 2 ? 180 : 0));
  return azimuth(main_azimuth(organ.axis_id) + (organ.rank - 1) * 137);
}

std::vector<optics::LaminaFacet> opening_facets(const ProfileConfig& config, const State& opening) {
  std::vector<Vec> tips(opening.organs.size());
  std::vector<optics::LaminaFacet> facets;
  for (const auto& organ : opening.organs) {
    if (organ.kind == OrganKind::internode) {
      const Vec start = organ.parent_id == 0 ? Vec{} : tips.at(organ.parent_id - 1);
      tips[organ.id - 1] = add(start, scale(stem_direction(organ.axis_id), stem_length_m(organ)));
    }

    const double area = intrinsic_lamina_area_m2(organ);
    if (area == 0.0) continue;
    if (organ.parent_id == 0 || opening.organs[organ.parent_id - 1].kind != OrganKind::internode ||
        (organ.kind == OrganKind::leaf && organ.rank == 0))
      throw std::invalid_argument("positive lamina area requires an attached stem pose and leaf rank");
    const Vec base = tips.at(organ.parent_id - 1);
    const bool cotyledon = organ.kind == OrganKind::cotyledon;
    const bool rank_one = organ.axis_id == 0 && organ.rank == 1;
    const bool horizontal = cotyledon || rank_one;
    const double aspect = cotyledon ? 5.0 : rank_one ? 1.0 : 2.0;
    const double length = std::sqrt(area) * std::sqrt(aspect);
    const double width = area / length;
    if (!std::isfinite(length) || !std::isfinite(width) || length <= 0.0 || width <= 0.0)
      throw std::overflow_error("opening lamina dimensions are not representable");
    const auto xy = leaf_azimuth(organ);
    constexpr double inclination = 70.0 * (std::numbers::pi / 180.0);
    const Vec along =
        horizontal ? xy
                   : Vec{std::sin(inclination) * xy.x, std::sin(inclination) * xy.y, std::cos(inclination)};
    const Vec half_span = scale({-xy.y, xy.x, 0}, width * 0.5);
    const Vec end = add(base, scale(along, length));
    const Vec base_left = add(base, scale(half_span, -1)), base_right = add(base, half_span);
    const Vec tip_left = add(end, scale(half_span, -1)), tip_right = add(end, half_span);
    facets.push_back({organ.id, 1, base_left, base_right, tip_right, config.par_absorptance});
    facets.push_back({organ.id, 2, base_left, tip_right, tip_left, config.par_absorptance});
  }
  return facets;
}

auto key(const PatchInput& row) {
  return std::pair{row.leaf_id, row.patch_id};
}

PatchInput patch_input(const optics::Patch& patch, double absorbed) {
  return {patch.leaf_id, patch.patch_id, patch.facet_id, patch.child_path, patch.active_area_m2, absorbed};
}

void check_area(const State& opening, const std::vector<optics::Patch>& patches,
                DayDiagnostics& diagnostics) {
  auto patch = patches.begin();
  for (const auto& organ : opening.organs) {
    double measured = 0.0;
    while (patch != patches.end() && patch->leaf_id == organ.id) measured += (patch++)->active_area_m2;
    const double expected = intrinsic_lamina_area_m2(organ);
    if (!std::isfinite(measured) ||
        (expected == 0.0 ? measured != 0.0 : std::abs(measured - expected) / expected > 2e-12))
      throw std::overflow_error("opening geometric patches fail one-sided area closure for leaf " +
                                std::to_string(organ.id));
    diagnostics.opening_lamina_area_m2 += measured;
  }
  if (patch != patches.end() || !std::isfinite(diagnostics.opening_lamina_area_m2))
    throw std::overflow_error("invalid plant opening lamina area or identity");
}

void prescribed_rows(const IntervalInput& input, const std::vector<optics::Patch>& patches,
                     IntervalResult& interval) {
  auto rows = input.patches;
  std::ranges::sort(rows, {}, key);
  if (rows.size() != patches.size())
    throw std::invalid_argument("prescribed light requires each opening patch once");
  for (std::size_t i = 0; i < rows.size(); ++i) {
    const auto& row = rows[i];
    const auto& expected = patches[i];
    if (row.leaf_id != expected.leaf_id || row.patch_id != expected.patch_id ||
        row.facet_id != expected.facet_id || row.child_path != expected.child_path ||
        row.active_area_m2 != expected.active_area_m2)
      throw std::invalid_argument("prescribed light has a stale or duplicate opening patch identity or area");
    if (!std::isfinite(row.absorbed_par_umol_photons_m2_s) || row.absorbed_par_umol_photons_m2_s < 0.0)
      throw std::invalid_argument("prescribed absorbed PAR must be finite and nonnegative");
    interval.patches.push_back({row, {}});
  }
}

} // namespace

void resolve_opening_light(const ProfileConfig& config, const State& opening, const DayInput& forcing,
                           DayDiagnostics& diagnostics) {
  const auto facets = opening_facets(config, opening);
  const auto scene = optics::build_scene(facets, {}, config.subdivision_depth);
  const auto registry = scene.patches();
  diagnostics.opening_patches.assign(registry.begin(), registry.end());
  diagnostics.hit_resolution_m = scene.hit_resolution_m();
  check_area(opening, diagnostics.opening_patches, diagnostics);

  std::vector<std::vector<optics::AbsorbedPatch>> resolved;
  if (config.light_mode == LightMode::geometry_resolved_direct) {
    std::vector<std::uint32_t> active_ids;
    for (const auto& patch : registry)
      if (active_ids.empty() || active_ids.back() != patch.leaf_id) active_ids.push_back(patch.leaf_id);
    std::vector<std::vector<optics::Beam>> beam_intervals;
    beam_intervals.reserve(forcing.intervals.size());
    for (const auto& input : forcing.intervals) beam_intervals.push_back(input.beams);
    resolved = optics::resolve_day(scene, active_ids, beam_intervals);
  }
  for (std::size_t i = 0; i < forcing.intervals.size(); ++i) {
    const auto& input = forcing.intervals[i];
    IntervalResult interval{input.start_hour, input.end_hour, input.end_hour - input.start_hour, {}};
    if (config.light_mode == LightMode::prescribed_absorbed) {
      prescribed_rows(input, diagnostics.opening_patches, interval);
    } else {
      const auto& rows = resolved[i];
      if (rows.size() != registry.size())
        throw std::logic_error("optical provider returned incomplete registry");
      for (std::size_t j = 0; j < rows.size(); ++j) {
        const auto& row = rows[j];
        const auto& patch = registry[j];
        if (row.leaf_id != patch.leaf_id || row.patch_id != patch.patch_id)
          throw std::logic_error("optical provider returned a different opening patch");
        interval.patches.push_back({patch_input(patch, row.absorbed_par_umol_photons_m2_s), {}});
      }
    }
    diagnostics.intervals.push_back(std::move(interval));
  }
}

} // namespace cropsim::sim::w4_plant_v1::detail
