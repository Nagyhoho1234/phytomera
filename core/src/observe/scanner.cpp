#include <algorithm>
#include <cmath>
#include <limits>
#include <map>
#include <numbers>
#include <unordered_map>

#include "cropsim/observe/scanner.hpp"
#include "sim/w4_light_geometry_detail.hpp"

namespace cropsim::observe {
namespace {
using sim::Vec;
namespace visibility = sim::w4_light_geometry_v1::detail;
using visibility::cross;
using visibility::dot;
using visibility::mul;
using visibility::plus;
using visibility::sub;
constexpr double pi = std::numbers::pi;

Vec norm(Vec a) {
  const double l = std::sqrt(dot(a, a));
  return l > 1e-14 ? mul(a, 1 / l) : Vec{0, 0, 1};
}
double len(Vec a) {
  return std::sqrt(dot(a, a));
}
double unit(uint64_t seed, uint64_t stream, uint64_t counter) {
  return sim::uniform(seed, stream, counter);
}
double gauss(uint64_t seed, uint64_t counter) {
  const double u = std::max(unit(seed, 101, counter), 1e-300), v = unit(seed, 102, counter);
  return std::sqrt(-2 * std::log(u)) * std::cos(2 * pi * v);
}
double smoothstep(double a, double b, double x) {
  if (b <= a) return x >= b ? 1.0 : 0.0;
  const double t = std::clamp((x - a) / (b - a), 0.0, 1.0);
  return t * t * (3 - 2 * t);
}

struct Hit {
  double t = 0;
  uint32_t organ = 0;
  uint16_t cls = 0;
  Vec normal;
  bool ok = false;
};

class Bvh {
  const sim::Mesh& mesh_;
  visibility::TriangleIndex index_;
  static visibility::Triangle triangle(const sim::Mesh& m, std::size_t p) {
    auto at = [&](uint32_t i) {
      const auto& v = m.vertices.at(i);
      return Vec{v.x, v.y, v.z};
    };
    return {at(m.indices[3 * p]), at(m.indices[3 * p + 1]), at(m.indices[3 * p + 2])};
  }

  std::vector<uint16_t> part_;  // per-triangle part class (0 = organ class); empty when part labels are off

 public:
  explicit Bvh(const sim::Mesh& mesh, std::vector<uint16_t> part = {})
      : mesh_(mesh), index_(mesh.indices.size() / 3, [&](std::size_t i) { return triangle(mesh, i); }),
        part_(std::move(part)) {}
  Hit cast(Vec origin, Vec dir, double maximum) const {
    Hit best;
    double nearest = maximum;
    uint32_t best_id = std::numeric_limits<uint32_t>::max();
    dir = norm(dir);
    index_.visit(origin, dir, nearest, 1e-15, 0.0, [&](std::uint32_t primitive) {
      const auto tri = triangle(mesh_, primitive);
      const double t = visibility::intersection_distance(tri, origin, dir, 1e-12, 0.0);
      if (t > 1e-7 && (t < nearest - 1e-12 || (std::abs(t - nearest) <= 1e-12 && primitive < best_id))) {
        nearest = t;
        best_id = primitive;
      }
      return false;
    });
    if (best_id == std::numeric_limits<uint32_t>::max()) return best;
    best.ok = true;
    best.t = nearest;
    best.organ = mesh_.vertices.at(mesh_.indices[3 * best_id]).organ_id;
    const auto found = mesh_.organ_classes.find(best.organ);
    best.cls = found == mesh_.organ_classes.end() ? 0 : found->second;
    if (!part_.empty() && part_[best_id] != 0) best.cls = part_[best_id];  // petiole / rachis keep the leaf organ id
    const auto tri = triangle(mesh_, best_id);
    best.normal = norm(cross(sub(tri[1], tri[0]), sub(tri[2], tri[0])));
    return best;
  }
};

struct Params {
  const Json& j;
  double num(const char* k) const { return j.at(k).get<double>(); }
  int integer(const char* k) const { return j.at(k).get<int>(); }
  bool flag(const char* k) const { return j.at(k).get<bool>(); }
};

struct Rigid {
  double r[9]{1, 0, 0, 0, 1, 0, 0, 0, 1};
  Vec t;
  Vec apply(Vec p) const {
    return {r[0] * p.x + r[1] * p.y + r[2] * p.z + t.x, r[3] * p.x + r[4] * p.y + r[5] * p.z + t.y,
            r[6] * p.x + r[7] * p.y + r[8] * p.z + t.z};
  }
};
Rigid rotation_about(Vec axis, double angle, Vec pivot, Vec translation) {
  axis = norm(axis);
  const double c = std::cos(angle), s = std::sin(angle), C = 1 - c;
  Rigid m;
  const double x = axis.x, y = axis.y, z = axis.z;
  const double r[9]{c + x * x * C, x * y * C - z * s, x * z * C + y * s,
                    y * x * C + z * s, c + y * y * C, y * z * C - x * s,
                    z * x * C - y * s, z * y * C + x * s, c + z * z * C};
  std::copy(r, r + 9, m.r);
  const Vec rp = {r[0] * pivot.x + r[1] * pivot.y + r[2] * pivot.z, r[3] * pivot.x + r[4] * pivot.y + r[5] * pivot.z,
                  r[6] * pivot.x + r[7] * pivot.y + r[8] * pivot.z};
  m.t = plus(sub(pivot, rp), translation);
  return m;
}
double rotation_angle(const Rigid& m) {
  return std::acos(std::clamp((m.r[0] + m.r[4] + m.r[8] - 1) / 2, -1.0, 1.0));
}

// Horn (1987) closed-form absolute orientation: rigid transform moving `from` onto `to`.
bool solve_rigid(const std::vector<Vec>& from, const std::vector<Vec>& to, Rigid& out) {
  const size_t n = from.size();
  if (n < 6) return false;
  Vec cf, ct;
  for (size_t i = 0; i < n; ++i) {
    cf = plus(cf, from[i]);
    ct = plus(ct, to[i]);
  }
  cf = mul(cf, 1.0 / static_cast<double>(n));
  ct = mul(ct, 1.0 / static_cast<double>(n));
  double S[3][3]{};
  for (size_t i = 0; i < n; ++i) {
    const Vec a = sub(from[i], cf), b = sub(to[i], ct);
    const double av[3]{a.x, a.y, a.z}, bv[3]{b.x, b.y, b.z};
    for (int p = 0; p < 3; ++p)
      for (int q = 0; q < 3; ++q) S[p][q] += av[p] * bv[q];
  }
  double N[4][4]{{S[0][0] + S[1][1] + S[2][2], S[1][2] - S[2][1], S[2][0] - S[0][2], S[0][1] - S[1][0]},
                 {S[1][2] - S[2][1], S[0][0] - S[1][1] - S[2][2], S[0][1] + S[1][0], S[2][0] + S[0][2]},
                 {S[2][0] - S[0][2], S[0][1] + S[1][0], -S[0][0] + S[1][1] - S[2][2], S[1][2] + S[2][1]},
                 {S[0][1] - S[1][0], S[2][0] + S[0][2], S[1][2] + S[2][1], -S[0][0] - S[1][1] + S[2][2]}};
  // Jacobi eigen-decomposition of the symmetric 4x4 matrix.
  double V[4][4]{{1, 0, 0, 0}, {0, 1, 0, 0}, {0, 0, 1, 0}, {0, 0, 0, 1}};
  for (int sweep = 0; sweep < 60; ++sweep) {
    double off = 0;
    for (int p = 0; p < 4; ++p)
      for (int q = p + 1; q < 4; ++q) off += N[p][q] * N[p][q];
    if (off < 1e-30) break;
    for (int p = 0; p < 4; ++p)
      for (int q = p + 1; q < 4; ++q) {
        if (std::abs(N[p][q]) < 1e-300) continue;
        const double theta = (N[q][q] - N[p][p]) / (2 * N[p][q]);
        const double t = (theta >= 0 ? 1.0 : -1.0) / (std::abs(theta) + std::sqrt(theta * theta + 1));
        const double c = 1 / std::sqrt(t * t + 1), s = t * c;
        for (int k = 0; k < 4; ++k) {
          const double a = N[k][p], b = N[k][q];
          N[k][p] = c * a - s * b;
          N[k][q] = s * a + c * b;
        }
        for (int k = 0; k < 4; ++k) {
          const double a = N[p][k], b = N[q][k];
          N[p][k] = c * a - s * b;
          N[q][k] = s * a + c * b;
        }
        for (int k = 0; k < 4; ++k) {
          const double a = V[k][p], b = V[k][q];
          V[k][p] = c * a - s * b;
          V[k][q] = s * a + c * b;
        }
      }
  }
  int best = 0;
  for (int k = 1; k < 4; ++k)
    if (N[k][k] > N[best][best]) best = k;
  const double q0 = V[0][best], qx = V[1][best], qy = V[2][best], qz = V[3][best];
  const double r[9]{q0 * q0 + qx * qx - qy * qy - qz * qz, 2 * (qx * qy - q0 * qz), 2 * (qx * qz + q0 * qy),
                    2 * (qy * qx + q0 * qz), q0 * q0 - qx * qx + qy * qy - qz * qz, 2 * (qy * qz - q0 * qx),
                    2 * (qz * qx - q0 * qy), 2 * (qz * qy + q0 * qx), q0 * q0 - qx * qx - qy * qy + qz * qz};
  std::copy(r, r + 9, out.r);
  const Vec rc = {r[0] * cf.x + r[1] * cf.y + r[2] * cf.z, r[3] * cf.x + r[4] * cf.y + r[5] * cf.z,
                  r[6] * cf.x + r[7] * cf.y + r[8] * cf.z};
  out.t = sub(ct, rc);
  return true;
}

class Grid {
  double cell_;
  std::unordered_map<int64_t, std::vector<uint32_t>> cells_;
  const std::vector<Vec>* pts_ = nullptr;
  static int64_t key(int64_t x, int64_t y, int64_t z) { return (x & 0x1fffff) | (y & 0x1fffff) << 21 | (z & 0x1fffff) << 42; }
  int64_t cell_of(double v) const { return static_cast<int64_t>(std::floor(v / cell_)); }

