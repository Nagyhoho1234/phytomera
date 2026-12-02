#include <algorithm>
#include <array>
#include <charconv>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <map>
#include <numbers>
#include <numeric>
#include <set>
#include <sstream>
#include <tuple>

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include "cropsim/sim/simulation.hpp"

using namespace cropsim::sim;
namespace {
constexpr uint64_t foliage_mask = uint64_t{1} << 1;
constexpr uint64_t fruit_mask = uint64_t{1} << 3;

Json tomato_spec(const char* variant = "B") {
  const auto root = std::filesystem::path(CROPSIM_GOLDEN_DIR).parent_path().parent_path();
  return {
      {"template", (root / "data/crops/tomato/tomato.yaml").string()}, {"seed", 42}, {"variant", variant}};
}

Vec relative(const Vertex& vertex, Vec origin = {}) {
  return {vertex.x - origin.x, vertex.y - origin.y, vertex.z - origin.z};
}
Vec cross(Vec a, Vec b) {
  return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}

auto fields(const Vertex& v) {
  return std::tie(v.x, v.y, v.z, v.nx, v.ny, v.nz, v.rgba, v.organ_id);
}
void check_identical(const Mesh& a, const Mesh& b) {
  REQUIRE(a.indices == b.indices);
  CHECK(a.bounds == b.bounds);
  CHECK(a.organ_classes == b.organ_classes);
  REQUIRE(a.vertices.size() == b.vertices.size());
  CHECK(std::equal(a.vertices.begin(), a.vertices.end(), b.vertices.begin(),
                   [](const Vertex& left, const Vertex& right) { return fields(left) == fields(right); }));
}

struct BladeMeasure {
  double area = 0;
  size_t blades = 0;
};

// Measure across emitted float vertices, independent of the renderer's width and strip-area formulas.
std::map<uint32_t, BladeMeasure> measure_blades(const Mesh& mesh) {
  std::map<std::array<uint32_t, 3>, size_t> occurrences;
  for (size_t i = 0; i < mesh.indices.size(); i += 3) {
    std::array corners{mesh.indices[i], mesh.indices[i + 1], mesh.indices[i + 2]};
    std::sort(corners.begin(), corners.end());
    ++occurrences[corners];
  }
  std::vector<uint32_t> parents(mesh.vertices.size());
  std::iota(parents.begin(), parents.end(), uint32_t{0});
  auto root_of = [&](uint32_t corner) {
    while (corner != parents[corner]) corner = parents[corner];
    return corner;
  };
  std::map<uint32_t, BladeMeasure> measures;
  std::set<uint32_t> blade_vertices;
  for (const auto& [corners, count] : occurrences) {
    const auto& a = mesh.vertices.at(corners[0]);
    const auto& b = mesh.vertices.at(corners[1]);
    const auto& c = mesh.vertices.at(corners[2]);
    REQUIRE(a.organ_id == b.organ_id);
    REQUIRE(a.organ_id == c.organ_id);
    REQUIRE(a.organ_id != 0);
    const auto label = mesh.organ_classes.at(a.organ_id);
    REQUIRE((label == 2 || label == 11));
    REQUIRE((count == 1 || count == 2));
    // A lamina has two opposite windings per facet. The singly wound petiole/rachis is excluded.
    if (count != 2) continue;
    const auto normal = cross(relative(b, relative(a)), relative(c, relative(a)));
    measures[a.organ_id].area += .5 * std::hypot(normal.x, normal.y, normal.z);
    for (auto corner : corners) {
      parents[root_of(corner)] = root_of(corners[0]);
      blade_vertices.insert(corner);
    }
  }
  for (auto vertex : blade_vertices)
    if (root_of(vertex) == vertex) ++measures[mesh.vertices[vertex].organ_id].blades;
  return measures;
}

void check_area(double measured, double stored) {
  CHECK(measured == Catch::Approx(stored).epsilon(1e-4).margin(2e-8));
}

auto first_vertex_of(const Mesh& mesh, uint32_t id) {
  return std::find_if(mesh.vertices.begin(), mesh.vertices.end(),
                      [id](const Vertex& vertex) { return vertex.organ_id == id; });
}
} // namespace

