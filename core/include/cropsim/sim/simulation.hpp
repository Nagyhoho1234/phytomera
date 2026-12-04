#pragma once
#include <array>
#include <cstdint>
#include <filesystem>
#include <map>
#include <memory>
#include <optional>
#include <span>
#include <string>
#include <string_view>
#include <vector>

#include <nlohmann/json.hpp>
namespace cropsim::coupling {
class YieldArchitectureCoupler;
class FieldYieldCoupler;
}
namespace cropsim::sim {
using Json = nlohmann::json;
Json read_document(const std::string& path_or_json);
Json read_weather_csv(const std::string& path);
Json validate_template(const Json& value);
void prepare_versioned_run_spec(Json& spec);
uint64_t read_memory_budget_v1(const Json& spec, uint64_t fallback);
Json read_run_document_v1(const std::string& path, const std::string& field);
void validate_run_clock_v1(const std::string& crop, const std::string& clock);
void validate_forcing_horizon_v1(const Json& environment, int requested_day);
Json describe_forcing_v1(const Json& environment, bool dry_matter_enabled);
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
  double radius = 0, width = 0, mass = 0, maturity = 0, dry_mass = 0, potential_mass = 0, area = 0,
         growth = 0, development_age = 0;
  // Model version 2 only (organ ontogeny): thermal age since organ birth (degC d above the leaf base), realized
  // fraction of the final organ vector (lateral roots) and the leaf's potential area under today's expansion.
  double thermal_age = 0, elongation = 1, potential_area = 0;
  // Model version 2.2, tomato S only (leaf_initiation_from_emergence): a leaf and its internode are born at initiation and
  // are "counted" (leaf count, truss node, ages) once the v2 appearance counter passes their rank. initiation_tt is the
  // leaf-base thermal time since initiation, count_tt its value at the count. Defaults keep every other run unchanged.
  double initiation_tt = 0, count_tt = 0, unit_stage = 0;  // unit_stage: TOMSIM stage, may be below 0 before the count
  bool counted = true;
  bool harvested = false, removed = false, reproductive_started = false;
};
struct Day {
  int day = 0, maturity_day = 0, flowering_day = 0, emergence_day = 0;
  double leaf_thermal_time = 0, lifecycle_thermal_time = 0, thermal_time = 0, temperature = 0, leaf_count = 0,
         harvest_g = 0, biomass_g = 0, carbon_g = 0;
  double seed_source_dry_g = 0, dry_biomass_g = 0, harvest_dry_g = 0, assimilated_dry_g = 0,
         respired_dry_g = 0, reserve_dry_g = 0, removed_dry_g = 0;
  double seed_pool_dry_g = 0, sink_satisfaction = 1;  // model version 2: unreleased propagule reserve, supply/demand
  double seed_supply_ended = 0;                       // model version 2: 1 once the mother-tuber supply stopped (latched)
  std::string stage;
  bool terminal = false;
  std::string stop_reason;
  std::vector<Organ> organs;
  Json events = Json::array();
  Json yield;  // coupled yield-model block (track C3); null unless a yield-vanthoor+architecture profile runs
};
struct Vertex {
  float x, y, z, nx, ny, nz;
  uint32_t rgba, organ_id;
};
// Optional per-triangle part tag (A5.2): triangles [first_triangle, first_triangle + triangle_count) belong to a
// sub-part of their organ (16 petiole, 17 rachis of a tomato leaf). The tag changes no vertex, index or hash; a
// scanner that asks for part labels reports the tag instead of the organ class. Spans are ascending and disjoint.
struct PartSpan {
  uint32_t first_triangle = 0, triangle_count = 0;
  uint16_t part = 0;
};
struct Mesh {
  std::vector<Vertex> vertices;
  std::vector<uint32_t> indices;
  std::array<float, 6> bounds{};
  std::map<uint32_t, uint16_t> organ_classes;
  std::vector<PartSpan> part_spans;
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
  uint16_t organ_class = 0;
};
class Simulation {
 public:
  explicit Simulation(Json run_spec, Json resolved_template = Json());
  void preflight_run_to(int day) const;
  void run_to(int day);
  const Day& at(int day) const;
  Json snapshot(int day) const;
  Json metrics() const;
  Json diagnostics() const;
  Json bundle() const;
  static Simulation from_bundle(const Json& bundle);
  Mesh mesh(int day, int frame = 0, int lod = 0, uint64_t mask = 0, double fraction = 0) const;
  const Json& spec() const { return spec_; }
  const Json& crop_template() const { return template_; }
  int current_day() const { return static_cast<int>(days_.size()) - 1; }
  int last_day() const { return safety_; }
  uint64_t state_bytes() const { return state_bytes_; }

