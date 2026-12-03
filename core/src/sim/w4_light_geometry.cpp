#include "cropsim/sim/w4_light_geometry.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <set>
#include <stdexcept>
#include <utility>

#include "w4_light_geometry_detail.hpp"

namespace cropsim::sim::w4_light_geometry_v1 {
namespace detail {

struct Primitive {
  Triangle triangle;
  Triangle local_triangle;
  Vec normal;
  double local_scale;
  double determinant_floor;
  std::uint32_t leaf_id;
  Bounds bounds;
};

struct Sample {
  Vec centroid;
  std::uint32_t primitive;
  double absorptance;
};

struct SceneData {
  std::vector<Primitive> primitives;
  std::vector<Patch> patches;
  std::vector<Sample> samples;
  std::set<std::uint32_t> leaves;
  double resolution_m;
  double resolution_scaled;
  TriangleIndex index;

  SceneData(std::vector<Primitive> primitives_arg, std::vector<Patch> patches_arg,
            std::vector<Sample> samples_arg, std::set<std::uint32_t> leaves_arg, double resolution_m_arg,
            double resolution_scaled_arg)
      : primitives(std::move(primitives_arg)), patches(std::move(patches_arg)),
        samples(std::move(samples_arg)), leaves(std::move(leaves_arg)), resolution_m(resolution_m_arg),
        resolution_scaled(resolution_scaled_arg),
        index(primitives.size(), [this](std::size_t i) { return primitives[i].triangle; }) {}
};

} // namespace detail
namespace {
using detail::Bounds;
using detail::cross;
using detail::dot;
using detail::mul;
using detail::plus;
using detail::Primitive;
using detail::sub;
using detail::Triangle;

constexpr double relative_resolution = 64.0 * std::numeric_limits<double>::epsilon();

bool finite(Vec v) {
  return std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z);
}

double max_abs(Vec v) {
  return std::max({std::abs(v.x), std::abs(v.y), std::abs(v.z)});
}

Vec divide(Vec v, double divisor) {
  return {v.x / divisor, v.y / divisor, v.z / divisor};
}

double length(Vec v) {
  return std::hypot(v.x, v.y, v.z);
}

bool same_point(Vec a, Vec b) {
  return a.x == b.x && a.y == b.y && a.z == b.z;
}

double compensated_difference(double a, double b, double c, double d) {
  const double product = c * d;
  return std::fma(a, b, -product) - std::fma(c, d, -product);
}

Vec accurate_cross(Vec a, Vec b) {
  return {compensated_difference(a.y, b.z, a.z, b.y), compensated_difference(a.z, b.x, a.x, b.z),
          compensated_difference(a.x, b.y, a.y, b.x)};
}

struct LocalTriangle {
  Triangle points;
  Vec normal;
  double scale;
  double normal_length;
};

LocalTriangle local_triangle(const Triangle& triangle) {
  const Vec e1 = sub(triangle[1], triangle[0]);
  const Vec e2 = sub(triangle[2], triangle[0]);
  const double scale = std::max(max_abs(e1), max_abs(e2));
  if (!std::isfinite(scale)) throw std::overflow_error("light facet has nonrepresentable edges");
  if (scale == 0.0) throw std::invalid_argument("light facet has zero area");
  const Vec a = divide(e1, scale);
  const Vec b = divide(e2, scale);
  const Vec perpendicular = accurate_cross(a, b);
  const double normal_length = length(perpendicular);
  if (normal_length == 0.0) throw std::invalid_argument("light facet has zero area");
  return {{Vec{}, a, b}, divide(perpendicular, normal_length), scale, normal_length};
}

double area(const LocalTriangle& triangle) {
  int scale_exp, normal_exp;
  const double scale = std::frexp(triangle.scale, &scale_exp);
  const double normal = std::frexp(triangle.normal_length, &normal_exp);
  const double value = std::scalbn(normal * scale * scale, normal_exp + 2 * scale_exp - 1);
  if (!std::isfinite(value) || value <= 0.0)
    throw std::overflow_error("light facet area is not representable");
  return value;
}

struct Frame {
  Vec low, high;
  int exponent{};
  double resolution_m{};
  double resolution_scaled{};