TEST_CASE("Tomato LOD blades measure the committed area and retain compound topology", "[organ-geometry]") {
  for (const char* variant : {"F", "B", "S"}) {
    Simulation simulation(tomato_spec(variant));
    simulation.run_to(112);
    for (int day : {10, 37, 112}) {
      const auto& state = simulation.at(day);
      size_t previous_faces = 0;
      for (int lod = 0; lod < 4; ++lod) {
        CAPTURE(variant, day, lod);
        const auto mesh = simulation.mesh(day, 0, lod, foliage_mask);
        const auto measured = measure_blades(mesh);
        double leaf_area = 0;
        bool positive_area = false;
        for (const auto& organ : state.organs) {
          if (organ.type != "leaf" && organ.type != "cotyledon") continue;
          CAPTURE(organ.id);
          if (organ.removed || organ.area == 0) {
            CHECK_FALSE(measured.contains(organ.id));
          } else {
            positive_area = true;
            REQUIRE(measured.contains(organ.id));
            const auto& detail = measured.at(organ.id);
            check_area(detail.area, organ.area);
            CHECK(detail.blades == (organ.type == "leaf" ? 9 : 1));
            if (organ.type == "leaf") leaf_area += detail.area;
          }
        }
        REQUIRE(positive_area);
        check_area(leaf_area, simulation.snapshot(day)["metrics"]["leaf_area_m2"].get<double>());
        if (lod > 0) CHECK(mesh.indices.size() < previous_faces);
        previous_faces = mesh.indices.size();
      }
    }
  }
}

TEST_CASE("Tomato fractional geometry follows area, births, and committed endpoints", "[organ-geometry]") {
  Simulation simulation(tomato_spec("S"));
  simulation.run_to(42);
  const Json before = simulation.bundle();
  int closing_day = 0;
  for (int day = 42; day >= 2 && closing_day == 0; --day)
    for (const auto& organ : simulation.at(day).organs)
      if (organ.birth == day && organ.type == "leaf" && organ.area > 0) closing_day = day;
  REQUIRE(closing_day > 0);
  const int opening_day = closing_day - 1;
  const auto& opening = simulation.at(opening_day);
  const auto& closing = simulation.at(closing_day);
  bool tested_birth = false;
  for (int lod = 0; lod < 4; ++lod) {
    const auto half = simulation.mesh(opening_day, 0, lod, foliage_mask, .5);
    const auto measured = measure_blades(half);
    for (const auto& organ : closing.organs) {
      if (organ.type != "leaf" && organ.type != "cotyledon") continue;
      CAPTURE(lod, organ.id);
      const bool born = organ.id > opening.organs.size();
      const double target = born ? organ.area * .25 : (opening.organs[organ.id - 1].area + organ.area) * .5;
      if (target > 0) {
        REQUIRE(measured.contains(organ.id));
        check_area(measured.at(organ.id).area, target);
        tested_birth = tested_birth || born;
      }
    }
    check_identical(simulation.mesh(opening_day, 0, lod, foliage_mask, 1),
                    simulation.mesh(closing_day, 0, lod, foliage_mask));
    check_identical(half, simulation.mesh(opening_day, 0, lod, foliage_mask, .5));
  }
  CHECK(tested_birth);
  CHECK(simulation.bundle() == before);
  CHECK(simulation.diagnostics() == before.at("manifest"));
  CHECK(simulation.snapshot(opening_day) == before.at("frames").at(static_cast<size_t>(opening_day)));
  const auto reopened = Simulation::from_bundle(before);
  check_identical(simulation.mesh(opening_day, 0, 0, 0, .5), reopened.mesh(opening_day, 0, 0, 0, .5));
}