 public:
  Grid(const std::vector<Vec>& pts, double cell) : cell_(cell), pts_(&pts) {
    for (uint32_t i = 0; i < pts.size(); ++i)
      cells_[key(cell_of(pts[i].x), cell_of(pts[i].y), cell_of(pts[i].z))].push_back(i);
  }
  // Nearest neighbour within one cell size; returns index or -1.
  int64_t nearest(Vec p, double& dist) const {
    const int64_t cx = cell_of(p.x), cy = cell_of(p.y), cz = cell_of(p.z);
    int64_t best = -1;
    double bd = cell_ * cell_;
    for (int64_t dx = -1; dx <= 1; ++dx)
      for (int64_t dy = -1; dy <= 1; ++dy)
        for (int64_t dz = -1; dz <= 1; ++dz) {
          const auto it = cells_.find(key(cx + dx, cy + dy, cz + dz));
          if (it == cells_.end()) continue;
          for (uint32_t i : it->second) {
            const Vec d = sub((*pts_)[i], p);
            const double dd = dot(d, d);
            if (dd < bd || (dd == bd && best >= 0 && static_cast<int64_t>(i) < best)) {
              bd = dd;
              best = i;
            }
          }
        }
    dist = std::sqrt(bd);
    return best;
  }
};

struct View {
  size_t begin = 0, end = 0;
};

// Scene objects added around the plant (A5.3, D5). Reserved organ ids sit above any plant organ id; their classes are
// 18 (support pole) and 19 (pot rim), registered in Mesh::organ_classes so every consumer reads them as ordinary organs.
constexpr uint32_t pot_rim_id = 4000000001u, pole_id = 4000000002u;
constexpr uint16_t pot_rim_class = 19, pole_class = 18;

void scene_vertex(sim::Mesh& m, double x, double y, double z, double nx, double ny, double nz, uint32_t color, uint32_t id) {
  m.vertices.push_back({static_cast<float>(x), static_cast<float>(y), static_cast<float>(z), static_cast<float>(nx),
                        static_cast<float>(ny), static_cast<float>(nz), color, id});
}
// Thin open cylinder wall from z0 to z1 plus a flat annulus on top (pot rim); two-sided through the ray test.
void add_pot_rim(sim::Mesh& m, double cx, double cy, double z0, double radius, double wall_h, double rim_w) {
  constexpr int seg = 64;
  const uint32_t color = 0xff5a6f8c;
  const auto base = static_cast<uint32_t>(m.vertices.size());
  for (int i = 0; i < seg; ++i) {
    const double a = 2 * pi * i / seg, c = std::cos(a), s = std::sin(a);
    scene_vertex(m, cx + radius * c, cy + radius * s, z0, c, s, 0, color, pot_rim_id);                       // 4 i + 0 wall bottom
    scene_vertex(m, cx + radius * c, cy + radius * s, z0 + wall_h, c, s, 0, color, pot_rim_id);              // 4 i + 1 wall top
    scene_vertex(m, cx + (radius + rim_w) * c, cy + (radius + rim_w) * s, z0 + wall_h, 0, 0, 1, color, pot_rim_id);  // 4 i + 2
    scene_vertex(m, cx + (radius + rim_w) * c, cy + (radius + rim_w) * s, z0, c, s, 0, color, pot_rim_id);   // 4 i + 3
  }
  for (int i = 0; i < seg; ++i) {
    const uint32_t a = base + 4 * static_cast<uint32_t>(i), b = base + 4 * static_cast<uint32_t>((i + 1) % seg);
    m.indices.insert(m.indices.end(), {a, a + 1, b + 1, a, b + 1, b});          // inner wall
    m.indices.insert(m.indices.end(), {a + 1, a + 2, b + 2, a + 1, b + 2, b + 1});  // top annulus
    m.indices.insert(m.indices.end(), {a + 2, a + 3, b + 3, a + 2, b + 3, b + 2});  // outer wall
  }
  m.organ_classes[pot_rim_id] = pot_rim_class;
}
// Vertical round stake.
void add_pole(sim::Mesh& m, double x, double y, double z0, double height, double radius) {
  constexpr int seg = 12;
  const uint32_t color = 0xff3c8f4a;
  const auto base = static_cast<uint32_t>(m.vertices.size());
  for (int i = 0; i < seg; ++i) {
    const double a = 2 * pi * i / seg, c = std::cos(a), s = std::sin(a);
    scene_vertex(m, x + radius * c, y + radius * s, z0, c, s, 0, color, pole_id);
    scene_vertex(m, x + radius * c, y + radius * s, z0 + height, c, s, 0, color, pole_id);
  }
  for (int i = 0; i < seg; ++i) {
    const uint32_t a = base + 2 * static_cast<uint32_t>(i), b = base + 2 * static_cast<uint32_t>((i + 1) % seg);
    m.indices.insert(m.indices.end(), {a, b, a + 1, b, b + 1, a + 1});
  }
  scene_vertex(m, x, y, z0 + height, 0, 0, 1, color, pole_id);
  const auto cap = static_cast<uint32_t>(m.vertices.size() - 1);
  for (int i = 0; i < seg; ++i)
    m.indices.insert(m.indices.end(), {cap, base + 2 * static_cast<uint32_t>(i) + 1, base + 2 * static_cast<uint32_t>((i + 1) % seg) + 1});
  m.organ_classes[pole_id] = pole_class;
}

void add_soil_disc(sim::Mesh& m, double z, double cx, double cy, double radius);

struct SceneSpec {
  bool ground = true;
  double z = 0, cx = 0, cy = 0, ground_r = 0;
  bool rim = false;
  double rim_radius = 0, rim_wall = 0, rim_width = 0;
  bool pole = false;
  double pole_x = 0, pole_y = 0, pole_h = 0, pole_r = 0;
};
struct Scene {
  sim::Mesh mesh;
  std::vector<uint16_t> part;  // per-triangle part class; empty when part labels are off
};

// Mesh copy with an opaque soil disc (organ id 0, class 0), optional pot rim and support pole.
Scene build_scene(const sim::Mesh& mesh, const SceneSpec& spec, bool part_labels) {
  Scene scene;
  sim::Mesh& m = scene.mesh;
  m = mesh;
  m.part_spans.clear();
  std::vector<uint16_t> source_part;
  if (part_labels) {
    source_part.assign(mesh.indices.size() / 3, 0);
    for (const auto& span : mesh.part_spans)
      for (uint32_t t = span.first_triangle; t < span.first_triangle + span.triangle_count && t < source_part.size(); ++t)
        source_part[t] = span.part;
  }
  const double z = spec.z;
  if (spec.ground) {
    // Triangles entirely below the soil surface (roots) are hidden by the opaque ground.
    m.indices.clear();
    for (size_t i = 0; i + 2 < mesh.indices.size(); i += 3) {
      const auto& a = mesh.vertices[mesh.indices[i]];
      const auto& b = mesh.vertices[mesh.indices[i + 1]];
      const auto& c = mesh.vertices[mesh.indices[i + 2]];
      if (a.z < z - 1e-6 && b.z < z - 1e-6 && c.z < z - 1e-6) continue;
      m.indices.insert(m.indices.end(), {mesh.indices[i], mesh.indices[i + 1], mesh.indices[i + 2]});
      if (part_labels) scene.part.push_back(source_part[i / 3]);
    }
  } else if (part_labels) {
    scene.part = source_part;
  }
  if (spec.ground) add_soil_disc(m, z, spec.cx, spec.cy, spec.ground_r);
  if (spec.rim) add_pot_rim(m, spec.cx, spec.cy, z, spec.rim_radius, spec.rim_wall, spec.rim_width);
  if (spec.pole) add_pole(m, spec.pole_x, spec.pole_y, z, spec.pole_h, spec.pole_r);
  if (part_labels) scene.part.resize(m.indices.size() / 3, 0);
  return scene;
}

void add_soil_disc(sim::Mesh& m, double z, double cx, double cy, double radius) {
  const auto base = static_cast<uint32_t>(m.vertices.size());
  constexpr int seg = 48;
  m.vertices.push_back({static_cast<float>(cx), static_cast<float>(cy), static_cast<float>(z), 0, 0, 1, 0xff4a5a6b, 0});
  for (int i = 0; i < seg; ++i) {
    const double a = 2 * pi * i / seg;
    m.vertices.push_back({static_cast<float>(cx + radius * std::cos(a)), static_cast<float>(cy + radius * std::sin(a)),
                          static_cast<float>(z), 0, 0, 1, 0xff4a5a6b, 0});
  }
  for (int i = 0; i < seg; ++i) m.indices.insert(m.indices.end(), {base, base + 1 + static_cast<uint32_t>(i), base + 1 + static_cast<uint32_t>((i + 1) % seg)});
}

struct Stats {
  uint64_t rays = 0, hits = 0, dropout = 0, grazing = 0, weak = 0, mixed = 0;
};

class Observer {
 public:
  Observer(const Bvh& bvh, const Params& p, uint64_t seed, int day) : bvh_(bvh), p_(p), seed_(seed), day_(day) {
    noise0_ = p.num("range_noise_m");
    noise_k_ = p.num("range_noise_per_m");
    incidence_noise_ = p.flag("incidence_noise");
    dropout_ = p.num("dropout");
    gs_ = p.num("grazing_start_deg");
    ge_ = p.num("grazing_end_deg");
    min_intensity_ = p.num("min_intensity");
    diverge_ = p.num("beam_divergence_mrad") * 1e-3;
    exit_d_ = p.num("beam_exit_diameter_m");
    gap_ = p.num("mixed_pixel_gap_m");
  }
  Stats stats;
  uint64_t pulse = 0;

