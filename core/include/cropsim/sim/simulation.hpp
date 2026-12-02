#pragma once
#include <array>
#include <cstdint>
#include <filesystem>
#include <string>
#include <vector>

#include <nlohmann/json.hpp>
namespace cropsim::sim {
using Json = nlohmann::json;
Json read_document(const std::string& path_or_json);
Json validate_template(const Json& value);
Json options(const Json& value);
void apply_override(Json& root, const std::string& path, const Json& value);
std::array<uint8_t, 16> hash128(const std::string& value);
std::array<uint32_t, 4> philox(uint64_t seed, uint64_t stream, uint64_t counter);
double uniform(uint64_t seed, uint64_t stream, uint64_t counter);
double clock_rate(const Json& clock, double temperature, double rank = 0);
double unit_scale(const std::string& unit);
struct Vec {
  double x = 0, y = 0, z = 0;
};
struct Organ {
  uint32_t id = 0, parent = 0;
  std::string type;
  int birth = 0;
  Vec a, b;
  double radius = 0, width = 0, mass = 0, maturity = 0;
  bool harvested = false, removed = false;
};
struct Day {
  int day = 0;
  double thermal_time = 0, temperature = 0, leaf_count = 0, harvest_g = 0, biomass_g = 0, carbon_g = 0;
  std::string stage;
  bool terminal = false;
  std::string stop_reason;
  std::vector<Organ> organs;
  Json events = Json::array();
};
struct Vertex {
  float x, y, z, nx, ny, nz;
  uint32_t rgba, organ_id;
};
struct Mesh {
  std::vector<Vertex> vertices;
  std::vector<uint32_t> indices;
  std::array<float, 6> bounds{};
};
struct Point {
  double x, y, z;
  float intensity;
  uint32_t organ_id;
  uint16_t organ_class, day;
};
struct Hit {
  double distance = 0;
  uint32_t organ_id = 0;
  Vec normal;
};
class Simulation {
 public:
  explicit Simulation(Json run_spec);
  void run_to(int day);
  const Day& at(int day) const;
  Json snapshot(int day) const;
  Json metrics() const;
  Json diagnostics() const;
  Mesh mesh(int day, int frame = 0, int lod = 0, uint64_t mask = 0) const;
  const Json& spec() const { return spec_; }
  const Json& crop_template() const { return template_; }
  int current_day() const { return static_cast<int>(days_.size()) - 1; }
  int last_day() const { return safety_; }

 private:
  Json spec_, template_, used_;
  std::string crop_, variant_;
  uint64_t seed_ = 0;
  int safety_ = 0, management_ = 0, maturity_ = 0, first_harvest_ = 0, harvest_interval_ = 0;
  double leaf_progress_ = 0, cumulative_harvest_ = 0, carbon_ = 0;
  std::vector<Day> days_;
  double param(const std::string& key, double fallback);
  void step();
};
Hit intersect(const Mesh& mesh, Vec origin, Vec direction, double max_range = 1000);
std::vector<Point> scan(const Mesh& mesh, const Json& scanner, int day, uint64_t seed);
void export_mesh(const Mesh& mesh, const std::filesystem::path& path, const std::string& format);
void export_points(const std::vector<Point>& points, const std::filesystem::path& path,
                   const std::string& format);
void write_json(const std::filesystem::path& path, const Json& value);
} // namespace cropsim::sim
