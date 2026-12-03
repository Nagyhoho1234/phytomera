#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <vector>

#include "cropsim/sim/simulation.hpp"

namespace cropsim::sim::w4_light_geometry_v1::detail {

using Triangle = std::array<Vec, 3>;

inline Vec sub(Vec a, Vec b) {
  return {a.x - b.x, a.y - b.y, a.z - b.z};
}
inline Vec plus(Vec a, Vec b) {
  return {a.x + b.x, a.y + b.y, a.z + b.z};
}
inline Vec mul(Vec a, double s) {
  return {a.x * s, a.y * s, a.z * s};
}
inline double dot(Vec a, Vec b) {
  return a.x * b.x + a.y * b.y + a.z * b.z;
}
inline Vec cross(Vec a, Vec b) {
  return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}

struct Bounds {
  Vec low{1e300, 1e300, 1e300}, high{-1e300, -1e300, -1e300};

  void extend(Vec p) {
    low = {std::min(low.x, p.x), std::min(low.y, p.y), std::min(low.z, p.z)};
    high = {std::max(high.x, p.x), std::max(high.y, p.y), std::max(high.z, p.z)};
  }

  bool hit(Vec o, Vec d, double maximum, double parallel_floor, double padding) const {
    double lower = 0, upper = maximum;
    const double origins[]{o.x, o.y, o.z}, dirs[]{d.x, d.y, d.z},
        lo[]{low.x - padding, low.y - padding, low.z - padding},
        hi[]{high.x + padding, high.y + padding, high.z + padding};
    for (int k = 0; k < 3; ++k) {
      if (dirs[k] == 0.0 || std::abs(dirs[k]) < parallel_floor) {
        if (origins[k] < lo[k] || origins[k] > hi[k]) return false;
      } else {
        double a = (lo[k] - origins[k]) / dirs[k], b = (hi[k] - origins[k]) / dirs[k];
        if (a > b) std::swap(a, b);
        lower = std::max(lower, a);
        upper = std::min(upper, b);
        if (lower > upper) return false;
      }
    }
    return upper >= 0;
  }
};

inline double intersection_distance(const Triangle& triangle, Vec origin, Vec direction,
                                    double determinant_floor, double edge_slack) {
  const Vec e1 = sub(triangle[1], triangle[0]), e2 = sub(triangle[2], triangle[0]), h = cross(direction, e2);
  const double det = dot(e1, h);
  if (det == 0.0 || std::abs(det) < determinant_floor) return 0.0;
  const double inv = 1.0 / det;
  const Vec offset = sub(origin, triangle[0]);
  const double u = inv * dot(offset, h);
  if (u < -edge_slack || u > 1.0 + edge_slack) return 0.0;
  const Vec q = cross(offset, e1);
  const double v = inv * dot(direction, q);
  if (v < -edge_slack || u + v > 1.0 + edge_slack) return 0.0;
  return inv * dot(e2, q);
}

// This index owns only primitive bounds and order. The scanner and optics use
// their own triangle storage, intersection scales, range and blocking policy.
class TriangleIndex {
  struct Node {
    Bounds bounds;
    std::uint32_t first = 0, count = 0, left = 0, right = 0;
  };
  std::vector<Node> nodes_;
  std::vector<std::uint32_t> order_;

  std::uint32_t build(std::uint32_t first, std::uint32_t count, const std::vector<Bounds>& bounds,
                      const std::vector<Vec>& centers) {
    const auto index = static_cast<std::uint32_t>(nodes_.size());
    nodes_.push_back({});
    Node node;
    node.first = first;
    node.count = count;
    Bounds center_bounds;
    for (std::uint32_t i = first; i < first + count; ++i) {
      const auto primitive = order_[i];
      node.bounds.extend(bounds[primitive].low);
      node.bounds.extend(bounds[primitive].high);
      center_bounds.extend(centers[primitive]);
    }
    if (count > 8) {
      const Vec extent = sub(center_bounds.high, center_bounds.low);
      const int axis = extent.x >= extent.y && extent.x >= extent.z ? 0 : extent.y >= extent.z ? 1 : 2;
      const auto coordinate = [&](std::uint32_t p) {
        const auto c = centers[p];
        return axis == 0 ? c.x : axis == 1 ? c.y : c.z;
      };
      std::stable_sort(order_.begin() + first, order_.begin() + first + count, [&](auto a, auto b) {
        const double x = coordinate(a), y = coordinate(b);
        return x == y ? a < b : x < y;
      });
      const auto mid = count / 2;
      node.left = build(first, mid, bounds, centers);
      node.right = build(first + mid, count - mid, bounds, centers);
      node.count = 0;
    }
    nodes_[index] = node;
    return index;
  }

 public:
  template <class TriangleAt> TriangleIndex(std::size_t count, TriangleAt triangle_at) {
    if (count > std::numeric_limits<std::uint32_t>::max()) throw std::length_error("too many triangles");
    std::vector<Bounds> bounds;
    std::vector<Vec> centers;
    order_.reserve(count);
    bounds.reserve(count);
    centers.reserve(count);
    for (std::size_t i = 0; i < count; ++i) {
      Bounds b;
      for (const Vec position : triangle_at(i)) b.extend(position);
      bounds.push_back(b);
      centers.push_back(mul(plus(b.low, b.high), .5));
      order_.push_back(static_cast<std::uint32_t>(i));
    }
    if (count) build(0, static_cast<std::uint32_t>(count), bounds, centers);
  }

  template <class Visitor>
  void visit(Vec origin, Vec direction, const double& maximum, double parallel_floor, double padding,
             Visitor visitor) const {
    if (nodes_.empty()) return;
    std::array<std::uint32_t, 128> stack{};
    std::size_t size = 1;
    while (size) {
      const auto& node = nodes_[stack[--size]];
      if (!node.bounds.hit(origin, direction, maximum, parallel_floor, padding)) continue;
      if (!node.count) {
        stack[size++] = node.right;
        stack[size++] = node.left;
      } else {
        for (std::uint32_t n = 0; n < node.count; ++n)
          if (visitor(order_[node.first + n])) return;
      }
    }
  }
};

} // namespace cropsim::sim::w4_light_geometry_v1::detail