  Vec position(Vec point) const {
    const auto offset = sub(point, low);
    return {std::scalbn(offset.x, -exponent), std::scalbn(offset.y, -exponent),
            std::scalbn(offset.z, -exponent)};
  }
};

Frame frame_for(std::span<const LaminaFacet> laminae, std::span<const OpaqueFacet> blockers) {
  if (laminae.empty() && blockers.empty()) return {};
  const double inf = std::numeric_limits<double>::infinity();
  Frame frame{{inf, inf, inf}, {-inf, -inf, -inf}};
  const auto extend = [&](const auto& facet) {
    for (const Vec point : Triangle{facet.a_m, facet.b_m, facet.c_m}) {
      if (!finite(point)) throw std::invalid_argument("light scene coordinates must be finite");
      frame.low = {std::min(frame.low.x, point.x), std::min(frame.low.y, point.y),
                   std::min(frame.low.z, point.z)};
      frame.high = {std::max(frame.high.x, point.x), std::max(frame.high.y, point.y),
                    std::max(frame.high.z, point.z)};
    }
  };
  for (const auto& facet : laminae) extend(facet);
  for (const auto& facet : blockers) extend(facet);
  const double extent = max_abs(sub(frame.high, frame.low));
  if (!std::isfinite(extent)) throw std::overflow_error("light scene extent is not representable");
  if (extent == 0.0) throw std::invalid_argument("light scene has zero extent");
  const double fraction = std::frexp(extent, &frame.exponent);
  frame.resolution_m = relative_resolution * extent;
  frame.resolution_scaled = relative_resolution * fraction;
  if (frame.resolution_m == 0.0) throw std::overflow_error("light scene resolution is not representable");
  return frame;
}

Primitive normalize_primitive(const Triangle& physical, Vec normal, std::uint32_t leaf, const Frame& frame) {
  const Triangle normalized{frame.position(physical[0]), frame.position(physical[1]),
                            frame.position(physical[2])};
  const auto local = local_triangle(normalized);
  Bounds bounds;
  for (const auto vertex : normalized) bounds.extend(vertex);
  return {normalized, local.points, normal, local.scale, relative_resolution * local.normal_length,
          leaf,       bounds};
}

bool bounds_touch(const Bounds& a, const Bounds& b, double resolution) {
  return a.high.x + resolution >= b.low.x && b.high.x + resolution >= a.low.x &&
         a.high.y + resolution >= b.low.y && b.high.y + resolution >= a.low.y &&
         a.high.z + resolution >= b.low.z && b.high.z + resolution >= a.low.z;
}

bool on_plane(const Primitive& plane, const Triangle& points, double resolution) {
  for (const auto point : points)
    if (std::abs(dot(plane.normal, sub(point, plane.triangle[0]))) > resolution) return false;
  return true;
}

struct Point2 {
  double x, y;
};

Point2 project(Vec position, int normal_axis) {
  if (normal_axis == 0) return {position.y, position.z};
  if (normal_axis == 1) return {position.x, position.z};
  return {position.x, position.y};
}

bool separated_by_edge(const Triangle& first, const Triangle& second, int axis, double resolution) {
  for (std::size_t i = 0; i < first.size(); ++i) {
    const auto start = project(first[i], axis);
    const auto end = project(first[(i + 1) % 3], axis);
    const double dx = end.x - start.x, dy = end.y - start.y;
    const auto side = [&](Vec point) {
      const auto p = project(point, axis);
      return compensated_difference(dx, p.y - start.y, dy, p.x - start.x);
    };
    const double interior = side(first[(i + 2) % 3]);
    const double sign = std::copysign(1.0, interior);
    const double boundary = resolution * std::hypot(dx, dy);
    if (std::ranges::none_of(second, [&](Vec point) { return sign * side(point) > boundary; })) return true;
  }
  return false;
}

bool overlap(const Primitive& a, const Primitive& b, double resolution) {
  if (!bounds_touch(a.bounds, b.bounds, resolution)) return false;
  if (std::ranges::all_of(a.triangle, [&](Vec vertex) {
        return std::ranges::any_of(b.triangle, [&](Vec other) { return same_point(vertex, other); });
      }))
    return true;
  if (!on_plane(a, b.triangle, resolution) || !on_plane(b, a.triangle, resolution)) return false;
  const auto n = a.normal;
  const int axis = std::abs(n.x) == max_abs(n) ? 0 : std::abs(n.y) == max_abs(n) ? 1 : 2;
  return !separated_by_edge(a.triangle, b.triangle, axis, resolution) &&
         !separated_by_edge(b.triangle, a.triangle, axis, resolution);
}

void sample(const Triangle& triangle, unsigned depth, std::uint32_t path, auto& emit) {
  if (depth == 0) {
    emit(mul(plus(plus(triangle[0], triangle[1]), triangle[2]), 1.0 / 3.0), path);
    return;
  }
  const auto [a, b, c] = triangle;
  const Vec ab = mul(plus(a, b), 0.5), bc = mul(plus(b, c), 0.5), ca = mul(plus(c, a), 0.5);
  sample({a, ab, ca}, depth - 1, path * 4, emit);
  sample({ab, b, bc}, depth - 1, path * 4 + 1, emit);
  sample({ca, bc, c}, depth - 1, path * 4 + 2, emit);
  sample({ab, bc, ca}, depth - 1, path * 4 + 3, emit);
}

Beam normalized_beam(Beam beam) {
  if (!finite(beam.toward_light) || max_abs(beam.toward_light) == 0.0)
    throw std::invalid_argument("beam direction must be finite and nonzero");
  if (!std::isfinite(beam.normal_par_umol_photons_m2_s) || beam.normal_par_umol_photons_m2_s < 0.0)
    throw std::invalid_argument("beam normal PAR must be finite and nonnegative");
  const auto direction = divide(beam.toward_light, max_abs(beam.toward_light));
  beam.toward_light = divide(direction, length(direction));
  return beam;
}

bool shadowed(const detail::SceneData& scene, const detail::Sample& receiver, Vec direction,
              const std::set<std::uint32_t>& active) {
  bool blocked = false;
  const double maximum = std::numeric_limits<double>::infinity();
  scene.index.visit(receiver.centroid, direction, maximum, 0.0, scene.resolution_scaled,
                    [&](std::uint32_t id) {
                      if (id == receiver.primitive) return false;
                      const auto& primitive = scene.primitives[id];
                      if (primitive.leaf_id != 0 && !active.contains(primitive.leaf_id)) return false;
                      const auto local_origin =
                          divide(sub(receiver.centroid, primitive.triangle[0]), primitive.local_scale);
                      if (!finite(local_origin))
                        throw std::overflow_error("optical ray origin is not representable at blocker scale");
                      const double distance =
                          detail::intersection_distance(primitive.local_triangle, local_origin, direction,
                                                        primitive.determinant_floor, relative_resolution) *
                          primitive.local_scale;
                      if (!std::isfinite(distance))
                        throw std::overflow_error("optical hit distance is not representable");
                      blocked = distance > scene.resolution_scaled;
                      return blocked;
                    });
  return blocked;
}

struct FluxSum {
  double sum{};
  int exponent{};

