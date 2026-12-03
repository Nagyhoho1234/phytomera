#include <algorithm>
#include <cmath>
#include <initializer_list>
#include <limits>
#include <set>
#include <stdexcept>
#include <string_view>

#include "cropsim/foundation/build_info.hpp"
#include "cropsim/sim/w4_profile.hpp"

namespace cropsim::sim::w4_profile_v1 {
namespace {

constexpr char scenario_format[] = "cropsim-w4-scenario-1";
constexpr char bundle_format[] = "cropsim-w4-run-1";
constexpr char profile_id[] = "twiggy-red-leaf-internode";
constexpr unsigned profile_version = 1;

[[noreturn]] void reject(const std::string& path, const std::string& message) {
  throw std::invalid_argument((path.empty() ? "/" : path) + ": " + message);
}

struct Record {
  const Json& value;
  std::string path;

  void fields(std::initializer_list<std::string_view> required,
              std::initializer_list<std::string_view> optional = {}) const {
    if (!value.is_object()) reject(path, "expected an object");
    for (const auto& key : required)
      if (!value.contains(key)) reject(path + "/" + std::string(key), "required field is missing");
    for (auto item = value.begin(); item != value.end(); ++item)
      if (std::ranges::find(required, item.key()) == required.end() &&
          std::ranges::find(optional, item.key()) == optional.end())
        reject(path + "/" + item.key(), "unknown field");
  }

  Record get(std::string_view key) const { return {value.at(key), path + "/" + std::string(key)}; }

  std::string text() const {
    if (!value.is_string()) reject(path, "expected a string");
    return value.get<std::string>();
  }

  std::uint32_t integer() const {
    if (!value.is_number_integer() || (!value.is_number_unsigned() && value.get<std::int64_t>() < 0))
      reject(path, "expected an unsigned 32-bit integer token");
    const auto number = value.get<std::uint64_t>();
    if (number > std::numeric_limits<std::uint32_t>::max())
      reject(path, "expected an unsigned 32-bit integer token");
    return static_cast<std::uint32_t>(number);
  }

  double number() const {
    if (!value.is_number()) reject(path, "expected a finite number");
    const auto number = value.get<double>();
    if (!std::isfinite(number)) reject(path, "expected a finite number");
    return number;
  }

