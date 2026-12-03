#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <span>
#include <vector>

#include "cropsim/sim/simulation.hpp"

namespace cropsim::sim::w4_light_geometry_v1 {

inline constexpr unsigned max_subdivision_depth = 8;
inline constexpr std::size_t max_primitives = 4096;
inline constexpr std::size_t max_patches = 1'000'000;
inline constexpr std::size_t max_rays = 16'000'000;

struct LaminaFacet {
  std::uint32_t leaf_id{};
  std::uint32_t facet_id{};
  Vec a_m, b_m, c_m;
  double par_absorptance{};
};

struct OpaqueFacet {
  std::uint32_t blocker_id{};
  Vec a_m, b_m, c_m;
};

struct Beam {
  Vec toward_light;
  double normal_par_umol_photons_m2_s{};
};

struct Patch {
  std::uint32_t leaf_id{};
  std::uint32_t patch_id{};
  std::uint32_t facet_id{};
  // Base-four path at the scene depth, with digits for a, b, c and centre in order.
  std::uint32_t child_path{};
  double active_area_m2{};
};

struct AbsorbedPatch {
  std::uint32_t leaf_id{};
  std::uint32_t patch_id{};
  double absorbed_par_umol_photons_m2_s{};
};

namespace detail {
struct SceneData;
}

class Scene {
 public:
  std::span<const Patch> patches() const;
  double hit_resolution_m() const;

 private:
  explicit Scene(std::shared_ptr<const detail::SceneData> data);
  std::shared_ptr<const detail::SceneData> data_;
  friend Scene build_scene(std::span<const LaminaFacet>, std::span<const OpaqueFacet>, unsigned);
  friend std::vector<std::vector<AbsorbedPatch>> resolve_day(const Scene&, std::span<const std::uint32_t>,
                                                             std::span<const std::vector<Beam>>);
};

Scene build_scene(std::span<const LaminaFacet> laminae, std::span<const OpaqueFacet> blockers,
                  unsigned subdivision_depth);

// Each returned row vector belongs to the corresponding interval, with patches ordered by leaf and ID.
std::vector<std::vector<AbsorbedPatch>> resolve_day(const Scene& scene,
                                                    std::span<const std::uint32_t> active_leaf_ids,
                                                    std::span<const std::vector<Beam>> interval_beams);

// Use native LOD 0 tomato laminae and one physical winding. Include only selected, live source organs.
std::vector<LaminaFacet> make_tomato_laminae(std::span<const Organ> represented_leaves,
                                             double par_absorptance);

} // namespace cropsim::sim::w4_light_geometry_v1