 private:
  enum class ManagementPhase { start_of_day, end_of_day };
  enum class ManagementAction { top, harvest, prune };
  struct ManagementEvent {
    std::string id;
    int day;
    ManagementPhase phase;
    ManagementAction action;
    uint32_t organ_id;
    size_t input_index;
    Json encode() const;
    [[noreturn]] void reject(const std::string& reason) const;
  };
  struct Continuation {
    double leaf_progress = 0, leaf_initiation_progress = 0, cumulative_harvest = 0, carbon = 0, development_days = 0,
           germination_progress = 0;
    bool tubers_initiated = false;
    size_t next_management_event = 0;
    bool primary_shoot_topped = false;
  };
  struct ParameterUpdates {
    std::map<std::string, double, std::less<>> values;
    Json records;
  };
  struct StepDraft {
    struct OpeningResources {
      double leaf_area = 0, dry_biomass = 0;
    };
    Day day;
    Continuation continuation;
    ParameterUpdates parameters;
    std::optional<OpeningResources> post_prune_opening;
  };
  struct Development {
    int emergence_day;
    int leaf_count;
    int first_reproductive_node;
  };

  Json spec_, template_;
  std::string crop_, variant_;
  std::map<std::string, std::string, std::less<>> group_variants_;
  bool carbon_enabled_ = false;
  int model_version_ = 1;  // 1: frozen baseline behaviour; 2: plausibility-fixed (reduced-dm v2, architecture v2)
  bool maturity_endpoint_ = false;
  bool versioned_management_ = false;
  std::string_view group_variant(std::string_view group) const;
  uint64_t seed_ = 0, state_bytes_ = 0, memory_budget_ = 512ull * 1024 * 1024;
  int safety_ = 0, management_ = 0, maturity_ = 0, first_harvest_ = 0, harvest_interval_ = 0;
  Continuation continuation_;
  ParameterUpdates parameters_;
  std::vector<Day> days_;
  std::vector<ManagementEvent> management_events_;
  std::shared_ptr<coupling::YieldArchitectureCoupler> coupler_;  // yield-vanthoor+architecture profiles only
  std::shared_ptr<coupling::FieldYieldCoupler> field_coupler_;   // yield-wofost-*-architecture profiles only (C6b)
  bool coupled_ = false, coupled_frozen_ = false;
  int coupled_start_day_ = 0;
  void setup_yield_coupling(bool embedded);
  void prepare_field_yield();                   // C6b: runs Y first and writes its key dates into the template
  void setup_field_manifest(bool embedded);
  void couple_field_yield(StepDraft& draft);
  Json field_timing_;
  void couple_yield(StepDraft& draft);
  void finish_yield_day(Day& day) const;
  Json yield_manifest_;
  const Json& parameter_block() const;
  std::string effective_leaf_clock() const;
  bool leaf_initiation_active() const;  // v2.2 tomato S: leaves are initiated before they are counted
  static void validate_parameter_value(std::string_view key, double value);
  double resolve_parameter(std::string_view key, double fallback, ParameterUpdates& updates);
  void restore_parameters(const Json& records);
  bool management_enabled(std::string_view id, bool fallback) const;
  void prepare_management_events();
  std::span<const ManagementEvent> management_due(const StepDraft& draft) const;
  void apply_management_events(StepDraft& draft, std::span<const ManagementEvent> events, ManagementPhase phase);
  void validate_managed_day(const Day& d) const;
  Json resolved_management_events() const;
  Json management_checkpoint() const;
  void restore_management(const Json& checkpoint, const Json& resolved);
  Development advance_development(StepDraft& draft, double temperature, double stress);
  Development advance_development_v2(StepDraft& draft, double temperature, double stress);
  void realize_resources_v2(StepDraft& draft, const Json& environment, double stress);
  double dry_fraction(const Organ& organ, ParameterUpdates& updates);
  void realize_resources(StepDraft& draft, const Json& environment, double stress);
  void commit_day(StepDraft&& draft);
  void step();
};
Hit intersect(const Mesh& mesh, Vec origin, Vec direction, double max_range = 1000);
Hit intersect_accelerated(const Mesh& mesh, Vec origin, Vec direction, double max_range = 1000);
std::vector<Point> scan(const Mesh& mesh, const Json& scanner, int day, uint64_t seed);
void export_mesh(const Mesh& mesh, const std::filesystem::path& path, const std::string& format);
void export_points(const std::vector<Point>& points, const std::filesystem::path& path,
                   const std::string& format);
void write_json(const std::filesystem::path& path, const Json& value);
} // namespace cropsim::sim