  void emit(Vec origin, Vec dir, double max_range, std::vector<sim::Point>& out) {
    const uint64_t id = pulse++;
    ++stats.rays;
    if (dropout_ > 0 && unit(seed_, 100, id) < dropout_) {
      ++stats.dropout;
      return;
    }
    dir = norm(dir);
    const Hit hit = bvh_.cast(origin, dir, max_range);
    if (!hit.ok) return;
    const double cosi = std::abs(dot(dir, hit.normal));
    const double incidence_deg = std::acos(std::min(1.0, cosi)) * 180 / pi;
    if (ge_ < 90 || gs_ < 90) {
      if (unit(seed_, 103, id) < smoothstep(gs_, ge_, incidence_deg)) {
        ++stats.grazing;
        return;
      }
    }
    if (min_intensity_ > 0 && .45 * cosi / std::max(.01, hit.t * hit.t) < min_intensity_) {
      ++stats.weak;
      return;
    }
    double range = hit.t;
    if (diverge_ > 0 || exit_d_ > 0) {
      // Finite footprint: centre plus six sub-rays on the 1/e^2-like beam radius. Sub-ray ranges that
      // disagree by more than the gap produce a mixed pixel at their mean range (floating edge point).
      const double radius = (exit_d_ * .5 + diverge_ * hit.t * .5) / std::max(hit.t, 1e-6);
      const Vec helper = std::abs(dir.z) < .99 ? Vec{0, 0, 1} : Vec{0, 1, 0};
      const Vec u = norm(cross(dir, helper)), v = cross(dir, u);
      const double phase = 2 * pi * unit(seed_, 105, id);
      double sum = hit.t, lo = hit.t, hi = hit.t;
      int n = 1;
      for (int k = 0; k < 6; ++k) {
        const double a = phase + k * pi / 3;
        const Vec d = plus(dir, plus(mul(u, radius * std::cos(a)), mul(v, radius * std::sin(a))));
        const Hit h = bvh_.cast(origin, d, max_range);
        if (!h.ok) continue;
        sum += h.t;
        lo = std::min(lo, h.t);
        hi = std::max(hi, h.t);
        ++n;
      }
      if (n >= 2 && hi - lo > gap_) {
        range = sum / n;
        ++stats.mixed;
      }
    }
    double sigma = noise0_ + noise_k_ * range;
    if (incidence_noise_) sigma /= std::max(cosi, .2);
    const double measured = range + (sigma > 0 ? sigma * gauss(seed_, id) : 0.0);
    const Vec point = plus(origin, mul(dir, measured));
    ++stats.hits;
    out.push_back({point.x, point.y, point.z, static_cast<float>(.45 * cosi / std::max(.01, measured * measured)),
                   hit.organ, hit.cls, static_cast<uint16_t>(day_)});
  }

