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

using Expansion = std::vector<double>;
using ExpandedVec = std::array<Expansion, 3>;

struct Primitive {
  Triangle triangle;
  ExpandedVec perpendicular;
  Vec cross_estimate;
  Vec normal;
  double cross_length;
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
using detail::ExpandedVec;
using detail::Expansion;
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

std::pair<double, double> two_sum(double a, double b) {
  const double rounded = a + b;
  const double virtual_b = rounded - a;
  const double error = (a - (rounded - virtual_b)) + (b - virtual_b);
  return {rounded, error};
}

// Keep nonoverlapping terms in increasing magnitude. This preserves a decision
// at exact zero and on its adjacent representable inputs after cancellation.
void add_term(Expansion& terms, double value) {
  if (value == 0.0) return;
  std::size_t written = 0;
  for (const double tail : terms) {
    const auto [sum, error] = two_sum(value, tail);
    if (error != 0.0) terms[written++] = error;
    value = sum;
  }
  terms.resize(written);
  if (value != 0.0) terms.push_back(value);
}

void add_product(Expansion& terms, double a, double b) {
  if (a == 0.0 || b == 0.0) return;
  const double product = a * b;
  if (product == 0.0 || !std::isfinite(product))
    throw std::overflow_error("optical predicate product exceeds binary64 range");
  add_term(terms, std::fma(a, b, -product));
  add_term(terms, product);
}

double estimate(const Expansion& terms) {
  double total = 0.0;
  for (const double value : terms) total += value;
  return total;
}

ExpandedVec edge(Vec point, Vec origin, int exponent) {
  const auto coordinate = [exponent](double a, double b) {
    const auto [high, low] = two_sum(a, -b);
    Expansion pair;
    for (const double term : {low, high}) {
      if (term == 0.0) continue;
      const double scaled = std::scalbn(term, -exponent);
      if (!std::isfinite(scaled) || std::scalbn(scaled, exponent) != term)
        throw std::overflow_error("optical edge components cannot be represented on their local scale");
      pair.push_back(scaled);
    }
    return pair;
  };
  return {coordinate(point.x, origin.x), coordinate(point.y, origin.y), coordinate(point.z, origin.z)};
}

ExpandedVec exact_cross(const ExpandedVec& a, const ExpandedVec& b) {
  ExpandedVec cross;
  for (std::size_t axis = 0; axis < 3; ++axis) {
    const auto u = (axis + 1) % 3, v = (axis + 2) % 3;
    for (const double left : a[u])
      for (const double right : b[v]) add_product(cross[axis], left, right);
    for (const double left : a[v])
      for (const double right : b[u]) add_product(cross[axis], -left, right);
  }
  return cross;
}

double normal_projection(const Primitive& primitive, Vec direction) {
  const auto n = primitive.cross_estimate;
  const double approximate = n.x * direction.x + n.y * direction.y + n.z * direction.z;
  const double magnitude =
      std::abs(n.x * direction.x) + std::abs(n.y * direction.y) + std::abs(n.z * direction.z);
  double numerator = approximate;
  // Bound cancellation in the quick path so a few ulps of term error
  // cannot exceed the relative accuracy required of a nonzero projection.
  constexpr double minimum_stable_ratio = 1.0 / 256.0;
  if (std::abs(approximate) <= minimum_stable_ratio * magnitude) {
    const std::array components{direction.x, direction.y, direction.z};
    Expansion exact;
    for (std::size_t axis = 0; axis < components.size(); ++axis)
      for (const double term : primitive.perpendicular[axis]) add_product(exact, term, components[axis]);
    numerator = estimate(exact);
  }
  const double result = numerator / primitive.cross_length;
  if (numerator != 0.0 && result == 0.0)
    throw std::overflow_error("nonzero optical projection is not representable");
  return result;
}

struct LocalTriangle {
  ExpandedVec perpendicular;
  Vec cross_estimate;
  Vec normal;
  int edge_exponent;
  double cross_length;
};

LocalTriangle local_triangle(const Triangle& triangle) {
  const Vec e1 = sub(triangle[1], triangle[0]);
  const Vec e2 = sub(triangle[2], triangle[0]);
  const double scale = std::max(max_abs(e1), max_abs(e2));
  if (!std::isfinite(scale)) throw std::overflow_error("light facet has nonrepresentable edges");
  if (scale == 0.0) throw std::invalid_argument("light facet has zero area");
  int exponent;
  std::frexp(scale, &exponent);
  auto perpendicular =
      exact_cross(edge(triangle[1], triangle[0], exponent), edge(triangle[2], triangle[0], exponent));
  const Vec normal_vector{estimate(perpendicular[0]), estimate(perpendicular[1]), estimate(perpendicular[2])};
  const double cross_length = length(normal_vector);
  if (cross_length == 0.0) throw std::invalid_argument("light facet has zero area");
  return {std::move(perpendicular), normal_vector, divide(normal_vector, cross_length), exponent,
          cross_length};
}

double area(const LocalTriangle& triangle) {
  const double value = std::scalbn(triangle.cross_length, 2 * triangle.edge_exponent - 1);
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

Primitive normalize_primitive(const Triangle& physical, LocalTriangle geometry, std::uint32_t leaf,
                              const Frame& frame) {
  const Triangle normalized{frame.position(physical[0]), frame.position(physical[1]),
                            frame.position(physical[2])};
  local_triangle(normalized);
  Bounds bounds;
  for (const auto vertex : normalized) bounds.extend(vertex);
  return {normalized,
          std::move(geometry.perpendicular),
          geometry.cross_estimate,
          geometry.normal,
          geometry.cross_length,
          leaf,
          bounds};
}

bool bounds_touch(const Bounds& a, const Bounds& b, double resolution) {
  return a.high.x + resolution >= b.low.x && b.high.x + resolution >= a.low.x &&
         a.high.y + resolution >= b.low.y && b.high.y + resolution >= a.low.y &&
         a.high.z + resolution >= b.low.z && b.high.z + resolution >= a.low.z;
}

bool on_plane(const Primitive& plane, const Triangle& points, double resolution) {
  for (const auto point : points)
    if (std::abs(normal_projection(plane, sub(point, plane.triangle[0]))) > resolution) return false;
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

int projection_axis(Vec n) {
  return std::abs(n.x) == max_abs(n) ? 0 : std::abs(n.y) == max_abs(n) ? 1 : 2;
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
  const int axis = projection_axis(a.normal);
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

struct NormalizedBeam {
  Vec scaled_direction;
  Vec direction;
  double scaled_length;
  double irradiance;
};

NormalizedBeam normalized_beam(const Beam& beam) {
  if (!finite(beam.toward_light) || max_abs(beam.toward_light) == 0.0)
    throw std::invalid_argument("beam direction must be finite and nonzero");
  if (!std::isfinite(beam.normal_par_umol_photons_m2_s) || beam.normal_par_umol_photons_m2_s < 0.0)
    throw std::invalid_argument("beam normal PAR must be finite and nonnegative");
  int exponent;
  std::frexp(max_abs(beam.toward_light), &exponent);
  const auto scale = [exponent](double component) {
    const double scaled = std::scalbn(component, -exponent);
    if (std::scalbn(scaled, exponent) != component)
      throw std::overflow_error("beam direction loses a nonzero component at normalized scale");
    return scaled;
  };
  const Vec scaled{scale(beam.toward_light.x), scale(beam.toward_light.y), scale(beam.toward_light.z)};
  const double scaled_length = length(scaled);
  const auto direction = divide(scaled, scaled_length);
  if ((scaled.x != 0.0 && direction.x == 0.0) || (scaled.y != 0.0 && direction.y == 0.0) ||
      (scaled.z != 0.0 && direction.z == 0.0))
    throw std::overflow_error("beam direction loses a nonzero component at unit length");
  return {scaled, direction, scaled_length, beam.normal_par_umol_photons_m2_s};
}

double signed_incidence(const Primitive& primitive, const NormalizedBeam& beam) {
  const double projected = normal_projection(primitive, beam.scaled_direction);
  const double incidence = projected / beam.scaled_length;
  if (projected != 0.0 && incidence == 0.0)
    throw std::overflow_error("nonzero beam incidence is not representable");
  return incidence;
}

bool contains_hit(const Primitive& primitive, Vec hit, double resolution) {
  const int axis = projection_axis(primitive.normal);
  const auto point = project(hit, axis);
  const auto& triangle = primitive.triangle;
  for (std::size_t i = 0; i < triangle.size(); ++i) {
    const auto start = project(triangle[i], axis);
    const auto end = project(triangle[(i + 1) % 3], axis);
    const auto interior = project(triangle[(i + 2) % 3], axis);
    const double dx = end.x - start.x, dy = end.y - start.y;
    const auto side = [&](Point2 p) { return compensated_difference(dx, p.y - start.y, dy, p.x - start.x); };
    // Measure slack in scene length rather than barycentric coordinates.
    // Subdivision and slender blockers then use the same edge resolution.
    if (std::copysign(1.0, side(interior)) * side(point) < -resolution * std::hypot(dx, dy)) return false;
  }
  return true;
}

bool shadowed(const detail::SceneData& scene, const detail::Sample& receiver, const NormalizedBeam& beam,
              const std::set<std::uint32_t>& active) {
  bool blocked = false;
  // All points are within an axis-aligned unit cube after the binary rescale.
  constexpr double maximum = 2.0;
  scene.index.visit(
      receiver.centroid, beam.direction, maximum, 0.0, scene.resolution_scaled, [&](std::uint32_t id) {
        if (id == receiver.primitive) return false;
        const auto& primitive = scene.primitives[id];
        if (primitive.leaf_id != 0 && !active.contains(primitive.leaf_id)) return false;
        const double incidence = signed_incidence(primitive, beam);
        if (incidence == 0.0) return false;
        const double height = normal_projection(primitive, sub(primitive.triangle[0], receiver.centroid));
        if (std::abs(height) > maximum * std::abs(incidence)) return false;
        const double distance = height / incidence;
        if (distance <= scene.resolution_scaled) return false;
        const auto d = beam.direction;
        const auto o = receiver.centroid;
        const Vec hit{std::fma(distance, d.x, o.x), std::fma(distance, d.y, o.y),
                      std::fma(distance, d.z, o.z)};
        blocked = contains_hit(primitive, hit, scene.resolution_scaled);
        return blocked;
      });
  return blocked;
}

struct FluxSum {
  double sum{};
  double adjustment{};
  int exponent{};

  void add(double beam, double incidence, double absorptance) {
    int a, b, c;
    const double beam_fraction = std::frexp(beam, &a);
    const double incidence_fraction = std::frexp(incidence, &b);
    const double absorptance_fraction = std::frexp(absorptance, &c);
    const double fraction = beam_fraction * incidence_fraction * absorptance_fraction;
    const int term_exponent = a + b + c;
    if (sum == 0.0 || term_exponent > exponent) {
      sum = std::scalbn(sum, exponent - term_exponent);
      adjustment = std::scalbn(adjustment, exponent - term_exponent);
      exponent = term_exponent;
    }
    // Rescale the correction with the sum when a larger beam changes the exponent.
    const double term = std::scalbn(fraction, term_exponent - exponent);
    const double next = sum + term;
    adjustment += sum >= term ? (sum - next) + term : (term - next) + sum;
    sum = next;
  }

  double value() const {
    if (sum == 0.0) return 0.0;
    const double result = std::scalbn(sum + adjustment, exponent);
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
    auto physical = local_triangle(triangle);
    const double facet_area = area(physical);
    const int depth_exponent = 2 * static_cast<int>(subdivision_depth);
    const double patch_area = std::scalbn(facet_area, -depth_exponent);
    if (patch_area <= 0.0 || std::scalbn(patch_area, depth_exponent) != facet_area)
      throw std::overflow_error("subdivided lamina patch area cannot preserve facet area");
    const auto primitive = static_cast<std::uint32_t>(primitives.size());
    primitives.push_back(normalize_primitive(triangle, std::move(physical), facet.leaf_id, frame));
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
    auto physical = local_triangle(triangle);
    area(physical);
    primitives.push_back(normalize_primitive(triangle, std::move(physical), 0, frame));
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
    std::vector<NormalizedBeam> beams;
    beams.reserve(interval.size());
    for (const auto& beam : interval) beams.push_back(normalized_beam(beam));
    auto& rows = results.emplace_back();
    rows.reserve(receivers.size());
    auto last_primitive = std::numeric_limits<std::uint32_t>::max();
    std::vector<double> incidence;
    incidence.reserve(beams.size());
    for (const auto i : receivers) {
      const auto& patch = data.patches[i];
      const auto& receiver = data.samples[i];
      FluxSum irradiance;
      if (receiver.absorptance > 0.0) {
        if (last_primitive != receiver.primitive) {
          incidence.clear();
          const auto& primitive = data.primitives[receiver.primitive];
          for (const auto& beam : beams)
            incidence.push_back(
                beam.irradiance > 0.0 ? std::min(1.0, std::abs(signed_incidence(primitive, beam))) : 0.0);
          last_primitive = receiver.primitive;
        }
        for (std::size_t b = 0; b < beams.size(); ++b)
          if (incidence[b] > 0.0 && !shadowed(data, receiver, beams[b], active))
            irradiance.add(beams[b].irradiance, incidence[b], receiver.absorptance);
      }
      rows.push_back({patch.leaf_id, patch.patch_id, irradiance.value()});
    }
  }
  return results;
}

} // namespace cropsim::sim::w4_light_geometry_v1