TEST_CASE("Tomato flower and fruit remain distinct truss children with radius-faithful surfaces",
          "[organ-geometry]") {
  Simulation simulation(tomato_spec());
  simulation.run_to(95);
  const auto& organs = simulation.at(95).organs;
  const auto fruit = std::find_if(organs.begin(), organs.end(), [](const Organ& organ) {
    return organ.type == "fruit" && organ.radius > .01 && !organ.harvested;
  });
  REQUIRE(fruit != organs.end());
  const auto truss = fruit->parent;
  REQUIRE(truss > 0);
  REQUIRE(organs[truss - 1].type == "inflorescence");
  const auto flower = std::find_if(organs.begin(), organs.end(), [truss](const Organ& organ) {
    return organ.type == "flower" && organ.parent == truss;
  });
  REQUIRE(flower != organs.end());
  REQUIRE(std::count_if(organs.begin(), organs.end(), [truss](const Organ& organ) {
            return organ.type == "fruit" && organ.parent == truss;
          }) > 1);
  constexpr std::array allowed_deficit{.030, .065, .112, .235};
  for (int lod = 0; lod < 4; ++lod) {
    CAPTURE(lod);
    const auto mesh = simulation.mesh(95, 0, lod);
    CHECK(mesh.organ_classes.at(truss) == 14);
    CHECK(mesh.organ_classes.at(flower->id) == 4);
    CHECK(mesh.organ_classes.at(fruit->id) == 5);
    CHECK(first_vertex_of(mesh, truss) != mesh.vertices.end());
    CHECK(first_vertex_of(mesh, flower->id) != mesh.vertices.end());
    const auto is_body = [&](const Vertex& vertex) {
      const auto p = relative(vertex, fruit->b);
      return vertex.organ_id == fruit->id && std::abs(std::hypot(p.x, p.y, p.z) - fruit->radius) < 2e-7;
    };
    double volume = 0;
    std::array<double, 6> extent{};
    for (size_t i = 0; i < mesh.indices.size(); i += 3) {
      const auto& a = mesh.vertices.at(mesh.indices[i]);
      const auto& b = mesh.vertices.at(mesh.indices[i + 1]);
      const auto& c = mesh.vertices.at(mesh.indices[i + 2]);
      if (!is_body(a) || !is_body(b) || !is_body(c)) continue;
      for (const Vertex* vertex : {&a, &b, &c}) {
        const auto p = relative(*vertex, fruit->b);
        extent[0] = std::min(extent[0], p.x);
        extent[1] = std::min(extent[1], p.y);
        extent[2] = std::min(extent[2], p.z);
        extent[3] = std::max(extent[3], p.x);
        extent[4] = std::max(extent[4], p.y);
        extent[5] = std::max(extent[5], p.z);
      }
      const auto p = relative(a, fruit->b), cross_bc = cross(relative(b, fruit->b), relative(c, fruit->b));
      volume += (p.x * cross_bc.x + p.y * cross_bc.y + p.z * cross_bc.z) / 6;
    }
    for (size_t i = 0; i < extent.size(); ++i)
      CHECK(extent[i] == Catch::Approx(i < 3 ? -fruit->radius : fruit->radius).margin(2e-7));
    const double analytical = (4 * std::numbers::pi / 3) * std::pow(fruit->radius, 3);
    CHECK(volume < analytical);
    CHECK(volume > analytical * (1 - allowed_deficit[static_cast<size_t>(lod)]));
  }
  const auto mesh = simulation.mesh(95, 0, 2);
  const auto points = scan(mesh, Json{{"angular_step_deg", .75}}, 95, 42);
  REQUIRE_FALSE(points.empty());
  for (const auto& point : points) {
    REQUIRE(point.organ_id > 0);
    REQUIRE(point.organ_id <= organs.size());
    CHECK(organs[point.organ_id - 1].id == point.organ_id);
    CHECK(mesh.organ_classes.at(point.organ_id) == point.organ_class);
  }
}