  template <class Read> auto array(Read read) const {
    if (!value.is_array()) reject(path, "expected an array");
    std::vector<decltype(read(*this))> elements;
    elements.reserve(value.size());
    for (std::size_t i = 0; i < value.size(); ++i)
      elements.push_back(read({value[i], path + "/" + std::to_string(i)}));
    return elements;
  }
};

Json array_of(const auto& rows, auto write) {
  Json result = Json::array();
  for (const auto& row : rows) result.push_back(write(row));
  return result;
}

ProfileConfig read_config(const Record& record) {
  record.fields({"capacity_ch2o_mg", "light_mode", "maintenance_mode",
                 "quantum_efficiency_umol_co2_per_umol_photons", "convexity", "saturation_umol_co2_m2_s"});
  return {record.get("capacity_ch2o_mg").number(),
          record.get("light_mode").text(),
          record.get("maintenance_mode").text(),
          record.get("quantum_efficiency_umol_co2_per_umol_photons").number(),
          record.get("convexity").number(),
          record.get("saturation_umol_co2_m2_s").number()};
}

Json write_config(const ProfileConfig& config) {
  return {
      {"capacity_ch2o_mg", config.capacity_ch2o_mg},
      {"light_mode", config.light_mode},
      {"maintenance_mode", config.maintenance_mode},
      {"quantum_efficiency_umol_co2_per_umol_photons", config.quantum_efficiency_umol_co2_per_umol_photons},
      {"convexity", config.convexity},
      {"saturation_umol_co2_m2_s", config.saturation_umol_co2_m2_s}};
}

PatchDescriptor read_patch(const Record& record) {
  record.fields({"patch_id", "active_area_m2"});
  return {record.get("patch_id").integer(), record.get("active_area_m2").number()};
}

Json write_patch(const PatchDescriptor& patch) {
  return {{"patch_id", patch.patch_id}, {"active_area_m2", patch.active_area_m2}};
}

LeafDescriptor read_leaf(const Record& record) {
  record.fields({"id", "patches"});
  return {record.get("id").integer(), record.get("patches").array(read_patch)};
}

Json write_leaf(const LeafDescriptor& leaf) {
  return {{"id", leaf.id}, {"patches", array_of(leaf.patches, write_patch)}};
}

internode::OrganInput read_organ(const Record& record) {
  record.fields({"id", "rank", "age_degree_days", "structural_dm_mg", "maximum_structural_dm_mg",
                 "peak_age_degree_days", "end_age_degree_days", "cost_mg_ch2o_per_mg_structural_dm"});
  return {record.get("id").integer(),
          record.get("rank").integer(),
          record.get("age_degree_days").number(),
          record.get("structural_dm_mg").number(),
          record.get("maximum_structural_dm_mg").number(),
          record.get("peak_age_degree_days").number(),
          record.get("end_age_degree_days").number(),
          record.get("cost_mg_ch2o_per_mg_structural_dm").number()};
}

Json write_organ(const internode::OrganInput& organ) {
  return {{"id", organ.id},
          {"rank", organ.rank},
          {"age_degree_days", organ.age_degree_days},
          {"structural_dm_mg", organ.structural_dm_mg},
          {"maximum_structural_dm_mg", organ.maximum_structural_dm_mg},
          {"peak_age_degree_days", organ.peak_age_degree_days},
          {"end_age_degree_days", organ.end_age_degree_days},
          {"cost_mg_ch2o_per_mg_structural_dm", organ.cost_mg_ch2o_per_mg_structural_dm}};
}

InitialState read_initial(const Record& record, bool geometry) {
  if (geometry)
    record.fields({"day", "reserve_ch2o_mg", "internodes"});
  else
    record.fields({"day", "reserve_ch2o_mg", "source_leaves", "internodes"});
  return {record.get("day").integer(), record.get("reserve_ch2o_mg").number(),
          geometry ? std::vector<LeafDescriptor>{} : record.get("source_leaves").array(read_leaf),
          record.get("internodes").array(read_organ)};
}

Json write_initial(const InitialState& state, bool geometry) {
  Json result{{"day", state.day},
              {"reserve_ch2o_mg", state.reserve_ch2o_mg},
              {"internodes", array_of(state.internodes, write_organ)}};
  if (!geometry) result["source_leaves"] = array_of(state.source_leaves, write_leaf);
  return result;
}

Vec read_vec(const Record& record) {
  const auto xyz = record.array([](const Record& axis) { return axis.number(); });
  if (xyz.size() != 3) reject(record.path, "expected three vector components");
  return {xyz[0], xyz[1], xyz[2]};
}

Json write_vec(Vec value) {
  return Json::array({value.x, value.y, value.z});
}

optics::LaminaFacet read_lamina(const Record& record) {
  record.fields({"leaf_id", "facet_id", "a_m", "b_m", "c_m", "par_absorptance"});
  return {record.get("leaf_id").integer(), record.get("facet_id").integer(),
          read_vec(record.get("a_m")),     read_vec(record.get("b_m")),
          read_vec(record.get("c_m")),     record.get("par_absorptance").number()};
}

optics::OpaqueFacet read_blocker(const Record& record) {
  record.fields({"blocker_id", "a_m", "b_m", "c_m"});
  return {record.get("blocker_id").integer(), read_vec(record.get("a_m")), read_vec(record.get("b_m")),
          read_vec(record.get("c_m"))};
}

GeometrySceneInput read_scene(const Record& record) {
  record.fields({"subdivision_depth", "laminae", "blockers"});
  return {record.get("subdivision_depth").integer(), record.get("laminae").array(read_lamina),
          record.get("blockers").array(read_blocker)};
}

Json write_scene(const GeometrySceneInput& scene) {
  return {{"subdivision_depth", scene.subdivision_depth},
          {"laminae",
           array_of(scene.laminae,
                    [](const optics::LaminaFacet& facet) {
                      return Json{{"leaf_id", facet.leaf_id},    {"facet_id", facet.facet_id},
                                  {"a_m", write_vec(facet.a_m)}, {"b_m", write_vec(facet.b_m)},
                                  {"c_m", write_vec(facet.c_m)}, {"par_absorptance", facet.par_absorptance}};
                    })},
          {"blockers", array_of(scene.blockers, [](const optics::OpaqueFacet& facet) {
             return Json{{"blocker_id", facet.blocker_id},
                         {"a_m", write_vec(facet.a_m)},
                         {"b_m", write_vec(facet.b_m)},
                         {"c_m", write_vec(facet.c_m)}};
           })}};
}

optics::Beam read_beam(const Record& record) {
  record.fields({"toward_light", "normal_par_umol_photons_m2_s"});
  return {read_vec(record.get("toward_light")), record.get("normal_par_umol_photons_m2_s").number()};
}

Json write_beam(const optics::Beam& beam) {
  return {{"toward_light", write_vec(beam.toward_light)},
          {"normal_par_umol_photons_m2_s", beam.normal_par_umol_photons_m2_s}};
}

PatchInput read_patch_input(const Record& record) {
  record.fields({"leaf_id", "patch_id", "absorbed_par_umol_photons_m2_s"});
  return {record.get("leaf_id").integer(), record.get("patch_id").integer(),
          record.get("absorbed_par_umol_photons_m2_s").number()};
}

Json write_patch_input(const PatchInput& row) {
  return {{"leaf_id", row.leaf_id},
          {"patch_id", row.patch_id},
          {"absorbed_par_umol_photons_m2_s", row.absorbed_par_umol_photons_m2_s}};
}

IntervalInput read_interval(const Record& record, bool geometry) {
  if (geometry)
    record.fields({"start_hour", "end_hour", "beams"});
  else
    record.fields({"start_hour", "end_hour", "patches"});
  IntervalInput input{record.get("start_hour").number(), record.get("end_hour").number(), {}};
  if (geometry)
    input.beams = record.get("beams").array(read_beam);
  else
    input.patches = record.get("patches").array(read_patch_input);
  return input;
}

Json write_interval(const IntervalInput& interval) {
  if (interval.beams)
    return {{"start_hour", interval.start_hour},
            {"end_hour", interval.end_hour},
            {"beams", array_of(*interval.beams, write_beam)}};
  return {{"start_hour", interval.start_hour},
          {"end_hour", interval.end_hour},
          {"patches", array_of(interval.patches, write_patch_input)}};
}

DayInput read_day(const Record& record, bool geometry) {
  record.fields(
      {"day", "mean_temperature_c", "maintenance_requested_ch2o_mg", "deactivate_leaf_ids", "intervals"});
  return {record.get("day").integer(), record.get("mean_temperature_c").number(),
          record.get("maintenance_requested_ch2o_mg").number(),
          record.get("deactivate_leaf_ids").array([](const Record& id) { return id.integer(); }),
          record.get("intervals").array([geometry](const Record& interval) {
            return read_interval(interval, geometry);
          })};
}

Json write_day(const DayInput& day) {
  return {{"day", day.day},
          {"mean_temperature_c", day.mean_temperature_c},
          {"maintenance_requested_ch2o_mg", day.maintenance_requested_ch2o_mg},
          {"deactivate_leaf_ids", day.deactivate_leaf_ids},
          {"intervals", array_of(day.intervals, write_interval)}};
}

Json write_scenario(const Scenario& scenario) {
  // Scenario records retain author order to keep every provenance pointer valid.
  Json result{{"format", scenario_format},
              {"model_profile", {{"id", profile_id}, {"version", profile_version}}},
              {"parameter_context", scenario.parameter_context},
              {"provenance", scenario.provenance},
              {"config", write_config(scenario.config)},
              {"initial", write_initial(scenario.initial, scenario.light_scene.has_value())},
              {"days", array_of(scenario.days, write_day)}};
  if (scenario.light_scene) result["light_scene"] = write_scene(*scenario.light_scene);
  return result;
}

Json write_state(const State& state) {
  return {{"day", state.day},
          {"reserve_ch2o_mg", state.reserve_ch2o_mg},
          {"source_leaves", array_of(state.source_leaves,
                                     [](const SourceLeaf& leaf) {
                                       auto row = write_leaf(leaf);
                                       row["active"] = leaf.active;
                                       return row;
                                     })},
          {"internodes", array_of(state.internodes, write_organ)},
          {"cumulative_gross_ch2o_mg", state.cumulative_gross_ch2o_mg},
          {"cumulative_maintenance_paid_ch2o_mg", state.cumulative_maintenance_paid_ch2o_mg},
          {"cumulative_maintenance_unpaid_ch2o_mg", state.cumulative_maintenance_unpaid_ch2o_mg},
          {"cumulative_allocation_ch2o_mg", state.cumulative_allocation_ch2o_mg}};
}

Json write_patch_result(const PatchResult& patch) {
  auto row = write_patch_input(patch);
  row["active_area_m2"] = patch.active_area_m2;
  const auto& leaf = patch.leaf;
  row["potential_umol_co2_m2_s"] = leaf.potential_umol_co2_m2_s;
  row["adjusted_umol_co2_m2_s"] = leaf.adjusted_umol_co2_m2_s;
  row["assimilated_co2_umol"] = leaf.assimilated_co2_umol;
  row["assimilated_co2_mg"] = leaf.assimilated_co2_mg;
  row["gross_ch2o_mg"] = leaf.gross_ch2o_mg;
  return row;
}

Json write_interval_result(const IntervalResult& interval) {
  return {{"start_hour", interval.start_hour},
          {"end_hour", interval.end_hour},
          {"duration_hours", interval.duration_hours},
          {"patches", array_of(interval.patches, write_patch_result)}};
}

Json write_organ_result(const internode::OrganResult& organ) {
  return {{"id", organ.id},
          {"rank", organ.rank},
          {"age_degree_days", organ.age_degree_days},
          {"opening_potential_dm_mg", organ.opening_potential_dm_mg},
          {"closing_potential_dm_mg", organ.closing_potential_dm_mg},
          {"potential_increment_dm_mg", organ.potential_increment_dm_mg},
          {"eligible_growth_dm_mg", organ.eligible_growth_dm_mg},
          {"demand_ch2o_mg", organ.demand_ch2o_mg},
          {"allocation_ch2o_mg", organ.allocation_ch2o_mg},
          {"structural_gain_dm_mg", organ.structural_gain_dm_mg},
          {"structural_dm_mg", organ.structural_dm_mg},
          {"length_m", organ.length_m},
          {"diameter_m", organ.diameter_m}};
}

Json write_diagnostics(const DayDiagnostics& day) {
  return {{"day", day.day},
          {"deactivate_leaf_ids", day.deactivate_leaf_ids},
          {"deactivated_area_m2", day.deactivated_area_m2},
          {"opening_reserve_ch2o_mg", day.opening_reserve_ch2o_mg},
          {"capacity_ch2o_mg", day.capacity_ch2o_mg},
          {"remaining_photosynthesis_fraction", day.remaining_photosynthesis_fraction},
          {"intervals", array_of(day.intervals, write_interval_result)},
          {"gross_ch2o_mg", day.gross_ch2o_mg},
          {"maintenance_requested_ch2o_mg", day.maintenance_requested_ch2o_mg},
          {"maintenance_paid_ch2o_mg", day.maintenance_paid_ch2o_mg},
          {"maintenance_unpaid_ch2o_mg", day.maintenance_unpaid_ch2o_mg},
          {"net_input_ch2o_mg", day.net_input_ch2o_mg},
          {"organs", array_of(day.organs, write_organ_result)},
          {"total_demand_ch2o_mg", day.total_demand_ch2o_mg},
          {"total_allocation_ch2o_mg", day.total_allocation_ch2o_mg},
          {"closing_reserve_ch2o_mg", day.closing_reserve_ch2o_mg},
          {"reserve_exhaustion_roundoff_ch2o_mg", day.reserve_exhaustion_roundoff_ch2o_mg}};
}

void require_provenance(const Record& node, const Json& provenance, std::string confidence = {}) {
  const auto entry = provenance.find(node.path);
  if (entry != provenance.end()) confidence = entry->at("confidence").get<std::string>();
  if (node.value.is_number() && (confidence.empty() || confidence == "?" || confidence == "[?]"))
    reject(node.path, "required numeric input lacks resolved provenance");
  if (node.value.is_array())
    for (std::size_t i = 0; i < node.value.size(); ++i)
      require_provenance({node.value[i], node.path + "/" + std::to_string(i)}, provenance, confidence);
  if (node.value.is_object())
    for (auto item = node.value.begin(); item != node.value.end(); ++item)
      require_provenance({item.value(), node.path + "/" + item.key()}, provenance, confidence);
}

} // namespace

namespace detail {

void validate_provenance(const Scenario& scenario) {
  if (!scenario.provenance.is_object()) reject("/provenance", "expected an object");
  const auto document = write_scenario(scenario);
  const std::set<std::string> flags{"M", "D", "E", "?", "[M]", "[D]", "[E]", "[?]"};
  for (auto item = scenario.provenance.begin(); item != scenario.provenance.end(); ++item) {
    const Record record{item.value(), "/provenance entry " + item.key()};
    if (item.key().empty() || item.key().front() != '/')
      reject(record.path, "expected an absolute JSON Pointer");
    try {
      document.at(Json::json_pointer(item.key()));
    } catch (const Json::exception&) {
      reject(record.path, "pointer does not address a scenario field");
    }
    record.fields({"origin", "confidence", "units", "description"});
    for (const auto field : {"origin", "units", "description"})
      if (record.get(field).text().find_first_not_of(" \t\n\r") == std::string::npos)
        reject(record.path + "/" + field, "expected nonempty provenance text");
    if (!flags.contains(record.get("confidence").text()))
      reject(record.path, "unknown provenance confidence");
  }
  for (const auto field : {"config", "initial", "days"})
    require_provenance({document.at(field), "/" + std::string(field)}, scenario.provenance);
  if (scenario.light_scene)
    require_provenance({document.at("light_scene"), "/light_scene"}, scenario.provenance);
}

} // namespace detail

Scenario parse_scenario(const Json& document) {
  const Record root{document, ""};
  root.fields({"format", "model_profile", "parameter_context", "provenance", "config", "initial", "days"},
              {"light_scene"});
  if (root.get("format").text() != scenario_format) reject("/format", "unsupported W4 scenario format");
  const auto profile = root.get("model_profile");
  profile.fields({"id", "version"});
  if (profile.get("id").text() != profile_id || profile.get("version").integer() != profile_version)
    reject(profile.path, "unsupported W4 model profile");
  const auto config = read_config(root.get("config"));
  const bool geometry = config.light_mode == "geometry-resolved-direct";
  if (geometry != document.contains("light_scene"))
    reject("/light_scene", "light_scene is required only for geometry-resolved-direct mode");
  Scenario scenario{
      root.get("parameter_context").text(), root.get("provenance").value, config,
      read_initial(root.get("initial"), geometry),
      root.get("days").array([geometry](const Record& day) { return read_day(day, geometry); })};
  if (geometry) scenario.light_scene = read_scene(root.get("light_scene"));
  initialize(scenario);
  return scenario;
}

Json make_bundle(const Scenario& scenario, const RunResult& result) {
  if (result.snapshots.empty() || result.snapshots.front().day != 0 ||
      result.snapshots.size() - 1 != result.days.size() ||
      result.snapshots.back().day != result.days.size() || result.days.size() > scenario.days.size())
    reject("/snapshots", "expected an accepted contiguous prefix");
  if (scenario.light_scene.has_value() != result.light_scene.has_value())
    reject("/light_geometry", "run result and scenario must use the same light mode");
  Json bundle{
      {"format", bundle_format},
      {"scenario", write_scenario(scenario)},
      {"committed_day", result.snapshots.back().day},
      {"snapshots", array_of(result.snapshots, write_state)},
      {"days", array_of(result.days, write_diagnostics)},
      {"closing_state", write_state(result.snapshots.back())},
      {"implementation",
       {{"profile_revision", profile_version}, {"build", Json::parse(foundation::build_info_json())}}}};
  if (result.light_scene) {
    const auto& scene = *result.light_scene;
    bundle["light_geometry"] = {{"provider_version", 1},
                                {"hit_resolution_m", scene.hit_resolution_m()},
                                {"patches", array_of(scene.patches(), [](const optics::Patch& patch) {
                                   return Json{{"leaf_id", patch.leaf_id},
                                               {"patch_id", patch.patch_id},
                                               {"facet_id", patch.facet_id},
                                               {"child_path", patch.child_path},
                                               {"active_area_m2", patch.active_area_m2}};
                                 })}};
  }
  return bundle;
}

RunResult resume_to(const Json& bundle, unsigned target_day) {
  const Record root{bundle, ""};
  root.fields({"format", "scenario", "committed_day", "snapshots", "days", "closing_state", "implementation"},
              {"daily_hashes", "light_geometry"});
  if (root.get("format").text() != bundle_format) reject("/format", "unsupported W4 run format");
  const auto implementation = root.get("implementation");
  implementation.fields({"profile_revision", "build"});
  if (implementation.get("profile_revision").integer() != profile_version)
    reject(implementation.path, "incompatible W4 implementation");
  const auto build = implementation.get("build");
  if (!build.value.is_object()) reject(build.path, "expected build identification");
  for (const auto field : {"core_version", "git_hash", "compiler", "build_type"}) {
    if (!build.value.contains(field))
      reject(build.path + "/" + field, "required build identifier is missing");
    const auto identifier = build.get(field);
    if (identifier.text().find_first_not_of(" \t\r\n") == std::string::npos)
      reject(identifier.path, "expected nonempty build identifier");
  }
  const auto committed = root.get("committed_day").integer();
  const auto scenario = parse_scenario(root.get("scenario").value);
  if (target_day < committed || target_day > scenario.days.size())
    reject("/committed_day", "require committed day <= target <= forcing horizon");

  auto prefix = run_to(scenario, committed);
  const auto replay = make_bundle(scenario, prefix);
  for (const auto field : {"snapshots", "days", "closing_state"})
    if (bundle.at(field).dump() != replay.at(field).dump())
      reject("/" + std::string(field), "stored record differs from canonical W4 replay");
  if (bundle.contains("light_geometry") != replay.contains("light_geometry") ||
      (bundle.contains("light_geometry") &&
       bundle.at("light_geometry").dump() != replay.at("light_geometry").dump()))
    reject("/light_geometry", "stored mapping differs from canonical optical replay");
  if (bundle.contains("daily_hashes")) {
    const auto expected =
        array_of(replay.at("snapshots"), [](const Json& state) { return Json(hash128(state.dump())); });
    if (bundle.at("daily_hashes").dump() != expected.dump())
      reject("/daily_hashes", "stored hashes differ from canonical W4 replay");
  }
  if (target_day == committed) return prefix;
  return run_to(scenario, target_day);
}

} // namespace cropsim::sim::w4_profile_v1