  void add(double beam, double incidence, double absorptance) {
    int a, b, c;
    const double beam_fraction = std::frexp(beam, &a);
    const double incidence_fraction = std::frexp(incidence, &b);
    const double absorptance_fraction = std::frexp(absorptance, &c);
    const double fraction = beam_fraction * incidence_fraction * absorptance_fraction;
    const int term_exponent = a + b + c;
    if (sum == 0.0 || term_exponent > exponent) {
      sum = std::scalbn(sum, exponent - term_exponent) + fraction;
      exponent = term_exponent;
    } else {
      sum += std::scalbn(fraction, term_exponent - exponent);
    }
  }

  double value() const {
    if (sum == 0.0) return 0.0;
    const double result = std::scalbn(sum, exponent);
    if (!std::isfinite(result) || result == 0.0)
      throw std::overflow_error("positive absorbed PAR is not representable");
    return result;
  }
};

} // namespace

Scene::Scene(std::shared_ptr<const detail::SceneData> data) : data_(std::move(data)) {}

std::span<const Patch> Scene::patches() const {
  if (!data_) throw std::invalid_argument("empty light scene handle");
  return data_->patches;
}

double Scene::hit_resolution_m() const {
  if (!data_) throw std::invalid_argument("empty light scene handle");
  return data_->resolution_m;
}