TEST_CASE("Tomato meshes retain attached senescence and omit harvested or removed organs at commit",
          "[organ-geometry]") {
  auto spec = tomato_spec();
  spec["overrides"] = {
      {"/phenology/simulation/leaf_senescence_days", {{"v", 20}, {"unit", "d"}, {"conf", "D"}}}};
  spec["scenario"] = {{"leaf_removal", true}};
  Simulation simulation(spec);
  simulation.run_to(160);
  const auto& organs = simulation.at(45).organs;
  const auto leaf =
      std::find_if(organs.begin(), organs.end(), [](const Organ& organ) { return organ.type == "leaf"; });
  REQUIRE(leaf != organs.end());
  REQUIRE_FALSE(leaf->removed);
  const auto green = simulation.mesh(leaf->birth + 20, 0, 1, foliage_mask);
  const auto senescent = simulation.mesh(45, 0, 1, foliage_mask);
  REQUIRE(first_vertex_of(green, leaf->id) != green.vertices.end());
  REQUIRE(first_vertex_of(senescent, leaf->id) != senescent.vertices.end());
  CHECK(first_vertex_of(green, leaf->id)->rgba != first_vertex_of(senescent, leaf->id)->rgba);
  const int remove_day = leaf->birth + 51;
  const auto before_removal = simulation.mesh(remove_day - 1, 0, 2, foliage_mask);
  const auto near_removal = simulation.mesh(remove_day - 1, 0, 2, foliage_mask, .99);
  const auto removed = simulation.mesh(remove_day, 0, 2, foliage_mask);
  REQUIRE(simulation.at(remove_day).organs[leaf->id - 1].removed);
  CHECK_FALSE(removed.organ_classes.contains(leaf->id));
  CHECK(first_vertex_of(removed, leaf->id) == removed.vertices.end());
  const auto before_blades = measure_blades(before_removal);
  const auto near_blades = measure_blades(near_removal);
  REQUIRE(before_blades.contains(leaf->id));
  REQUIRE(near_blades.contains(leaf->id));
  CHECK(near_blades.at(leaf->id).area == before_blades.at(leaf->id).area);
  int harvest_day = 0;
  uint32_t harvested = 0;
  for (int day = 1; day <= simulation.current_day() && harvest_day == 0; ++day) {
    for (const auto& organ : simulation.at(day).organs) {
      if (organ.type == "fruit" && organ.harvested) {
        harvest_day = day;
        harvested = organ.id;
        break;
      }
    }
  }
  REQUIRE(harvest_day > 0);
  const auto near_harvest = simulation.mesh(harvest_day - 1, 0, 3, fruit_mask, .99);
  const auto after_harvest = simulation.mesh(harvest_day - 1, 0, 3, fruit_mask, 1);
  REQUIRE(near_harvest.organ_classes.at(harvested) == 5);
  CHECK(first_vertex_of(near_harvest, harvested) != near_harvest.vertices.end());
  CHECK_FALSE(after_harvest.organ_classes.contains(harvested));
  CHECK(first_vertex_of(after_harvest, harvested) == after_harvest.vertices.end());
}

TEST_CASE("Mesh formats preserve exact organ IDs and classes without changing triangle order",
          "[organ-geometry]") {
  const auto directory = std::filesystem::current_path() / "native-test-output" / "test-organ-geometry";
  std::filesystem::create_directories(directory);
  constexpr uint32_t leaf = 70001, fruit = 4000000007u;
  Mesh mesh;
  mesh.vertices = {{0, 0, .5, 0, 0, 1, 0, leaf}, {1, 0, .5, 0, 0, 1, 0, leaf}, {0, 1, .5, 0, 0, 1, 0, leaf},
                   {0, 0, 0, 0, 0, 1, 0, fruit}, {1, 0, 0, 0, 0, 1, 0, fruit}, {0, 1, 0, 0, 0, 1, 0, fruit}};
  mesh.indices = {0, 1, 2, 3, 4, 5, 2, 1, 0};
  mesh.organ_classes = {{leaf, 2}, {fruit, 5}};

  export_mesh(mesh, directory / "ids.obj", "obj");
  std::ifstream obj(directory / "ids.obj");
  std::string line, group;
  size_t faces = 0;
  while (std::getline(obj, line)) {
    if (line.starts_with("g ")) group = line;
    if (!line.starts_with("f ")) continue;
    REQUIRE(faces < mesh.indices.size() / 3);
    const auto id = mesh.vertices[mesh.indices[faces * 3]].organ_id;
    CHECK(group == "g organ_" + std::to_string(id) + "_class_" + std::to_string(mesh.organ_classes.at(id)));
    ++faces;
  }
  CHECK(faces == mesh.indices.size() / 3);

  export_mesh(mesh, directory / "ids.ply", "ply");
  std::ifstream ply(directory / "ids.ply");
  bool has_id = false, has_class = false;
  while (std::getline(ply, line) && line != "end_header") {
    has_id = has_id || line == "property uint organ_id";
    has_class = has_class || line == "property ushort organ_class";
  }
  REQUIRE(has_id);
  REQUIRE(has_class);
  for (const auto& vertex : mesh.vertices) {
    REQUIRE(std::getline(ply, line));
    std::istringstream row(line);
    double x = 0, y = 0, z = 0;
    uint32_t id = 0;
    uint16_t classification = 0;
    REQUIRE(static_cast<bool>(row >> x >> y >> z >> id >> classification));
    CHECK(x == vertex.x);
    CHECK(y == vertex.y);
    CHECK(z == vertex.z);
    CHECK(id == vertex.organ_id);
    CHECK(classification == mesh.organ_classes.at(id));
  }

  export_mesh(mesh, directory / "ids.gltf", "gltf");
  const auto gltf = read_document((directory / "ids.gltf").string());
  CHECK(gltf.at("buffers").at(0).at("uri") == "ids.bin");
  const auto& primitive = gltf.at("meshes").at(0).at("primitives").at(0);
  const auto& ranges = primitive.at("extras").at("organ_ranges");
  REQUIRE(ranges.size() == 3);
  const auto& index_view = gltf.at("bufferViews").at(2);
  std::ifstream binary(directory / "ids.bin", std::ios::binary);
  binary.seekg(index_view.at("byteOffset").get<std::streamoff>());
  for (size_t i = 0; i < mesh.indices.size(); ++i) {
    uint32_t index = 0;
    REQUIRE(static_cast<bool>(binary.read(reinterpret_cast<char*>(&index), sizeof(index))));
    REQUIRE(index == mesh.indices[i]);
    const auto& record = ranges.at(i / 3);
    CHECK(record.at("first_triangle") == i / 3);
    CHECK(record.at("triangle_count") == 1);
    const auto id = mesh.vertices[index].organ_id;
    CHECK(record.at("organ_id") == id);
    CHECK(record.at("organ_class") == mesh.organ_classes.at(id));
  }

  export_mesh({}, directory / "empty.gltf", "gltf");
  const auto empty = read_document((directory / "empty.gltf").string());
  CHECK(empty.at("scenes").size() == 1);
  CHECK_FALSE(empty.contains("meshes"));
  const auto hit = intersect_accelerated(mesh, {.1, .1, 1}, {0, 0, -1});
  CHECK(hit.organ_id == leaf);
  CHECK(hit.organ_class == 2);
}