 private:
  const Bvh& bvh_;
  const Params& p_;
  uint64_t seed_;
  int day_;
  double noise0_, noise_k_, dropout_, gs_, ge_, min_intensity_, diverge_, exit_d_, gap_;
  bool incidence_noise_;
};

Vec json_vec(const Json& j) {
  const auto v = j.get<std::vector<double>>();
  if (v.size() != 3) throw std::invalid_argument("expected three coordinates");
  return {v[0], v[1], v[2]};
}

void grid_views(Observer& obs, const Params& p, const Json& params, Vec center, double radius,
                std::vector<sim::Point>& points, std::vector<View>& views) {
  std::vector<Vec> origins;
  Vec target = params.at("target").is_string() ? center : json_vec(params.at("target"));
  if (params.contains("positions")) {
    for (const auto& q : params.at("positions")) origins.push_back(json_vec(q));
  } else {
    const int count = p.integer("view_count");
    double dist = p.num("view_distance_m");
    if (dist <= 0) dist = std::max(1.0, 2.5 * radius);
    const double el = p.num("view_elevation_deg") * pi / 180, az0 = p.num("view_azimuth_offset_deg") * pi / 180;
    for (int i = 0; i < count; ++i) {
      const double az = az0 + 2 * pi * i / count;
      origins.push_back(plus(target, {dist * std::cos(el) * std::cos(az), dist * std::cos(el) * std::sin(az), dist * std::sin(el)}));
    }
  }
  const double step = p.num("angular_step_deg") * pi / 180, max_range = p.num("max_range_m");
  if (step <= 0) throw std::invalid_argument("angular_step_deg must be positive");
  for (const Vec& origin : origins) {
    double fov;
    if (params.at("fov_deg").is_string()) {
      const double d = std::max(len(sub(target, origin)), radius * 1.01);
      fov = 2 * std::atan(radius * 1.05 / d);
    } else {
      fov = p.num("fov_deg") * pi / 180;
    }
    if (fov <= 0 || fov > pi || fov / step > 4000) throw std::invalid_argument("invalid scanner fov or angular step");
    const Vec forward = norm(sub(target, origin)),
              right = norm(cross(forward, std::abs(forward.z) < .99 ? Vec{0, 0, 1} : Vec{0, 1, 0})),
              up = cross(right, forward);
    int n = static_cast<int>(std::ceil(fov / step));
    if (n % 2) ++n;
    const double inc = fov / n;
    View view;
    view.begin = points.size();
    for (int j = 0; j <= n; ++j)
      for (int i = 0; i <= n; ++i) {
        const Vec dir = plus(forward, plus(mul(right, std::tan(-fov / 2 + i * inc)), mul(up, std::tan(-fov / 2 + j * inc))));
        obs.emit(origin, dir, max_range, points);
      }
    view.end = points.size();
    views.push_back(view);
  }
}

// Laser-line sweeps: for every elevation pass the sensor travels around the plant on a path that follows
// the plant envelope (per height band) at the stand-off; each profile is a fan of rays in the vertical
// plane spanning profile_width at the stand-off (light-section geometry).
void sweep_views(Observer& obs, const Params& p, const sim::Mesh& mesh, Vec center, double zmin, double zmax, uint64_t seed,
                 double soil_radius, std::vector<sim::Point>& points, std::vector<View>& views) {
  const double stand = p.num("stand_off_m"), width = p.num("profile_width_m"), pstep = p.num("profile_spacing_m"),
               lstep = p.num("line_spacing_m"), overlap = p.num("band_overlap"), reach = p.num("reach_m"),
               jitter = p.num("spacing_jitter");
  if (stand <= 0 || width <= 0 || pstep <= 0 || lstep <= 0 || overlap < 0 || overlap >= 1)
    throw std::invalid_argument("invalid sweep geometry");
  const double band_h = width * (1 - overlap);
  const int bands = std::max(1, static_cast<int>(std::ceil((zmax - zmin) / band_h)));
  constexpr int bins = 120;
  std::vector<double> radius(static_cast<size_t>(bands) * bins, 0.0);
  for (const auto& v : mesh.vertices) {
    if (v.z < zmin - 1e-6) continue;
    const double dx = v.x - center.x, dy = v.y - center.y, r = std::hypot(dx, dy);
    int b = std::clamp(static_cast<int>((v.z - zmin) / band_h), 0, bands - 1);
    int a = static_cast<int>(std::floor((std::atan2(dy, dx) + pi) / (2 * pi) * bins)) % bins;
    auto& cell = radius[static_cast<size_t>(b) * bins + static_cast<size_t>(a)];
    cell = std::max(cell, r);
  }
  auto envelope = [&](int b, double theta) {
    // Max radius over adjacent bands and +-3 azimuth bins, so the sensor clears the foliage.
    const double f = (theta + pi) / (2 * pi) * bins;
    const int a0 = static_cast<int>(std::floor(f));
    double r = 0;
    for (int db = -1; db <= 1; ++db) {
      const int bb = b + db;
      if (bb < 0 || bb >= bands) continue;
      for (int da = -3; da <= 4; ++da) {
        const int a = ((a0 + da) % bins + bins) % bins;
        r = std::max(r, radius[static_cast<size_t>(bb) * bins + static_cast<size_t>(a)]);
      }
    }
    return std::max(r, 0.01);
  };
  const auto elevations = p.j.at("elevations_deg").get<std::vector<double>>();
  const auto depths = p.j.at("depth_levels").get<std::vector<double>>();
  const int half_lines = static_cast<int>(std::floor(width / 2 / lstep));
  uint64_t pass_index = 0;
  for (double elev_deg : elevations) {
    const double el = elev_deg * pi / 180;
    View view;
    view.begin = points.size();
    for (double depth : depths) {
      for (int b = 0; b < bands; ++b) {
        const double z = zmin + (b + .5) * band_h;
        const double r_ref = envelope(b, 0);
        const double arc = 2 * pi * std::max(r_ref, .02);
        const int steps = std::max(8, static_cast<int>(std::ceil(arc / pstep)));
        for (int s = 0; s < steps; ++s) {
          double theta = -pi + 2 * pi * (s + (jitter > 0 ? jitter * (unit(seed, 120, pass_index * 1000003ull + static_cast<uint64_t>(b) * 7919ull + static_cast<uint64_t>(s)) - .5) : 0)) / steps;
          theta = std::clamp(theta, -pi, pi - 1e-9);
          const double wall = envelope(b, theta) * depth;
          const Vec radial{std::cos(theta), std::sin(theta), 0};
          const Vec wall_point = plus(center, plus(mul(radial, wall), {0, 0, z - center.z}));
          const Vec outward = plus(mul(radial, std::cos(el)), {0, 0, std::sin(el)});
          const Vec origin = plus(wall_point, mul(outward, stand));
          const Vec d0 = mul(outward, -1);
          const Vec tangent{-std::sin(theta), std::cos(theta), 0};
          const Vec line = norm(cross(tangent, d0));
          for (int m = -half_lines; m <= half_lines; ++m) {
            const Vec dir = plus(mul(d0, stand), mul(line, m * lstep));
            obs.emit(origin, dir, stand + reach + std::abs(m * lstep), points);
          }
        }
      }
    }
    view.end = points.size();
    views.push_back(view);
    ++pass_index;
  }
  // Soil pass (A5.3, D5): top-down profiles on concentric rings out to soil_radius, so the soil patch extends past the
  // plant footprint. Sensor height is the stand-off above the soil plane; the line fan runs along the radius.
  if (soil_radius > 0) {
    View view;
    view.begin = points.size();
    const int rings = std::max(1, static_cast<int>(std::ceil(soil_radius / band_h)));
    for (int k = 0; k < rings; ++k) {
      const double rho = std::min(soil_radius, (k + .5) * band_h);
      const int steps = std::max(8, static_cast<int>(std::ceil(2 * pi * rho / pstep)));
      for (int s = 0; s < steps; ++s) {
        double theta = -pi + 2 * pi * (s + (jitter > 0 ? jitter * (unit(seed, 121, static_cast<uint64_t>(k) * 7919ull + static_cast<uint64_t>(s)) - .5) : 0)) / steps;
        theta = std::clamp(theta, -pi, pi - 1e-9);
        const Vec radial{std::cos(theta), std::sin(theta), 0};
        const Vec origin = plus(center, plus(mul(radial, rho), {0, 0, zmin + stand - center.z}));
        for (int m = -half_lines; m <= half_lines; ++m) {
          const Vec dir = plus(Vec{0, 0, -stand}, mul(radial, m * lstep));
          obs.emit(origin, dir, stand + reach + std::abs(m * lstep), points);
        }
      }
    }
    view.end = points.size();
    views.push_back(view);
  }
}

Json register_views(std::vector<sim::Point>& points, std::vector<View>& views, const Params& p, Vec pivot,
                    uint64_t seed) {
  Json report = Json::array();
  const double terr = p.num("pose_error_translation_m"), rerr = p.num("pose_error_rotation_deg") * pi / 180;
  const bool icp = p.flag("icp_enabled") && views.size() > 1;
  const int iterations = p.integer("icp_iterations"), stride = std::max(1, p.integer("icp_sample_stride"));
  const double pair = p.num("icp_max_pair_dist_m");
  std::vector<Vec> target;  // registered points of the preceding views
  for (size_t v = 0; v < views.size(); ++v) {
    const auto begin = points.begin() + static_cast<std::ptrdiff_t>(views[v].begin),
               end = points.begin() + static_cast<std::ptrdiff_t>(views[v].end);
    Json entry{{"view", v}, {"points", views[v].end - views[v].begin}};
    Rigid applied;
    if (v > 0 && (terr > 0 || rerr > 0)) {
      const uint64_t base = 1000 + v * 16;
      const Vec axis{unit(seed, 110, base) - .5, unit(seed, 110, base + 1) - .5, unit(seed, 110, base + 2) - .5};
      const Vec shift{terr * std::sqrt(-2 * std::log(std::max(unit(seed, 111, base), 1e-300))) * std::cos(2 * pi * unit(seed, 111, base + 1)),
                      terr * std::sqrt(-2 * std::log(std::max(unit(seed, 111, base + 2), 1e-300))) * std::cos(2 * pi * unit(seed, 111, base + 3)),
                      terr * std::sqrt(-2 * std::log(std::max(unit(seed, 111, base + 4), 1e-300))) * std::cos(2 * pi * unit(seed, 111, base + 5))};
      applied = rotation_about(axis, rerr * (unit(seed, 112, base) * 2 - 1), pivot, shift);
      for (auto it = begin; it != end; ++it) {
        const Vec q = applied.apply({it->x, it->y, it->z});
        it->x = q.x;
        it->y = q.y;
        it->z = q.z;
      }
    }
    entry["initial_pose_error_mm"] = len(sub(applied.apply(pivot), pivot)) * 1000;
    entry["initial_rotation_deg"] = rotation_angle(applied) * 180 / pi;
    if (icp && v > 0 && !target.empty()) {
      const Grid grid(target, pair);
      Rigid total;
      double rms = 0;
      size_t pairs_used = 0;
      for (int it = 0; it < iterations; ++it) {
        std::vector<Vec> from, to;
        double sum = 0;
        for (auto q = begin; q < end; q += stride) {
          const Vec moved = total.apply({q->x, q->y, q->z});
          double d;
          const int64_t j = grid.nearest(moved, d);
          if (j < 0) continue;
          from.push_back(moved);
          to.push_back(target[static_cast<size_t>(j)]);
          sum += d * d;
        }
        pairs_used = from.size();
        if (from.size() < 6) break;
        rms = std::sqrt(sum / static_cast<double>(from.size()));
        Rigid step;
        if (!solve_rigid(from, to, step)) break;
        // total = step o total
        Rigid next;
        for (int a = 0; a < 3; ++a)
          for (int b = 0; b < 3; ++b)
            next.r[a * 3 + b] = step.r[a * 3] * total.r[b] + step.r[a * 3 + 1] * total.r[3 + b] + step.r[a * 3 + 2] * total.r[6 + b];
        next.t = plus(step.apply(total.t), {0, 0, 0});
        total = next;
        if (len(step.t) < 1e-7 && rotation_angle(step) < 1e-8) break;
      }
      for (auto q = begin; q != end; ++q) {
        const Vec m = total.apply({q->x, q->y, q->z});
        q->x = m.x;
        q->y = m.y;
        q->z = m.z;
      }
      // Residual pose error against the known truth: correction o perturbation should be the identity.
      Rigid residual;
      const Vec rp = total.apply(applied.apply(pivot));
      residual.t = sub(rp, pivot);
      entry["icp_rms_last_iteration_mm"] = rms * 1000;
      entry["icp_pairs"] = pairs_used;
      entry["residual_pose_error_mm"] = len(residual.t) * 1000;
    }
    for (auto q = begin; q != end; ++q) target.push_back({q->x, q->y, q->z});
    report.push_back(entry);
  }
  return report;
}
// Scale-aware sampling rule (A5.3, D3), applied to the sweep or grid spacing when `spacing_rule` is voxel_fraction:
//   spacing = max(spacing_fraction x spacing_voxel_normalised x spacing_crop_radius_h x H, sensor floor)
// with H the above-ground plant height of the scanned mesh. With the defaults 0.5 x 0.012 x 1.2 this is 0.0072 H.
// Rationale: the consumer of a cloud works on a voxel grid of edge v (here v = 0.012 normalised units, 1 unit =
// spacing_crop_radius_h plant heights, the segmentation harness' voxel size); sampling the surface at half the voxel
// edge guarantees at least two returns across every cell crossed by a surface (Nyquist-Shannon criterion), so the voxel
// occupancy is not limited by scan-line striping. The factor 0.5 is [E] (sampling theory, no mapped sensor paper
// states it). The floor is the real sensor's own along-line resolution (P01 p6). The rule is a function of plant
// height only. It is never fitted to Pheno4D or TomatoWUR statistics.
double lerp(double a, double b, double t) {
  return a + (b - a) * t;
}
std::pair<double, double> range_of(const Json& params, const char* key) {
  const auto v = params.at(key).get<std::vector<double>>();
  if (v.size() != 2 || !(v[0] <= v[1])) throw std::invalid_argument(std::string(key) + " must be [low, high] with low <= high");
  return {v[0], v[1]};
}
// Draw ranges [D]; log-uniform for multiplicative scales so a factor and its inverse are equally likely.
double log_uniform(uint64_t seed, uint64_t stream, std::pair<double, double> r) {
  if (r.first <= 0) throw std::invalid_argument("scale ranges must be positive");
  return std::exp(lerp(std::log(r.first), std::log(r.second), unit(seed, stream, 0)));
}

// Estimated ray count of a configuration; used only by the optional ray budget.
double estimated_rays(const Json& eff, double height, double plant_r, double radius, double ground_sweep_r) {
  const std::string type = eff.at("type").get<std::string>();
  if (type == "grid") {
    const double step = eff.at("angular_step_deg").get<double>() * pi / 180;
    double dist = eff.at("view_distance_m").get<double>();
    if (dist <= 0) dist = std::max(1.0, 2.5 * radius);
    const double fov = 2 * std::atan(radius * 1.05 / std::max(dist, radius * 1.01));
    const double n = fov / step + 1;
    return n * n * eff.at("view_count").get<double>();
  }
  const double width = eff.at("profile_width_m").get<double>(), band_h = width * (1 - eff.at("band_overlap").get<double>()),
               ps = eff.at("profile_spacing_m").get<double>(), ls = eff.at("line_spacing_m").get<double>();
  const double bands = std::max(1.0, std::ceil(height / band_h));
  const double steps = std::max(8.0, 2 * pi * std::max(plant_r, .02) / ps), lines = 2 * std::floor(width / 2 / ls) + 1;
  double rays = static_cast<double>(eff.at("elevations_deg").size() * eff.at("depth_levels").size()) * bands * steps * lines;
  // Soil pass: sum over rings of (2 pi rho / ps) profiles x lines per profile = pi R^2 lines / (ps band_h).
  if (ground_sweep_r > 0) rays += pi * ground_sweep_r * ground_sweep_r * lines / (ps * band_h);
  return rays;
}
}  // namespace

ScanResult scan(const sim::Mesh& mesh, const Json& scanner, int day, uint64_t seed) {
  const Json resolved = resolve_scanner(scanner);
  if (resolved.contains("observation_seed")) {
    const auto& option = resolved.at("observation_seed");
    if (!option.is_number_integer() || (!option.is_number_unsigned() && option.get<int64_t>() < 0))
      throw std::invalid_argument("/observation_seed: expected an integer in [0, 18446744073709551615]");
    seed = option.get<uint64_t>();
  }
  const Json& params = resolved.at("params");
  ScanResult result;
  Json report{{"profile", resolved.at("profile")}, {"params", params}, {"provenance", resolved.at("provenance")},
              {"simulated_data", true}, {"effective_observation_seed", seed}};
  if (mesh.vertices.empty() || mesh.indices.empty()) {
    report["note"] = "empty mesh: no returns";
    report["points"] = 0;
    result.report = report;
    return result;
  }
  // Above-ground extent: roots below z = 0 are hidden by the soil surface and excluded from placement.
  Vec lo{1e300, 1e300, 1e300}, hi{-1e300, -1e300, -1e300};
  for (const auto& v : mesh.vertices) {
    if (v.z < -1e-6) continue;
    lo = {std::min<double>(lo.x, v.x), std::min<double>(lo.y, v.y), std::min<double>(lo.z, v.z)};
    hi = {std::max<double>(hi.x, v.x), std::max<double>(hi.y, v.y), std::max<double>(hi.z, v.z)};
  }
  if (lo.x > hi.x) {
    lo = {mesh.bounds[0], mesh.bounds[1], mesh.bounds[2]};
    hi = {mesh.bounds[3], mesh.bounds[4], mesh.bounds[5]};
  }
  lo.z = std::min(lo.z, 0.0);
  const Vec center = mul(plus(lo, hi), .5);
  const double radius = std::max(.05, .5 * len(sub(hi, lo)));
  const double plant_r = std::max(hi.x - lo.x, hi.y - lo.y) * .5;
  const double height = std::max(hi.z - lo.z, 1e-3);

  // Effective parameters: profile values after randomisation (D6) and the sampling rule (D3).
  Json eff = params;
  const std::string type = params.at("type").get<std::string>();
  const bool user_positions = params.contains("positions");
  Json draws = Json::object(), scene_record = Json::object();
  double spacing_scale = 1;
  const bool randomise = params.at("randomise").get<bool>();
  if (randomise) {
    spacing_scale = log_uniform(seed, 201, range_of(params, "randomise_spacing_scale"));
    const double noise_scale = log_uniform(seed, 202, range_of(params, "randomise_range_noise_scale"));
    const double pose_scale = log_uniform(seed, 203, range_of(params, "randomise_pose_scale"));
    const auto drop = range_of(params, "randomise_dropout"), gs = range_of(params, "randomise_grazing_start_deg"),
               ge = range_of(params, "randomise_grazing_end_deg"), views = range_of(params, "randomise_views");
    const double dropout = lerp(drop.first, drop.second, unit(seed, 204, 0));
    const double grazing_start = lerp(gs.first, gs.second, unit(seed, 205, 0));
    const double grazing_end = std::max(lerp(ge.first, ge.second, unit(seed, 206, 0)), grazing_start + 1.0);
    const int view_count = static_cast<int>(views.first) +
                           std::min(static_cast<int>(views.second - views.first),
                                    static_cast<int>(std::floor(unit(seed, 207, 0) * (views.second - views.first + 1))));
    eff["range_noise_m"] = params.at("range_noise_m").get<double>() * noise_scale;
    eff["pose_error_translation_m"] = params.at("pose_error_translation_m").get<double>() * pose_scale;
    eff["pose_error_rotation_deg"] = params.at("pose_error_rotation_deg").get<double>() * pose_scale;
    eff["dropout"] = dropout;
    eff["grazing_start_deg"] = grazing_start;
    eff["grazing_end_deg"] = grazing_end;
    draws = {{"spacing_scale", spacing_scale}, {"range_noise_scale", noise_scale}, {"pose_error_scale", pose_scale},
             {"dropout", dropout}, {"grazing_start_deg", grazing_start}, {"grazing_end_deg", grazing_end},
             {"view_count", view_count}};
    if (!user_positions) {
      if (type == "grid") {
        eff["view_count"] = view_count;
      } else {
        // Sweep passes: view_count elevations evenly spaced between 0 and 80 degrees.
        Json elevations = Json::array();
        for (int i = 0; i < view_count; ++i) elevations.push_back(view_count > 1 ? 80.0 * i / (view_count - 1) : 0.0);
        eff["elevations_deg"] = elevations;
      }
    }
  }
  Json spacing{{"rule", params.at("spacing_rule")}, {"plant_height_m", height}, {"spacing_scale", spacing_scale}};
  const std::string rule = params.at("spacing_rule").get<std::string>();
  if (rule != "fixed" && rule != "voxel_fraction") throw std::invalid_argument("spacing_rule must be fixed or voxel_fraction");
  double dist = 0;
  if (type == "grid") {
    dist = eff.at("view_distance_m").get<double>();
    if (dist <= 0) dist = std::max(1.0, 2.5 * radius);
  }
  double base = 0;  // base spacing in metres before the randomisation scale
  if (rule == "voxel_fraction") {
    base = params.at("spacing_fraction").get<double>() * params.at("spacing_voxel_normalised").get<double>() *
           params.at("spacing_crop_radius_h").get<double>() * height;
    spacing["rule_spacing_m"] = base;
    if (type == "grid") {
      const double floor_deg = params.at("angular_step_min_deg").get<double>();
      base = std::max(base / dist * 180 / pi, floor_deg);  // grid: degrees
    } else {
      base = std::max(base, params.at("spacing_min_m").get<double>());
    }
  } else {
    base = type == "grid" ? params.at("angular_step_deg").get<double>() : params.at("profile_spacing_m").get<double>();
  }
  const double line_base = (rule == "voxel_fraction" && type != "grid") ? base : params.at("line_spacing_m").get<double>();
  const std::string soil_extent = params.at("soil_extent").get<std::string>();
  if (soil_extent != "disc" && soil_extent != "pot") throw std::invalid_argument("soil_extent must be disc or pot");
  // Pot-limited soil: the pot radius is drawn once per sample from the pre-existing [E] pot_rim_radius_m range and
  // does not depend on plant height. It also bounds the sweep soil pass.
  const auto pot_range = range_of(params, "pot_rim_radius_m");
  const double pot_radius_m = lerp(pot_range.first, pot_range.second, unit(seed, 211, 0));
  double ground_sweep_r = soil_extent == "pot" ? pot_radius_m : params.at("ground_sweep_radius_h").get<double>() * height;
  if (type == "grid") ground_sweep_r = 0;
  auto apply_spacing = [&](double factor) {
    if (type == "grid") {
      eff["angular_step_deg"] = base * spacing_scale * factor;
    } else {
      eff["profile_spacing_m"] = base * spacing_scale * factor;
      eff["line_spacing_m"] = line_base * spacing_scale * factor;
    }
  };
  apply_spacing(1.0);
  double budget_factor = 1.0;
  const double budget = params.at("ray_budget").get<double>();
  if (budget > 0) {
    // Optional safety: coarsen both spacings uniformly until the estimated ray count fits the budget.
    const double rays = estimated_rays(eff, height, plant_r, radius, ground_sweep_r);
    if (rays > budget) {
      budget_factor = std::sqrt(rays / budget);
      apply_spacing(budget_factor);
    }
    spacing["estimated_rays"] = estimated_rays(eff, height, plant_r, radius, ground_sweep_r);
  }
  spacing["budget_coarsening_factor"] = budget_factor;
  if (type == "grid")
    spacing["angular_step_deg"] = eff.at("angular_step_deg");
  else {
    spacing["profile_spacing_m"] = eff.at("profile_spacing_m");
    spacing["line_spacing_m"] = eff.at("line_spacing_m");
  }

  // Scene (D5): soil extent, pot rim and support pole, with recorded draws.
  SceneSpec spec;
  spec.ground = params.at("ground_plane").get<bool>();
  spec.z = lo.z;
  spec.cx = center.x;
  spec.cy = center.y;
  double ground_r = params.at("ground_radius_m").get<double>();
  if (soil_extent == "pot") {
    ground_r = pot_radius_m;
  } else if (ground_r <= 0) {
    ground_r = std::max(.12, plant_r);
    const double h_factor = params.at("ground_radius_h").get<double>();
    if (h_factor > 0) ground_r = std::max(ground_r, h_factor * height);
  }
  spec.ground_r = ground_r;
  scene_record["soil_radius_m"] = spec.ground ? Json(ground_r) : Json(nullptr);
  scene_record["soil_sweep_radius_m"] = ground_sweep_r;
  scene_record["soil_extent"] = soil_extent;
  const double rim_p = params.at("pot_rim_probability").get<double>(), pole_p = params.at("pole_probability").get<double>();
  Json rim_rec{{"probability", rim_p}, {"present", false}}, pole_rec{{"probability", pole_p}, {"present", false}};
  if (rim_p > 0) {
    const double u_present = unit(seed, 210, 0), radius_m = pot_radius_m;
    rim_rec["draw"] = u_present;
    rim_rec["radius_m"] = radius_m;
    if (u_present < rim_p && spec.ground) {
      spec.rim = true;
      spec.rim_radius = radius_m;
      spec.rim_wall = params.at("pot_rim_wall_height_m").get<double>();
      spec.rim_width = params.at("pot_rim_width_m").get<double>();
      rim_rec["present"] = true;
      rim_rec["wall_height_m"] = spec.rim_wall;
      rim_rec["width_m"] = spec.rim_width;
    }
  }
  if (pole_p > 0) {
    const auto r = range_of(params, "pole_offset_m");
    const double u_present = unit(seed, 212, 0), offset = lerp(r.first, r.second, unit(seed, 213, 0)),
                 azimuth = 2 * pi * unit(seed, 214, 0);
    pole_rec["draw"] = u_present;
    pole_rec["offset_m"] = offset;
    pole_rec["azimuth_deg"] = azimuth * 180 / pi;
    if (u_present < pole_p) {
      spec.pole = true;
      spec.pole_x = center.x + offset * std::cos(azimuth);
      spec.pole_y = center.y + offset * std::sin(azimuth);
      spec.pole_r = params.at("pole_radius_m").get<double>();
      spec.pole_h = std::max(params.at("pole_height_h").get<double>() * height, .05);
      pole_rec["present"] = true;
      pole_rec["radius_m"] = spec.pole_r;
      pole_rec["height_m"] = spec.pole_h;
    }
  }
  scene_record["pot_rim"] = rim_rec;
  scene_record["pole"] = pole_rec;

  const bool part_labels = params.at("part_labels").get<bool>();
  const Scene scene = build_scene(mesh, spec, part_labels);
  const Bvh bvh(scene.mesh, scene.part);
  const Params p{eff};
  Observer obs(bvh, p, seed, day);
  std::vector<View> views;
  if (type == "grid")
    grid_views(obs, p, eff, center, radius, result.points, views);
  else if (type == "profile_sweep")
    sweep_views(obs, p, mesh, center, lo.z, hi.z, seed, spec.ground ? ground_sweep_r : 0.0, result.points, views);
  else
    throw std::invalid_argument("unknown scanner type: " + type);
  Json effective = Json::object();
  for (const auto& [key, value] : eff.items())
    if (!params.contains(key) || params.at(key) != value) effective[key] = value;
  report["effective_params"] = effective;
  report["spacing"] = spacing;
  report["randomisation"] = {{"enabled", randomise}, {"seed", seed}, {"draws", draws}, {"scene", scene_record}};
  report["views"] = views.size();
  report["rays"] = obs.stats.rays;
  report["returns_before_registration"] = result.points.size();
  report["dropped"] = {{"random_dropout", obs.stats.dropout}, {"grazing_incidence", obs.stats.grazing},
                       {"below_intensity_threshold", obs.stats.weak}};
  report["mixed_pixels"] = obs.stats.mixed;
  report["registration"] = register_views(result.points, views, p, center, seed);
  const int cap = p.integer("max_points");
  if (cap > 0 && result.points.size() > static_cast<size_t>(cap)) {
    std::vector<sim::Point> thinned;
    thinned.reserve(static_cast<size_t>(cap));
    const double ratio = static_cast<double>(result.points.size()) / cap;
    for (int i = 0; i < cap; ++i) thinned.push_back(result.points[static_cast<size_t>(i * ratio)]);
    result.points = std::move(thinned);
    report["thinned_to_max_points"] = cap;
  }
  report["points"] = result.points.size();
  std::map<uint16_t, uint64_t> by_class;
  for (const auto& q : result.points) ++by_class[q.organ_class];
  Json classes = Json::object();
  for (const auto& [c, n] : by_class) classes[std::to_string(c)] = n;
  report["points_by_class"] = classes;
  result.report = std::move(report);
  return result;
}
}  // namespace cropsim::observe
