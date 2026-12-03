#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <limits>
#include <span>

#include "simulation_detail.hpp"
namespace cropsim::sim {
namespace {
using detail::pi;
Vec sub(Vec a, Vec b) {
  return {a.x - b.x, a.y - b.y, a.z - b.z};
}
Vec plus(Vec a, Vec b) {
  return {a.x + b.x, a.y + b.y, a.z + b.z};
}
Vec mul(Vec a, double s) {
  return {a.x * s, a.y * s, a.z * s};
}
double dot(Vec a, Vec b) {
  return a.x * b.x + a.y * b.y + a.z * b.z;
}
Vec cross(Vec a, Vec b) {
  return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
Vec norm(Vec a) {
  double l = std::sqrt(dot(a, a));
  return l > 1e-14 ? mul(a, 1 / l) : Vec{0, 0, 1};
}
Vec pos(const Vertex& v) {
  return {v.x, v.y, v.z};
}
void vertex(Mesh& m, Vec p, Vec n, uint32_t color, uint32_t id) {
  m.vertices.push_back({static_cast<float>(p.x), static_cast<float>(p.y), static_cast<float>(p.z),
                        static_cast<float>(n.x), static_cast<float>(n.y), static_cast<float>(n.z), color,
                        id});
}
void triangle(Mesh& m, uint32_t a, uint32_t b, uint32_t c) {
  m.indices.insert(m.indices.end(), {a, b, c});
}
void tube(Mesh& m, Vec a, Vec b, double r, uint32_t color, uint32_t id, int segments) {
  Vec w = norm(sub(b, a)), u = norm(cross(w, std::abs(w.z) < .9 ? Vec{0, 0, 1} : Vec{1, 0, 0})),
      v = cross(w, u);
  auto start = static_cast<uint32_t>(m.vertices.size());
  for (int j = 0; j < 2; ++j)
    for (int i = 0; i < segments; ++i) {
      double angle = 2 * pi * i / segments;
      Vec n = plus(mul(u, std::cos(angle)), mul(v, std::sin(angle)));
      vertex(m, plus(j ? b : a, mul(n, r)), n, color, id);
    }
  for (int i = 0; i < segments; ++i) {
    auto k = static_cast<uint32_t>(i), n = static_cast<uint32_t>((i + 1) % segments),
         s = static_cast<uint32_t>(segments);
    triangle(m, start + k, start + n, start + k + s);
    triangle(m, start + n, start + n + s, start + k + s);
  }
  vertex(m, a, mul(w, -1), color, id);
  auto ca = static_cast<uint32_t>(m.vertices.size() - 1);
  vertex(m, b, w, color, id);
  auto cb = static_cast<uint32_t>(m.vertices.size() - 1);
  for (int i = 0; i < segments; ++i) {
    auto k = static_cast<uint32_t>(i), n = static_cast<uint32_t>((i + 1) % segments),
         s = static_cast<uint32_t>(segments);
    triangle(m, ca, start + n, start + k);
    triangle(m, cb, start + k + s, start + n + s);
  }
}
void sphere(Mesh& m, Vec center, double radius, double elongation, uint32_t color, uint32_t id, int seg) {
  auto start = static_cast<uint32_t>(m.vertices.size());
  for (int j = 0; j <= seg / 2; ++j) {
    double phi = pi * j / (seg / 2);
    for (int i = 0; i <= seg; ++i) {
      double theta = 2 * pi * i / seg;
      Vec n{std::sin(phi) * std::cos(theta), std::sin(phi) * std::sin(theta), std::cos(phi)};
      vertex(m, {center.x + radius * n.x, center.y + radius * n.y, center.z + radius * elongation * n.z},
             norm({n.x, n.y, n.z / elongation}), color, id);
    }
  }
  for (int j = 0; j < seg / 2; ++j)
    for (int i = 0; i < seg; ++i) {
      auto a = start + static_cast<uint32_t>(j * (seg + 1) + i), b = a + static_cast<uint32_t>(seg + 1);
      triangle(m, a, b, a + 1);
      triangle(m, a + 1, b, b + 1);
    }
}
void blade(Mesh& m, Vec a, Vec b, double width, uint32_t color, uint32_t id, int steps) {
  Vec along = sub(b, a), side = norm(cross(along, {0, 0, 1})), n = norm(cross(along, side));
  auto start = static_cast<uint32_t>(m.vertices.size());
  for (int j = 0; j <= steps; ++j) {
    double t = static_cast<double>(j) / steps;
    double w = width * .5 * std::sin(pi * t);
    Vec c = plus(a, mul(along, t));
    c.z += .025 * std::sin(pi * t);
    vertex(m, plus(c, mul(side, w)), n, color, id);
    vertex(m, plus(c, mul(side, -w)), n, color, id);
  }
  for (int j = 0; j < steps; ++j) {
    auto k = start + static_cast<uint32_t>(j * 2);
    triangle(m, k, k + 1, k + 2);
    triangle(m, k + 1, k + 3, k + 2);
    triangle(m, k + 2, k + 1, k);
    triangle(m, k + 2, k + 3, k + 1);
  }
}

bool foliage(const Organ& organ) {
  return organ.type == "leaf" || organ.type == "cotyledon";
}
bool hidden(const Organ& organ) {
  return organ.harvested || organ.removed;
}
uint16_t organ_class(const Mesh& mesh, uint32_t organ_id) {
  const auto found = mesh.organ_classes.find(organ_id);
  return found == mesh.organ_classes.end() ? 0 : found->second;
}
uint32_t triangle_organ(const Mesh& mesh, size_t index_offset) {
  return mesh.vertices.at(mesh.indices[index_offset]).organ_id;
}

Json organ_ranges(const Mesh& mesh) {
  auto ranges = Json::array();
  for (size_t first = 0; first < mesh.indices.size();) {
    const uint32_t id = triangle_organ(mesh, first);
    size_t end = first + 3;
    while (end < mesh.indices.size() && triangle_organ(mesh, end) == id) end += 3;
    ranges.push_back({{"first_triangle", first / 3},
                      {"triangle_count", (end - first) / 3},
                      {"organ_id", id},
                      {"organ_class", organ_class(mesh, id)}});
    first = end;
  }
  return ranges;
}

std::string relative_file_uri(const std::filesystem::path& filename) {
  constexpr char hex[] = "0123456789ABCDEF";
  const auto utf8 = filename.u8string();
  std::string uri;
  uri.reserve(utf8.size());
  for (const char8_t byte : utf8) {
    const bool unreserved = (byte >= u8'A' && byte <= u8'Z') || (byte >= u8'a' && byte <= u8'z') ||
                            (byte >= u8'0' && byte <= u8'9') || byte == u8'-' || byte == u8'.' ||
                            byte == u8'_' || byte == u8'~';
    if (unreserved) {
      uri.push_back(static_cast<char>(byte));
    } else {
      uri.push_back('%');
      uri.push_back(hex[byte >> 4]);
      uri.push_back(hex[byte & 0x0f]);
    }
  }
  return uri;
}

uint32_t mix_color(uint32_t from, uint32_t to, double amount) {
  uint32_t result = 0xff000000;
  for (int shift : {0, 8, 16}) {
    auto a = static_cast<double>((from >> shift) & 255);
    auto b = static_cast<double>((to >> shift) & 255);
    result |= static_cast<uint32_t>(std::lround(std::lerp(a, b, amount))) << shift;
  }
  return result;
}

// Tomato blade profile [D]. Parallel cross-sections make the faceted surface area linear in width.
constexpr int finest_blade_steps = 8;
struct Lamina {
  struct Section {
    Vec center;
    double half_width;
  };
  std::array<Section, finest_blade_steps + 1> sections{};
  Vec side;
  double area = 0;
};

Lamina lamina(Vec a, Vec b, double width, int steps, bool lobed) {
  Lamina shape;
  const Vec axis = sub(b, a), along = norm(axis);
  shape.side = norm(cross(along, std::abs(along.z) < .99 ? Vec{0, 0, 1} : Vec{1, 0, 0}));
  const Vec up = cross(shape.side, along);
  const double length = std::sqrt(dot(axis, axis));
  shape.sections.front() = {a, 0};
  shape.sections[static_cast<size_t>(steps)] = {b, 0};
  for (int i = 1; i < steps; ++i) {
    const double t = static_cast<double>(i) / steps, profile = std::sin(pi * t);
    const double lobes = lobed && i % 2 == 0 ? .80 : 1.;
    shape.sections[static_cast<size_t>(i)] = {plus(plus(a, mul(axis, t)), mul(up, length * .09 * profile)),
                                              width * .5 * profile * lobes};
  }
  for (int i = 0; i < steps; ++i) {
    const auto& start = shape.sections[static_cast<size_t>(i)];
    const auto& end = shape.sections[static_cast<size_t>(i + 1)];
    const Vec interval = cross(sub(end.center, start.center), shape.side);
    shape.area += (start.half_width + end.half_width) * std::sqrt(dot(interval, interval));
  }
  return shape;
}

void emit_lamina(Mesh& mesh, const Lamina& shape, double width_scale, int steps, uint32_t color,
                 uint32_t id) {
  std::array<uint32_t, finest_blade_steps + 1> left{}, right{};
  for (int i = 0; i <= steps; ++i) {
    auto k = static_cast<size_t>(i);
    const auto& section = shape.sections[k];
    const Vec tangent = sub(shape.sections[static_cast<size_t>(std::min(i + 1, steps))].center,
                            shape.sections[static_cast<size_t>(std::max(i - 1, 0))].center);
    const Vec normal = norm(cross(shape.side, tangent));
    const Vec span = mul(shape.side, section.half_width * width_scale);
    left[k] = right[k] = static_cast<uint32_t>(mesh.vertices.size());
    vertex(mesh, plus(section.center, span), normal, color, id);
    if (i > 0 && i < steps) {
      right[k] = static_cast<uint32_t>(mesh.vertices.size());
      vertex(mesh, sub(section.center, span), normal, color, id);
    }
  }
  auto two_sided = [&](uint32_t a, uint32_t b, uint32_t c) {
    triangle(mesh, a, b, c);
    triangle(mesh, a, c, b);
  };
  for (int i = 0; i < steps; ++i) {
    auto k = static_cast<size_t>(i);
    if (i > 0) two_sided(left[k], left[k + 1], right[k]);
    if (i + 1 < steps) two_sided(right[k], left[k + 1], right[k + 1]);
  }
}

void tomato_foliage(Mesh& mesh, const Organ& organ, uint32_t color, int lod) {
  if (organ.area <= 0 || organ.growth <= 0) return;
  constexpr std::array steps_by_lod{finest_blade_steps, 6, 4, 3};
  const int steps = steps_by_lod[static_cast<size_t>(lod)];
  const Vec axis = mul(sub(organ.b, organ.a), organ.growth), end = plus(organ.a, axis);
  const double width = organ.width * organ.growth;
  std::array<Lamina, 9> blades;
  size_t count = 0;
  if (organ.type == "cotyledon") {
    blades[count++] = lamina(organ.a, end, width, steps, false);
  } else {
    const Vec side = norm(cross(axis, {0, 0, 1}));
    // Keep the four paired blades and terminal blade distinct at every LOD [D].
    constexpr std::array spread{.48, .61, .52, .34};
    for (size_t pair = 0; pair < spread.size(); ++pair) {
      const Vec start = plus(organ.a, mul(axis, .23 + .16 * static_cast<double>(pair)));
      for (int sign : {-1, 1}) {
        const Vec tip = plus(plus(start, mul(axis, .16)), mul(side, sign * width * spread[pair]));
        blades[count++] = lamina(start, tip, width * spread[pair], steps, lod == 0);
      }
    }
    blades[count++] = lamina(plus(organ.a, mul(axis, .73)), end, width * .46, steps, lod == 0);
  }
  const auto surface = std::span(blades).first(count);
  double area = 0;
  for (const auto& shape : surface) area += shape.area;
  if (area <= 0) return;
  for (const auto& shape : surface) emit_lamina(mesh, shape, organ.area / area, steps, color, organ.id);
  if (organ.type == "leaf") {
    const Vec split = plus(organ.a, mul(axis, .23));
    const double radius = organ.radius * std::sqrt(organ.growth);
    const uint32_t vein = mix_color(color, 0xff91b7a3, .50);
    tube(mesh, organ.a, split, radius, vein, organ.id, 6);
    tube(mesh, split, end, radius * .55, vein, organ.id, 6);
  }
}

void tomato_flower(Mesh& mesh, const Organ& organ, int seg) {
  if (organ.radius <= 0) return;
  const Vec axis = norm(sub(organ.b, organ.a));
  const Vec side = norm(cross(axis, std::abs(axis.z) < .9 ? Vec{0, 0, 1} : Vec{1, 0, 0}));
  const Vec up = cross(axis, side);
  tube(mesh, organ.a, organ.b, organ.radius * .10, 0xff38805d, organ.id, 6);
  sphere(mesh, organ.b, organ.radius * .26, 1, 0xff1a9eea, organ.id, seg);
  for (int petal = 0; petal < 5; ++petal) {
    const double angle = petal * (2 * pi / 5);
    const Vec radial = plus(mul(side, std::cos(angle)), mul(up, std::sin(angle)));
    const Vec tangent = cross(axis, radial);
    const Vec shoulder = plus(organ.b, mul(radial, organ.radius * .52));
    const Vec width = mul(tangent, organ.radius * .22);
    const Vec tip = plus(plus(organ.b, mul(radial, organ.radius)), mul(axis, organ.radius * .18));
    auto start = static_cast<uint32_t>(mesh.vertices.size());
    for (Vec point : {organ.b, sub(shoulder, width), tip, plus(shoulder, width)})
      vertex(mesh, point, axis, 0xff38daff, organ.id);
    triangle(mesh, start, start + 1, start + 2);
    triangle(mesh, start, start + 2, start + 3);
    triangle(mesh, start + 2, start + 1, start);
    triangle(mesh, start + 3, start + 2, start);
  }
}

void tomato_fruit(Mesh& mesh, const Organ& organ, std::span<const Organ> graph, int lod) {
  if (organ.radius <= 0) return;
  constexpr std::array segments_by_lod{24, 16, 12, 8};
  const uint32_t color =
      organ.maturity < .8
          ? mix_color(0xff59a75e, 0xff369fe7, std::clamp((organ.maturity - .55) / .25, 0., 1.))
          : mix_color(0xff369fe7, 0xff263ce5, std::clamp((organ.maturity - .8) / .2, 0., 1.));
  sphere(mesh, organ.b, organ.radius, 1, color, organ.id, segments_by_lod[static_cast<size_t>(lod)]);
  if (organ.parent > 0 && organ.parent <= graph.size()) {
    const auto& parent = graph[organ.parent - 1];
    if (parent.type != "inflorescence" || hidden(parent)) return;
    const Vec towards_parent = sub(parent.b, organ.b);
    const double distance = std::sqrt(dot(towards_parent, towards_parent));
    if (distance > organ.radius) {
      // Extend the pedicel into the inscribed body so it meets the surface even at LOD 3.
      const Vec attachment = plus(organ.b, mul(towards_parent, .8 * organ.radius / distance));
      tube(mesh, parent.b, attachment, std::min(.0016, organ.radius * .15), 0xff38805d, organ.id, 6);
    }
  }
}

std::vector<Organ> interpolate(const Day& opening, const Day& closing, double fraction, bool tomato) {
  auto organs = closing.organs;
  for (auto& organ : organs) {
    // Committed IDs are contiguous and never reused. A retained organ keeps its vector slot.
    const bool born = organ.id > opening.organs.size();
    if (born && tomato && foliage(organ)) {
      organ.growth *= fraction;
      organ.area *= fraction * fraction;
      continue;
    }
    Organ source = born ? organ : opening.organs[organ.id - 1];
    if (!born && tomato && (hidden(source) || hidden(organ))) {
      organ = source;
      continue;
    }
    if (born) {
      source.b = source.a;
      source.radius = 0;
      source.width = 0;
      source.growth = 0;
    }
    auto lerp = [&](double a, double b) { return a + (b - a) * fraction; };
    auto position = [&](Vec a, Vec b) { return Vec{lerp(a.x, b.x), lerp(a.y, b.y), lerp(a.z, b.z)}; };
    organ.a = position(source.a, organ.a);
    organ.b = position(source.b, organ.b);
    organ.radius = lerp(source.radius, organ.radius);
    organ.width = lerp(source.width, organ.width);
    organ.growth = lerp(source.growth, organ.growth);
    organ.area = lerp(source.area, organ.area);
    organ.maturity = lerp(source.maturity, organ.maturity);
    organ.harvested = source.harvested;
    organ.removed = source.removed;
  }
  return organs;
}
} // namespace
Mesh Simulation::mesh(int day, int frame, int lod, uint64_t mask, double fraction) const {
  if (frame != 0 && frame != 1)
    throw foundation::ErrorException({foundation::ErrorCode::invalid_argument, "unknown mesh frame", {}});
  if (lod < 0 || lod > 3)
    throw foundation::ErrorException({foundation::ErrorCode::invalid_argument, "lod must be 0..3", {}});
  Mesh m;
  if (!std::isfinite(fraction) || fraction < 0 || fraction > 1)
    throw std::invalid_argument("mesh fraction must be 0..1");
  const bool tomato = crop_ == "tomato";
  const auto& opening = at(day);
  const auto& closing = fraction > 0 ? at(day + 1) : opening;
  std::span<const Organ> graph = fraction == 1 ? closing.organs : opening.organs;
  std::vector<Organ> interpolated;
  if (fraction > 0 && fraction < 1) {
    interpolated = interpolate(opening, closing, fraction, tomato);
    graph = interpolated;
  }
  // Live runs and recent bundles supply the effective threshold. Older bundles can still carry it
  // in the resolved crop template. If neither source has a value, retain the ordinary leaf color.
  double senescence = std::numeric_limits<double>::infinity();
  if (tomato) {
    const auto effective = parameters_.values.find("leaf_senescence_days");
    senescence = effective != parameters_.values.end()
                     ? effective->second
                     : detail::number(parameter_block(), "leaf_senescence_days", senescence);
  }
  int seg = lod >= 2 ? 6 : lod == 1 ? 8 : 12;
  for (const auto& o : graph) {
    if (hidden(o)) continue;
    static const std::map<std::string, uint16_t> classes{
        {"stem", 1},       {"leaf", 2},    {"root", 3},        {"flower", 4},         {"fruit", 5},
        {"tuber", 6},      {"kernel", 7},  {"ear", 8},         {"stolon", 9},         {"seed", 10},
        {"cotyledon", 11}, {"tassel", 12}, {"coleoptile", 13}, {"inflorescence", 14}, {"mother_tuber", 15}};
    auto organ_class = classes.find(o.type);
    m.organ_classes[o.id] = organ_class == classes.end() ? 0 : organ_class->second;
    unsigned group = foliage(o)                                                                        ? 1
                     : o.type == "root" || o.type == "stolon"                                          ? 2
                     : o.type == "fruit" || o.type == "tuber" || o.type == "ear" || o.type == "kernel" ? 3
                     : o.type == "flower" || o.type == "inflorescence" || o.type == "tassel"           ? 4
                                                                                                       : 0;
    if (mask && (mask & (uint64_t{1} << group)) == 0) continue;
    uint32_t color = group == 1   ? 0xff398b43
                     : group == 2 ? 0xff84a6bd
                     : group == 3 ? (o.type == "fruit" && o.maturity > .8 ? 0xff263ce5 : 0xff59a75e)
                     : group == 4 ? 0xff38daff
                                  : 0xff38805d;
    if (foliage(o)) {
      if (tomato) {
        const double age = day + fraction - o.birth;
        const double coloring = std::clamp((age - senescence) / 30., 0., 1.);
        tomato_foliage(m, o, mix_color(color, 0xff3983b5, coloring), lod);
      } else {
        const Vec end = plus(o.a, mul(sub(o.b, o.a), o.growth));
        blade(m, o.a, end, o.width * o.growth, color, o.id, 8);
      }
    } else if (tomato && o.type == "flower")
      tomato_flower(m, o, seg);
    else if (tomato && o.type == "fruit")
      tomato_fruit(m, o, graph, lod);
    else if (group == 3 || o.type == "flower" || o.type == "mother_tuber")
      sphere(m, o.b, o.radius, o.type == "ear" ? 3 : 1, color, o.id, seg);
    else if (o.type == "tassel") {
      tube(m, o.a, o.b, o.radius, color, o.id, seg);
      for (int j = 0; j < 5; ++j) {
        Vec p = plus(o.a, mul(sub(o.b, o.a), j * .15));
        tube(m, p, {p.x + .07 * std::cos(j * 2.4), p.y + .07 * std::sin(j * 2.4), p.z + .05}, .001, color,
             o.id, 6);
      }
    } else
      tube(m, o.a, o.b, o.radius, color, o.id, seg);
  }
  if (!m.vertices.empty()) {
    m.bounds = {std::numeric_limits<float>::max(),    std::numeric_limits<float>::max(),
                std::numeric_limits<float>::max(),    std::numeric_limits<float>::lowest(),
                std::numeric_limits<float>::lowest(), std::numeric_limits<float>::lowest()};
    for (auto& v : m.vertices) {
      if (frame == 1) {
        std::swap(v.y, v.z);
        std::swap(v.ny, v.nz);
      }
      m.bounds[0] = std::min(m.bounds[0], v.x);
      m.bounds[1] = std::min(m.bounds[1], v.y);
      m.bounds[2] = std::min(m.bounds[2], v.z);
      m.bounds[3] = std::max(m.bounds[3], v.x);
      m.bounds[4] = std::max(m.bounds[4], v.y);
      m.bounds[5] = std::max(m.bounds[5], v.z);
    }
    if (frame == 1)
      for (size_t i = 0; i < m.indices.size(); i += 3) std::swap(m.indices[i + 1], m.indices[i + 2]);
  }
  return m;
}
Hit intersect(const Mesh& m, Vec origin, Vec direction, double maximum) {
  Hit out;
  out.distance = maximum;
  direction = norm(direction);
  for (size_t i = 0; i + 2 < m.indices.size(); i += 3) {
    auto a = pos(m.vertices.at(m.indices[i])), b = pos(m.vertices.at(m.indices[i + 1])),
         c = pos(m.vertices.at(m.indices[i + 2]));
    Vec e1 = sub(b, a), e2 = sub(c, a), h = cross(direction, e2);
    double det = dot(e1, h);
    if (std::abs(det) < 1e-12) continue;
    double inv = 1 / det;
    Vec s = sub(origin, a);
    double u = inv * dot(s, h);
    if (u < 0 || u > 1) continue;
    Vec q = cross(s, e1);
    double v = inv * dot(direction, q);
    if (v < 0 || u + v > 1) continue;
    double t = inv * dot(e2, q);
    if (t > 1e-7 && t < out.distance) {
      out.distance = t;
      out.organ_id = triangle_organ(m, i);
      out.organ_class = organ_class(m, out.organ_id);
      out.normal = norm(cross(e1, e2));
    }
  }
  if (out.distance == maximum) out.distance = 0;
  return out;
}
namespace {
struct Bounds {
  Vec low{1e300, 1e300, 1e300}, high{-1e300, -1e300, -1e300};
  void extend(Vec p) {
    low = {std::min(low.x, p.x), std::min(low.y, p.y), std::min(low.z, p.z)};
    high = {std::max(high.x, p.x), std::max(high.y, p.y), std::max(high.z, p.z)};
  }
  bool hit(Vec o, Vec d, double maximum) const {
    double lower = 0, upper = maximum;
    const double origins[]{o.x, o.y, o.z}, dirs[]{d.x, d.y, d.z}, lo[]{low.x, low.y, low.z},
        hi[]{high.x, high.y, high.z};
    for (int k = 0; k < 3; ++k) {
      if (std::abs(dirs[k]) < 1e-15) {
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
class ReferenceBvh {
  const Mesh& mesh_;
  struct Node {
    Bounds bounds;
    uint32_t first = 0, count = 0, left = 0, right = 0;
  };
  std::vector<Node> nodes_;
  std::vector<uint32_t> order_;
  std::vector<Bounds> bounds_;
  std::vector<Vec> centers_;
  uint32_t build(uint32_t first, uint32_t count) {
    uint32_t index = static_cast<uint32_t>(nodes_.size());
    nodes_.push_back({});
    Node node;
    node.first = first;
    node.count = count;
    Bounds centers;
    for (uint32_t i = first; i < first + count; ++i) {
      auto primitive = order_[i];
      node.bounds.extend(bounds_[primitive].low);
      node.bounds.extend(bounds_[primitive].high);
      centers.extend(centers_[primitive]);
    }
    if (count > 8) {
      Vec extent = sub(centers.high, centers.low);
      int axis = extent.x >= extent.y && extent.x >= extent.z ? 0 : extent.y >= extent.z ? 1 : 2;
      auto coordinate = [&](uint32_t p) {
        auto c = centers_[p];
        return axis == 0 ? c.x : axis == 1 ? c.y : c.z;
      };
      std::stable_sort(order_.begin() + first, order_.begin() + first + count, [&](auto a, auto b) {
        double x = coordinate(a), y = coordinate(b);
        return x == y ? a < b : x < y;
      });
      uint32_t mid = count / 2;
      node.left = build(first, mid);
      node.right = build(first + mid, count - mid);
      node.count = 0;
    }
    nodes_[index] = node;
    return index;
  }

 public:
  explicit ReferenceBvh(const Mesh& mesh) : mesh_(mesh) {
    if (mesh.indices.size() % 3) throw std::invalid_argument("triangle index count is not divisible by3");
    size_t count = mesh.indices.size() / 3;
    if (count > std::numeric_limits<uint32_t>::max()) throw std::length_error("too many triangles");
    order_.reserve(count);
    bounds_.reserve(count);
    centers_.reserve(count);
    for (size_t i = 0; i < count; ++i) {
      Bounds b;
      for (size_t k = 0; k < 3; ++k) b.extend(pos(mesh.vertices.at(mesh.indices[i * 3 + k])));
      bounds_.push_back(b);
      centers_.push_back(mul(plus(b.low, b.high), .5));
      order_.push_back(static_cast<uint32_t>(i));
    }
    if (count) build(0, static_cast<uint32_t>(count));
  }
  Hit hit(Vec origin, Vec direction, double maximum) const {
    Hit best;
    best.distance = maximum;
    uint32_t best_id = std::numeric_limits<uint32_t>::max();
    if (nodes_.empty()) return {};
    direction = norm(direction);
    std::array<uint32_t, 128> stack{};
    size_t size = 1;
    while (size) {
      const auto& node = nodes_[stack[--size]];
      if (!node.bounds.hit(origin, direction, best.distance)) continue;
      if (!node.count) {
        stack[size++] = node.right;
        stack[size++] = node.left;
        continue;
      }
      for (uint32_t n = 0; n < node.count; ++n) {
        uint32_t primitive = order_[node.first + n];
        size_t i = static_cast<size_t>(primitive) * 3;
        Vec a = pos(mesh_.vertices[mesh_.indices[i]]), b = pos(mesh_.vertices[mesh_.indices[i + 1]]),
            c = pos(mesh_.vertices[mesh_.indices[i + 2]]), e1 = sub(b, a), e2 = sub(c, a),
            h = cross(direction, e2);
        double det = dot(e1, h);
        if (std::abs(det) < 1e-12) continue;
        double inv = 1 / det;
        Vec offset = sub(origin, a);
        double u = inv * dot(offset, h);
        if (u < 0 || u > 1) continue;
        Vec q = cross(offset, e1);
        double v = inv * dot(direction, q);
        if (v < 0 || u + v > 1) continue;
        double t = inv * dot(e2, q);
        if (t > 1e-7 &&
            (t < best.distance - 1e-12 || (std::abs(t - best.distance) <= 1e-12 && primitive < best_id))) {
          best.distance = t;
          best.organ_id = triangle_organ(mesh_, i);
          best.organ_class = organ_class(mesh_, best.organ_id);
          best.normal = norm(cross(e1, e2));
          best_id = primitive;
        }
      }
    }
    if (best_id == std::numeric_limits<uint32_t>::max()) return {};
    return best;
  }
};
} // namespace
Hit intersect_accelerated(const Mesh& mesh, Vec origin, Vec direction, double maximum) {
  return ReferenceBvh(mesh).hit(origin, direction, maximum);
}
std::vector<Point> scan(const Mesh& mesh, const Json& scanner, int day, uint64_t seed) {
  if (const auto option = scanner.find("observation_seed"); option != scanner.end()) {
    if (!option->is_number_integer() || (!option->is_number_unsigned() && option->get<int64_t>() < 0))
      detail::invalid("/observation_seed: expected an integer in [0, 18446744073709551615]");
    seed = option->get<uint64_t>();
  }
  const ReferenceBvh scene(mesh);
  std::vector<Point> points;
  auto positions = scanner.value("positions", Json::array({Json::array({2., 0., 1.})}));
  auto target = scanner.value("target", Json::array({0., 0., .7})).get<std::vector<double>>();
  if (target.size() != 3) throw std::invalid_argument("scanner target needs three coordinates");
  double step = scanner.value("angular_step_deg", .5) * pi / 180,
         fov = scanner.value("fov_deg", 45.) * pi / 180, range = scanner.value("max_range_m", 100.),
         noise = scanner.value("range_noise_m", 0.), dropout = scanner.value("dropout", 0.);
  if (step <= 0 || fov <= 0 || fov > pi || fov / step > 1000 || noise < 0 || dropout < 0 || dropout > 1)
    throw std::invalid_argument("invalid scanner range, angular sampling or noise");
  uint64_t pulse = 0;
  for (const auto& p : positions) {
    auto xyz = p.get<std::vector<double>>();
    if (xyz.size() != 3) throw std::invalid_argument("scanner position needs three coordinates");
    Vec origin{xyz[0], xyz[1], xyz[2]},
        forward = norm(sub({target[0], target[1], target[2]}, origin)),
        right = norm(cross(forward, std::abs(forward.z) < .99 ? Vec{0, 0, 1} : Vec{0, 1, 0})),
        up = cross(right, forward);
    int n = static_cast<int>(std::ceil(fov / step));
    if (n % 2) ++n;
    const double increment = fov / n;
    for (int j = 0; j <= n; ++j)
      for (int i = 0; i <= n; ++i, ++pulse) {
        if (uniform(seed, 100, pulse) < dropout) continue;
        Vec dir = norm(plus(forward, plus(mul(right, std::tan(-fov / 2 + i * increment)),
                                          mul(up, std::tan(-fov / 2 + j * increment)))));
        auto hit = scene.hit(origin, dir, range);
        if (hit.distance == 0) continue;
        double u = uniform(seed, 101, pulse), v = uniform(seed, 102, pulse);
        double dist = hit.distance + noise * std::sqrt(-2 * std::log(u)) * std::cos(2 * pi * v);
        Vec point = plus(origin, mul(dir, dist));
        double incidence = std::abs(dot(dir, hit.normal));
        points.push_back({point.x, point.y, point.z,
                          static_cast<float>(.45 * incidence / std::max(.01, dist * dist)), hit.organ_id,
                          hit.organ_class, static_cast<uint16_t>(day)});
      }
  }
  return points;
}
void export_mesh(const Mesh& m, const std::filesystem::path& path, const std::string& format) {
  if (m.indices.size() % 3) throw std::invalid_argument("triangle index count is not divisible by 3");
  if (format == "gltf") {
    const Json asset{
        {"version", "2.0"},
        {"generator", "CropSim simulated data; metres, right-handed Y-up; uncalibrated geometry"}};
    if (m.indices.empty()) {
      write_json(path, Json{{"asset", asset}, {"scene", 0}, {"scenes", Json::array({Json::object()})}});
      return;
    }
    std::vector<float> positions, normals;
    positions.reserve(m.vertices.size() * 3);
    normals.reserve(m.vertices.size() * 3);
    std::array<float, 3> lo{1e30f, 1e30f, 1e30f}, hi{-1e30f, -1e30f, -1e30f};
    for (const auto& v : m.vertices) {
      std::array<float, 3> p{v.x, v.z, -v.y};
      for (size_t k = 0; k < 3; ++k) {
        positions.push_back(p[k]);
        lo[k] = std::min(lo[k], p[k]);
        hi[k] = std::max(hi[k], p[k]);
      }
      normals.insert(normals.end(), {v.nx, v.nz, -v.ny});
    }
    auto binary = path;
    binary.replace_extension(".bin");
    std::ofstream f(binary, std::ios::binary);
    if (!f) throw std::runtime_error("cannot write glTF binary");
    const size_t pbytes = positions.size() * sizeof(float), nbytes = normals.size() * sizeof(float),
                 ibytes = m.indices.size() * sizeof(uint32_t);
    f.write(reinterpret_cast<const char*>(positions.data()), static_cast<std::streamsize>(pbytes));
    f.write(reinterpret_cast<const char*>(normals.data()), static_cast<std::streamsize>(nbytes));
    f.write(reinterpret_cast<const char*>(m.indices.data()), static_cast<std::streamsize>(ibytes));
    if (!f) throw std::runtime_error("glTF binary write failed");
    const auto uri = relative_file_uri(binary.filename());
    Json doc{
        {"asset", asset},
        {"scene", 0},
        {"scenes", Json::array({{{"nodes", {0}}}})},
        {"nodes", Json::array({{{"mesh", 0}}})},
        {"meshes",
         Json::array({{{"primitives", Json::array({{{"attributes", {{"POSITION", 0}, {"NORMAL", 1}}},
                                                    {"indices", 2},
                                                    {"mode", 4},
                                                    {"extras", {{"organ_ranges", organ_ranges(m)}}}}})}}})},
        {"buffers", Json::array({{{"uri", uri}, {"byteLength", pbytes + nbytes + ibytes}}})},
        {"bufferViews",
         Json::array(
             {{{"buffer", 0}, {"byteOffset", 0}, {"byteLength", pbytes}, {"target", 34962}},
              {{"buffer", 0}, {"byteOffset", pbytes}, {"byteLength", nbytes}, {"target", 34962}},
              {{"buffer", 0}, {"byteOffset", pbytes + nbytes}, {"byteLength", ibytes}, {"target", 34963}}})},
        {"accessors",
         Json::array(
             {{{"bufferView", 0},
               {"componentType", 5126},
               {"count", m.vertices.size()},
               {"type", "VEC3"},
               {"min", lo},
               {"max", hi}},
              {{"bufferView", 1}, {"componentType", 5126}, {"count", m.vertices.size()}, {"type", "VEC3"}},
              {{"bufferView", 2},
               {"componentType", 5125},
               {"count", m.indices.size()},
               {"type", "SCALAR"}}})}};
    write_json(path, doc);
    return;
  }
  if (format != "obj" && format != "ply")
    throw std::invalid_argument("mesh formats implemented: obj, ply, gltf");
  std::ofstream f(path, std::ios::binary);
  if (!f) throw foundation::ErrorException({foundation::ErrorCode::io, "cannot write mesh", {}});
  f << std::setprecision(std::numeric_limits<float>::max_digits10);
  if (format == "obj") {
    f << "# CropSim simulated geometry; right-handed Z up; metres\n";
    for (const auto& v : m.vertices) f << "v " << v.x << ' ' << v.y << ' ' << v.z << '\n';
    for (const auto& v : m.vertices) f << "vn " << v.nx << ' ' << v.ny << ' ' << v.nz << '\n';
    uint32_t current_organ = 0;
    for (size_t i = 0; i < m.indices.size(); i += 3) {
      const auto id = triangle_organ(m, i);
      if (i == 0 || current_organ != id) {
        current_organ = id;
        f << "g organ_" << id << "_class_" << organ_class(m, id) << '\n';
      }
      f << "f";
      for (size_t k = 0; k < 3; ++k) {
        auto n = m.indices[i + k] + 1;
        f << ' ' << n << "//" << n;
      }
      f << '\n';
    }
  } else {
    f << "ply\nformat ascii 1.0\ncomment CropSim simulated geometry Z-up metres\nelement vertex "
      << m.vertices.size()
      << "\nproperty float x\nproperty float y\nproperty float z\nproperty uint organ_id\nproperty ushort "
         "organ_class\nelement face "
      << m.indices.size() / 3 << "\nproperty list uchar uint vertex_indices\nend_header\n";
    for (const auto& v : m.vertices)
      f << v.x << ' ' << v.y << ' ' << v.z << ' ' << v.organ_id << ' ' << organ_class(m, v.organ_id) << '\n';
    for (size_t i = 0; i < m.indices.size(); i += 3)
      f << "3 " << m.indices[i] << ' ' << m.indices[i + 1] << ' ' << m.indices[i + 2] << '\n';
  }
  if (!f) throw std::runtime_error("mesh write failed");
}
void export_las(const std::vector<Point>& points, const std::filesystem::path& path, bool compressed);
void export_points(const std::vector<Point>& points, const std::filesystem::path& path,
                   const std::string& format) {
  if (format == "las" || format == "laz") {
    export_las(points, path, format == "laz");
    return;
  }
  if (format != "csv" && format != "ply")
    throw std::invalid_argument("point formats implemented: csv, ply, las, laz");
  std::ofstream f(path, std::ios::binary);
  if (!f) throw foundation::ErrorException({foundation::ErrorCode::io, "cannot write points", {}});
  f << std::setprecision(std::numeric_limits<double>::max_digits10);
  if (format == "csv")
    f << "x,y,z,intensity,organ_id,organ_class,day\n";
  else
    f << "ply\nformat ascii 1.0\ncomment CropSim simulated TLS; opaque first-hit triangle reference; "
         "intensity=0.45*cos(incidence)/range^2; Z-up metres\nelement vertex "
      << points.size()
      << "\nproperty double x\nproperty double y\nproperty double z\nproperty float intensity\nproperty uint "
         "organ_id\nproperty ushort organ_class\nproperty ushort day\nend_header\n";
  char sep = format == "csv" ? ',' : ' ';
  for (const auto& p : points)
    f << p.x << sep << p.y << sep << p.z << sep << p.intensity << sep << p.organ_id << sep << p.organ_class
      << sep << p.day << '\n';
  if (!f) throw std::runtime_error("point write failed");
}
} // namespace cropsim::sim