TEST_CASE("glTF buffer URI resolves to the actual UTF-8 sidecar basename", "[organ-geometry][export]") {
  const auto directory = std::filesystem::current_path() / "native-test-output" / "test-gltf-uri";
  std::filesystem::create_directories(directory);
  const auto path = directory / u8"Plant # % \u00E9\u8449.gltf";
  Mesh mesh;
  mesh.vertices = {{0, 0, 0, 0, 0, 1, 0, 1}, {1, 0, 0, 0, 0, 1, 0, 1}, {0, 2, 0, 0, 0, 1, 0, 1}};
  mesh.indices = {0, 1, 2};
  export_mesh(mesh, path, "gltf");

  std::ifstream document(path, std::ios::binary);
  REQUIRE(document.is_open());
  const auto gltf = Json::parse(document);
  const auto& buffer = gltf.at("buffers").at(0);
  const std::string uri = buffer.at("uri");
  CHECK(uri == "Plant%20%23%20%25%20%C3%A9%E8%91%89.bin");
  std::u8string decoded;
  for (size_t i = 0; i < uri.size(); ++i) {
    if (uri[i] == '%') {
      REQUIRE(i + 2 < uri.size());
      const auto* begin = uri.data() + i + 1;
      unsigned byte = 0;
      const auto parsed = std::from_chars(begin, begin + 2, byte, 16);
      REQUIRE(parsed.ec == std::errc{});
      REQUIRE(parsed.ptr == begin + 2);
      decoded.push_back(static_cast<char8_t>(byte));
      i += 2;
    } else {
      decoded.push_back(static_cast<char8_t>(uri[i]));
    }
  }
  auto expected_sidecar = path;
  expected_sidecar.replace_extension(".bin");
  const auto sidecar = path.parent_path() / decoded;
  CHECK(sidecar == expected_sidecar);
  REQUIRE(std::filesystem::is_regular_file(sidecar));
  CHECK(std::filesystem::file_size(sidecar) == buffer.at("byteLength").get<uintmax_t>());
  std::ifstream binary(sidecar, std::ios::binary);
  constexpr std::array<float, 18> expected_attributes{0, 0, 0, 1, 0, 0, 0, 0, -2, 0, 1, 0, 0, 1, 0, 0, 1, 0};
  std::array<float, expected_attributes.size()> attributes{};
  std::vector<uint32_t> indices(mesh.indices.size());
  REQUIRE(static_cast<bool>(binary.read(reinterpret_cast<char*>(attributes.data()), sizeof(attributes))));
  const auto index_bytes = static_cast<std::streamsize>(indices.size() * sizeof(uint32_t));
  REQUIRE(static_cast<bool>(binary.read(reinterpret_cast<char*>(indices.data()), index_bytes)));
  CHECK(attributes == expected_attributes);
  CHECK(indices == mesh.indices);
  CHECK(binary.peek() == std::char_traits<char>::eof());
}