Scene build_scene(std::span<const LaminaFacet> laminae, std::span<const OpaqueFacet> blockers,
                  unsigned subdivision_depth) {
  if (subdivision_depth > max_subdivision_depth || laminae.size() > max_primitives ||
      blockers.size() > max_primitives - laminae.size())
    throw std::invalid_argument("light scene exceeds primitive or subdivision bounds");
  const std::size_t per_facet = std::size_t{1} << (2 * subdivision_depth);
  if (laminae.size() > max_patches / per_facet)
    throw std::invalid_argument("light scene exceeds patch bound");
  const auto frame = frame_for(laminae, blockers);
  std::vector<LaminaFacet> receivers(laminae.begin(), laminae.end());
  std::vector<OpaqueFacet> opaque(blockers.begin(), blockers.end());
  std::ranges::sort(receivers, [](const auto& a, const auto& b) {
    return std::pair{a.leaf_id, a.facet_id} < std::pair{b.leaf_id, b.facet_id};
  });
  std::ranges::sort(opaque, {}, &OpaqueFacet::blocker_id);

  std::vector<Primitive> primitives;
  std::vector<Patch> patches;
  std::vector<detail::Sample> samples;
  std::set<std::uint32_t> leaves;
  primitives.reserve(receivers.size() + opaque.size());
  patches.reserve(receivers.size() * per_facet);
  samples.reserve(receivers.size() * per_facet);
  std::uint32_t previous_leaf = 0, previous_facet = 0, patch = 0;
  for (const auto& facet : receivers) {
    if (facet.leaf_id == 0 || (facet.leaf_id == previous_leaf && facet.facet_id == previous_facet))
      throw std::invalid_argument("light lamina leaf IDs must be positive and facet IDs unique within leaf");
    if (!std::isfinite(facet.par_absorptance) || facet.par_absorptance < 0.0 || facet.par_absorptance > 1.0)
      throw std::invalid_argument("lamina PAR absorptance must be in [0, 1]");
    if (facet.leaf_id != previous_leaf) {
      leaves.insert(facet.leaf_id);
      patch = 0;
    }
    previous_leaf = facet.leaf_id;
    previous_facet = facet.facet_id;
    const Triangle triangle{facet.a_m, facet.b_m, facet.c_m};
    const auto physical = local_triangle(triangle);
    const double facet_area = area(physical);
    const int depth_exponent = 2 * static_cast<int>(subdivision_depth);
    const double patch_area = std::scalbn(facet_area, -depth_exponent);
    if (patch_area <= 0.0 || std::scalbn(patch_area, depth_exponent) != facet_area)
      throw std::overflow_error("subdivided lamina patch area cannot preserve facet area");
    const auto primitive = static_cast<std::uint32_t>(primitives.size());
    primitives.push_back(normalize_primitive(triangle, physical.normal, facet.leaf_id, frame));
    auto emit = [&](Vec centroid, std::uint32_t path) {
      patches.push_back({facet.leaf_id, ++patch, facet.facet_id, path, patch_area});
      samples.push_back({centroid, primitive, facet.par_absorptance});
    };
    sample(primitives.back().triangle, subdivision_depth, 0, emit);
  }
  for (std::size_t i = 0; i < opaque.size(); ++i) {
    const auto& facet = opaque[i];
    if (i > 0 && facet.blocker_id == opaque[i - 1].blocker_id)
      throw std::invalid_argument("light blocker IDs must be unique");
    const Triangle triangle{facet.a_m, facet.b_m, facet.c_m};
    const auto physical = local_triangle(triangle);
    area(physical);
    primitives.push_back(normalize_primitive(triangle, physical.normal, 0, frame));
  }
  for (std::size_t i = 0; i < primitives.size(); ++i)
    for (std::size_t j = 0; j < i; ++j)
      if (overlap(primitives[i], primitives[j], frame.resolution_scaled))
        throw std::invalid_argument("light scene has duplicate or overlapping coplanar facets");

  return Scene(std::make_shared<const detail::SceneData>(std::move(primitives), std::move(patches),
                                                         std::move(samples), std::move(leaves),
                                                         frame.resolution_m, frame.resolution_scaled));
}

std::vector<std::vector<AbsorbedPatch>> resolve_day(const Scene& scene,
                                                    std::span<const std::uint32_t> active_leaf_ids,
                                                    std::span<const std::vector<Beam>> interval_beams) {
  if (!scene.data_) throw std::invalid_argument("empty light scene handle");
  const auto& data = *scene.data_;
  std::set<std::uint32_t> active;
  for (const auto id : active_leaf_ids)
    if (!data.leaves.contains(id) || !active.insert(id).second)
      throw std::invalid_argument("unknown or duplicate active leaf in optical scene");
  std::vector<std::size_t> receivers;
  for (std::size_t i = 0; i < data.patches.size(); ++i)
    if (active.contains(data.patches[i].leaf_id)) receivers.push_back(i);
  std::size_t work = 0;
  for (const auto& beams : interval_beams) {
    const auto count = std::max<std::size_t>(1, beams.size());
    if (count > max_rays || std::max<std::size_t>(1, receivers.size()) > (max_rays - work) / count)
      throw std::invalid_argument("light day exceeds the bound for resolved rows and beam queries");
    work += count * std::max<std::size_t>(1, receivers.size());
  }
  std::vector<std::vector<AbsorbedPatch>> results;
  results.reserve(interval_beams.size());
  for (const auto& interval : interval_beams) {
    std::vector<Beam> beams;
    beams.reserve(interval.size());
    for (const auto& beam : interval) beams.push_back(normalized_beam(beam));
    auto& rows = results.emplace_back();
    rows.reserve(receivers.size());
    for (const auto i : receivers) {
      const auto& patch = data.patches[i];
      const auto& receiver = data.samples[i];
      const auto& normal = data.primitives[receiver.primitive].normal;
      FluxSum irradiance;
      if (receiver.absorptance > 0.0)
        for (const auto& beam : beams) {
          const double incidence = std::min(1.0, std::abs(dot(normal, beam.toward_light)));
          if (incidence > 0.0 && beam.normal_par_umol_photons_m2_s > 0.0 &&
              !shadowed(data, receiver, beam.toward_light, active))
            irradiance.add(beam.normal_par_umol_photons_m2_s, incidence, receiver.absorptance);
        }
      rows.push_back({patch.leaf_id, patch.patch_id, irradiance.value()});
    }
  }
  return results;
}

} // namespace cropsim::sim::w4_light_geometry_v1
