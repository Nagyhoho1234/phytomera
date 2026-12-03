#include <algorithm>
#include <cmath>
#include <initializer_list>
#include <limits>
#include <set>
#include <stdexcept>
#include <string_view>

#include "cropsim/foundation/build_info.hpp"
#include "cropsim/sim/w4_plant.hpp"
#include "w4_controlled_detail.hpp"

namespace cropsim::sim::w4_plant_v1 {
namespace detail {
double stem_length_m(const OrganRecord&);
double stem_diameter_m(const OrganRecord&);
} // namespace detail
namespace {

constexpr char scenario_format[] = "cropsim-w4-plant-scenario-1";
constexpr char run_format[] = "cropsim-w4-plant-run-1";
constexpr char profile_id[] = "twiggy-red-determinate-inventory";
constexpr unsigned profile_version = 1;

[[noreturn]] void reject(const std::string& path, const std::string& message) {
  throw std::invalid_argument((path.empty() ? "/" : path) + ": " + message);
}

struct Record {
  const Json& value;
  std::string path;

  void fields(std::initializer_list<std::string_view> required,
              std::initializer_list<std::string_view> optional = {}) const {
    if (!value.is_object()) reject(path, "expected object");
    for (const auto& key : required)
      if (!value.contains(key)) reject(path + "/" + std::string(key), "required field is missing");
    for (auto item = value.begin(); item != value.end(); ++item)
      if (std::ranges::find(required, item.key()) == required.end() &&
          std::ranges::find(optional, item.key()) == optional.end())
        reject(path + "/" + item.key(), "unknown field");
  }

  Record get(std::string_view key) const { return {value.at(key), path + "/" + std::string(key)}; }

  std::string text() const {
    if (!value.is_string()) reject(path, "expected string");
    return value.get<std::string>();
  }

  std::uint32_t integer() const {
    if (!value.is_number_integer() || (!value.is_number_unsigned() && value.get<std::int64_t>() < 0))
      reject(path, "expected unsigned 32-bit integer token");
    const auto number = value.get<std::uint64_t>();
    if (number > std::numeric_limits<std::uint32_t>::max()) reject(path, "unsigned 32-bit integer overflows");
    return static_cast<std::uint32_t>(number);
  }

  double number() const {
    if (!value.is_number()) reject(path, "expected finite number");
    const auto number = value.get<double>();
    if (!std::isfinite(number)) reject(path, "expected finite number");
    return number;
  }

  template <class Read> auto array(Read read) const {
    if (!value.is_array()) reject(path, "expected array");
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

const char* light_name(LightMode mode) {
  return mode == LightMode::geometry_resolved_direct ? "geometry-resolved-direct" : "prescribed-absorbed";
}

const char* organ_name(OrganKind kind) {
  switch (kind) {
  case OrganKind::root:
    return "root";
  case OrganKind::internode:
    return "internode";
  case OrganKind::cotyledon:
    return "cotyledon";
  case OrganKind::leaf:
    return "leaf";
  case OrganKind::truss_support:
    return "truss_support";
  case OrganKind::fruit:
    return "fruit";
  }
  throw std::invalid_argument("unknown plant organ kind");
}

const char* event_name(EventKind kind) {
  switch (kind) {
  case EventKind::prune_leaf:
    return "prune_leaf";
  case EventKind::thin_fruit:
    return "thin_fruit";
  case EventKind::harvest_ripe_fruit:
    return "harvest_ripe_fruit";
  case EventKind::natural_shedding:
    return "natural_shedding";
  case EventKind::birth:
    return "birth";
  case EventKind::fruit_set:
    return "fruit_set";
  case EventKind::ripe:
    return "ripe";
  }
  throw std::invalid_argument("unknown plant event kind");
}

EventInput read_event(const Record& record) {
  record.fields({"kind", "organ_id"});
  const auto name = record.get("kind").text();
  for (const auto kind : {EventKind::prune_leaf, EventKind::thin_fruit, EventKind::harvest_ripe_fruit})
    if (name == event_name(kind)) return {kind, record.get("organ_id").integer()};
  reject(record.path + "/kind", "unsupported opening management event");
}

Json write_event(const EventInput& event) {
  return {{"kind", event_name(event.kind)}, {"organ_id", event.organ_id}};
}

optics::Beam read_beam(const Record& record) {
  record.fields({"toward_light", "normal_par_umol_photons_m2_s"});
  const auto direction = record.get("toward_light").array([](const Record& part) { return part.number(); });
  if (direction.size() != 3 || (direction[0] == 0.0 && direction[1] == 0.0 && direction[2] == 0.0))
    reject(record.path + "/toward_light", "expected three components of a nonzero vector");
  const double irradiance = record.get("normal_par_umol_photons_m2_s").number();
  if (irradiance < 0.0) reject(record.path + "/normal_par_umol_photons_m2_s", "expected nonnegative PAR");
  return {{direction[0], direction[1], direction[2]}, irradiance};
}

Json write_beam(const optics::Beam& beam) {
  const auto d = beam.toward_light;
  return {{"toward_light", Json::array({d.x, d.y, d.z})},
          {"normal_par_umol_photons_m2_s", beam.normal_par_umol_photons_m2_s}};
}

PatchInput read_patch(const Record& record) {
  record.fields(
      {"leaf_id", "patch_id", "facet_id", "child_path", "active_area_m2", "absorbed_par_umol_photons_m2_s"});
  return {record.get("leaf_id").integer(),       record.get("patch_id").integer(),
          record.get("facet_id").integer(),      record.get("child_path").integer(),
          record.get("active_area_m2").number(), record.get("absorbed_par_umol_photons_m2_s").number()};
}

Json write_patch(const PatchInput& row) {
  return {{"leaf_id", row.leaf_id},
          {"patch_id", row.patch_id},
          {"facet_id", row.facet_id},
          {"child_path", row.child_path},
          {"active_area_m2", row.active_area_m2},
          {"absorbed_par_umol_photons_m2_s", row.absorbed_par_umol_photons_m2_s}};
}

IntervalInput read_interval(const Record& record, LightMode mode) {
  const bool geometry = mode == LightMode::geometry_resolved_direct;
  record.fields({"start_hour", "end_hour", geometry ? "beams" : "patches"});
  return {record.get("start_hour").number(), record.get("end_hour").number(),
          geometry ? record.get("beams").array(read_beam) : std::vector<optics::Beam>{},
          geometry ? std::vector<PatchInput>{} : record.get("patches").array(read_patch)};
}

Json write_interval(const IntervalInput& interval, LightMode mode) {
  Json result{{"start_hour", interval.start_hour}, {"end_hour", interval.end_hour}};
  if (mode == LightMode::geometry_resolved_direct)
    result["beams"] = array_of(interval.beams, write_beam);
  else
    result["patches"] = array_of(interval.patches, write_patch);
  return result;
}

DayInput read_day(const Record& record, LightMode mode) {
  record.fields({"day", "mean_temperature_c", "events", "intervals"});
  return {record.get("day").integer(), record.get("mean_temperature_c").number(),
          record.get("events").array(read_event),
          record.get("intervals").array([mode](const Record& interval) {
            return read_interval(interval, mode);
          })};
}

Json write_scenario(const Scenario& scenario) {
  return {{"format", scenario_format},
          {"model_profile", {{"id", profile_id}, {"version", profile_version}}},
          {"parameter_set", scenario.parameter_set},
          {"initial",
           {{"reserve_ch2o_mg", scenario.initial.reserve_ch2o_mg},
            {"relative_growth_rates_per_day", scenario.initial.relative_growth_rates_per_day},
            {"light_mode", light_name(scenario.config.light_mode)},
            {"subdivision_depth", scenario.config.subdivision_depth},
            {"par_absorptance", scenario.config.par_absorptance}}},
          {"days", array_of(scenario.days,
                            [&](const DayInput& day) {
                              return Json{
                                  {"day", day.day},
                                  {"mean_temperature_c", day.mean_temperature_c},
                                  {"events", array_of(day.events, write_event)},
                                  {"intervals", array_of(day.intervals, [&](const IntervalInput& interval) {
                                     return write_interval(interval, scenario.config.light_mode);
                                   })}};
                            })},
          {"provenance", scenario.provenance}};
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

void validate_provenance(const Json& document, const Json& provenance) {
  if (!provenance.is_object()) reject("/provenance", "expected object");
  const std::set<std::string> flags{"M", "D", "E", "?", "[M]", "[D]", "[E]", "[?]"};
  for (auto item = provenance.begin(); item != provenance.end(); ++item) {
    const Record record{item.value(), "/provenance entry " + item.key()};
    if (item.key().empty() || item.key().front() != '/')
      reject(record.path, "expected absolute JSON Pointer");
    try {
      document.at(Json::json_pointer(item.key()));
    } catch (const Json::exception&) {
      reject(record.path, "pointer does not address a scenario field");
    }
    record.fields({"origin", "confidence", "units", "description"});
    for (const auto field : {"origin", "units", "description"})
      if (record.get(field).text().find_first_not_of(" \t\r\n") == std::string::npos)
        reject(record.path, "expected nonempty provenance text");
    if (!flags.contains(record.get("confidence").text()))
      reject(record.path, "unknown provenance confidence");
  }
  for (const auto field : {"initial", "days"})
    require_provenance({document.at(field), "/" + std::string(field)}, provenance);
}

void defaults_provenance(Scenario& scenario, const Json& initial) {
  const std::pair<const char*, const char*> defaults[] = {{"reserve_ch2o_mg", "mg CH2O"},
                                                          {"relative_growth_rates_per_day", "day^-1"},
                                                          {"light_mode", "dimensionless discriminator"},
                                                          {"subdivision_depth", "integer depth"},
                                                          {"par_absorptance", "dimensionless fraction"}};
  for (const auto& [key, units] : defaults)
    if (!initial.contains(key))
      scenario.provenance["/initial/" + std::string(key)] = {
          {"origin", "W4_FULL_PLANT_CONTRACT.md named transplant and reference optics"},
          {"confidence", "D"},
          {"units", units},
          {"description", "Resolved from twiggy35-inventory-v1."}};
}

Json structure(const StructuralMass& mass) {
  return {{"root_dm_mg", mass.root_dm_mg},
          {"stem_dm_mg", mass.stem_dm_mg},
          {"leaf_dm_mg", mass.leaf_dm_mg},
          {"truss_support_dm_mg", mass.truss_support_dm_mg},
          {"fruit_dm_mg", mass.fruit_dm_mg}};
}

Json exported(const ExportMass& amount) {
  return {{"structure", structure(amount.structure)}, {"reserve_ch2o_mg", amount.reserve_ch2o_mg}};
}

Json write_ledger(const Ledger& ledger) {
  return {{"gross_ch2o_mg", ledger.gross_ch2o_mg},
          {"maintenance_paid_ch2o_mg", ledger.maintenance_paid_ch2o_mg},
          {"maintenance_unpaid_ch2o_mg", ledger.maintenance_unpaid_ch2o_mg},
          {"allocation_ch2o_mg", ledger.allocation_ch2o_mg},
          {"structural_gain", structure(ledger.structural_gain)},
          {"harvest", exported(ledger.harvest)},
          {"management", exported(ledger.management)},
          {"shedding", exported(ledger.shedding)}};
}

Json leaf_tissues(const OrganRecord& organ) {
  const double mass = organ.structural_dm_mg;
  if (organ.kind == OrganKind::cotyledon)
    return {{"petiole_dm_mg", 0.05 * mass},
            {"rachis_dm_mg", 0.0},
            {"petiolules_dm_mg", 0.0},
            {"blade_dm_mg", 0.95 * mass}};
  if (organ.kind != OrganKind::leaf) return nullptr;
  if (organ.axis_id == 0 && organ.rank == 1)
    return {{"petiole_dm_mg", 0.13 * mass},
            {"rachis_dm_mg", 0.0},
            {"petiolules_dm_mg", 0.06 * mass},
            {"blade_dm_mg", 0.81 * mass}};
  return {{"petiole_dm_mg", 0.10 * mass},
          {"rachis_dm_mg", 0.145 * mass},
          {"petiolules_dm_mg", 0.005 * mass},
          {"blade_dm_mg", 0.75 * mass}};
}

Json write_organ(const OrganRecord& organ) {
  Json curve = nullptr;
  if (organ.curve)
    curve = {{"maximum_structural_dm_mg", organ.curve->maximum_structural_dm_mg},
             {"peak_age_degree_days", organ.curve->peak_age_degree_days},
             {"end_age_degree_days", organ.curve->end_age_degree_days}};
  return {{"id", organ.id},
          {"parent_id", organ.parent_id},
          {"axis_id", organ.axis_id},
          {"rank", organ.rank},
          {"slot", organ.slot},
          {"kind", organ_name(organ.kind)},
          {"birth_day", organ.birth_day},
          {"age_degree_days", organ.age_degree_days},
          {"structural_dm_mg", organ.structural_dm_mg},
          {"curve", curve},
          {"attached", organ.attached},
          {"ripe", organ.ripe},
          {"removal_day", organ.removal_day ? Json(*organ.removal_day) : Json(nullptr)},
          {"exported_structural_dm_mg", organ.exported_structural_dm_mg},
          {"intrinsic_lamina_area_m2", intrinsic_lamina_area_m2(organ)},
          {"leaf_tissues", leaf_tissues(organ)},
          {"stem_length_m", detail::stem_length_m(organ)},
          {"stem_diameter_m", detail::stem_diameter_m(organ)}};
}

Json write_state(const State& state) {
  return {{"day", state.day},
          {"plant_age_degree_days", state.plant_age_degree_days},
          {"reserve_ch2o_mg", state.reserve_ch2o_mg},
          {"organs", array_of(state.organs, write_organ)},
          {"axes", array_of(state.axes,
                            [](const AxisCursor& axis) {
                              return Json{{"axis_id", axis.axis_id},
                                          {"attachment_id", axis.attachment_id},
                                          {"largest_rank", axis.largest_rank}};
                            })},
          {"trusses", array_of(state.trusses,
                               [](const TrussCursor& truss) {
                                 return Json{{"truss_id", truss.truss_id},
                                             {"issued_fruit_slots", truss.issued_fruit_slots}};
                               })},
          {"relative_growth_rates_per_day", state.relative_growth_rates_per_day},
          {"cumulative", write_ledger(state.cumulative)}};
}

Json write_patch_result(const PatchResult& patch) {
  auto row = write_patch(patch);
  row["potential_umol_co2_m2_s"] = patch.leaf.potential_umol_co2_m2_s;
  row["adjusted_umol_co2_m2_s"] = patch.leaf.adjusted_umol_co2_m2_s;
  row["assimilated_co2_umol"] = patch.leaf.assimilated_co2_umol;
  row["assimilated_co2_mg"] = patch.leaf.assimilated_co2_mg;
  row["gross_ch2o_mg"] = patch.leaf.gross_ch2o_mg;
  return row;
}

Json write_diagnostics(const DayDiagnostics& day) {
  return {{"day", day.day},
          {"thermal_increment_degree_days", day.thermal_increment_degree_days},
          {"opening_reserve_ch2o_mg", day.opening_reserve_ch2o_mg},
          {"post_management_reserve_ch2o_mg", day.post_management_reserve_ch2o_mg},
          {"capacity_ch2o_mg", day.capacity_ch2o_mg},
          {"remaining_photosynthesis_fraction", day.remaining_photosynthesis_fraction},
          {"opening_lamina_area_m2", day.opening_lamina_area_m2},
          {"hit_resolution_m", day.hit_resolution_m},
          {"opening_patches", array_of(day.opening_patches,
                                       [](const optics::Patch& patch) {
                                         return Json{{"leaf_id", patch.leaf_id},
                                                     {"patch_id", patch.patch_id},
                                                     {"facet_id", patch.facet_id},
                                                     {"child_path", patch.child_path},
                                                     {"active_area_m2", patch.active_area_m2}};
                                       })},
          {"intervals", array_of(day.intervals,
                                 [](const IntervalResult& interval) {
                                   return Json{{"start_hour", interval.start_hour},
                                               {"end_hour", interval.end_hour},
                                               {"duration_hours", interval.duration_hours},
                                               {"patches", array_of(interval.patches, write_patch_result)}};
                                 })},
          {"events", array_of(day.events,
                              [](const EventResult& event) {
                                auto row = write_event(event);
                                row["exported_structural_dm_mg"] = event.exported_structural_dm_mg;
                                row["exported_reserve_ch2o_mg"] = event.exported_reserve_ch2o_mg;
                                return row;
                              })},
          {"growth", array_of(day.growth,
                              [](const OrganGrowth& row) {
                                return Json{{"organ_id", row.organ_id},
                                            {"opening_potential_dm_mg", row.opening_potential_dm_mg},
                                            {"closing_potential_dm_mg", row.closing_potential_dm_mg},
                                            {"eligible_gain_dm_mg", row.eligible_gain_dm_mg},
                                            {"demand_ch2o_mg", row.demand_ch2o_mg},
                                            {"allocation_ch2o_mg", row.allocation_ch2o_mg},
                                            {"structural_gain_dm_mg", row.structural_gain_dm_mg}};
                              })},
          {"gross_ch2o_mg", day.gross_ch2o_mg},
          {"maintenance_requested_ch2o_mg", day.maintenance_requested_ch2o_mg},
          {"maintenance_paid_ch2o_mg", day.maintenance_paid_ch2o_mg},
          {"maintenance_unpaid_ch2o_mg", day.maintenance_unpaid_ch2o_mg},
          {"net_input_ch2o_mg", day.net_input_ch2o_mg},
          {"total_demand_ch2o_mg", day.total_demand_ch2o_mg},
          {"total_allocation_ch2o_mg", day.total_allocation_ch2o_mg},
          {"pre_shedding_reserve_ch2o_mg", day.pre_shedding_reserve_ch2o_mg},
          {"reserve_exhaustion_roundoff_ch2o_mg", day.reserve_exhaustion_roundoff_ch2o_mg},
          {"closing_reserve_ch2o_mg", day.closing_reserve_ch2o_mg},
          {"relative_growth_rate_per_day", day.relative_growth_rate_per_day},
          {"ledger", write_ledger(day.ledger)}};
}

Json resolved_parameters(const Scenario& scenario) {
  // The grouping and provenance describe the exact bounded reference vector.
  return {
      {"id", scenario.parameter_set},
      {"source", "leaf-only"},
      {"optics",
       {{"mode", light_name(scenario.config.light_mode)},
        {"subdivision_depth", scenario.config.subdivision_depth},
        {"par_absorptance", scenario.config.par_absorptance},
        {"scene", "equivalent rectangular one-sided laminae"},
        {"confidence", "D"}}},
      {"temperature_base_c", 5.7},
      {"appearance",
       {{"main_quadratic", -2.41e-5},
        {"main_linear", 0.047},
        {"main_intercept", -12.53},
        {"main_count_cap", 10},
        {"branch_linear", 0.0097},
        {"branch_intercept", -5.82},
        {"branch_gate_degree_days", 603},
        {"branch_count_cap", 4},
        {"branch_main_ranks", Json::array({1, 2, 7})},
        {"confidence", "D"},
        {"origin", "AS Table S2 and BS Eqs. 5-6; W4 signed magnitude convention"},
        {"units", "Thermal clock in degree-days, rank and axis counts dimensionless"}}},
      {"curves",
       {{"fields", Json::array({"maximum_structural_dm_mg", "peak_age_degree_days", "end_age_degree_days"})},
        {"internode_main", Json::array({203, 228, 513})},
        {"internode_branch", Json::array({81.2, 228, 513})},
        {"leaf_main", Json::array({547, 271, 464})},
        {"leaf_first", Json::array({111, 15, 298})},
        {"leaf_branch", Json::array({111, 271, 464})},
        {"truss", Json::array({488, 0, 400})},
        {"fruit", Json::array({1060, 149, 481})},
        {"origin", "A pp. 5,8,11 and AS pp. 3,5-6,8"},
        {"confidence", "M printed values; D reuse within fixed organ classes"}}},
      {"cost_mg_ch2o_per_mg_structural_dm",
       {{"leaf", 1.39},
        {"stem", 1.45},
        {"root", 1.39},
        {"fruit", 1.37},
        {"origin", "AS p. 7 and A p. 5"},
        {"confidence", "M; support as stem and cotyledon as leaf D"}}},
      {"maintenance_at_25c_mg_ch2o_per_mg_structural_dm_day",
       {{"leaf", 0.03},
        {"stem", 0.015},
        {"root", 0.01},
        {"fruit", 0.01},
        {"q10", 2},
        {"relative_growth_activity_coefficient", 33},
        {"history_days", 5},
        {"origin", "A p. 5, AS p. 7 and BS p. 4 Eq. 10"},
        {"confidence", "M; history initialization D"}}},
      {"leaf_response",
       {{"quantum_efficiency_umol_co2_per_umol_photons", 0.06},
        {"convexity", 0.7},
        {"saturation_umol_co2_m2_s", 27},
        {"co2_mg_per_umol", 0.044010},
        {"ch2o_mg_per_co2_mg", 0.682},
        {"origin", "A pp. 5-7 and BS pp. 4-5"},
        {"confidence", "M"}}},
      {"fruit_clock",
       {{"first_set_degree_days", 204.8177},
        {"set_interval_degree_days", 42.4},
        {"ripe_degree_days", 607},
        {"slots_per_truss", 8},
        {"origin", "AS p. 6 and A pp. 4,10"},
        {"confidence", "M"}}},
      {"root_vegetative_potential_fraction", 0.1},
      {"buffer_capacity_mg_ch2o_per_mg_structure", 0.2},
      {"feedback_threshold_ratios", Json::array({0.7, 1.3})},
      {"intrinsic_sla_mm2_per_mg", 21.72114},
      {"stock_and_area_basis",
       {{"density_plants_per_m2", 35},
        {"opening_plant_age_degree_days", 390},
        {"opening_shoot_structural_dm_mg", 148.715},
        {"origin", "AS p. 8 S3; AS p. 1 and p. 6 root fraction; BS pp. 6,9 and Eq. 20"},
        {"confidence", "M stock example, root fraction and SLA relation; D named initialization, reserve "
                       "basis and leaf area extension"},
        {"root_rule", "one ninth of potential shoot vegetative gain; excludes truss support and fruit"},
        {"capacity_rule", "operational structural-only denominator at 1 mg CH2O per mg structural DM"},
        {"area_rule", "intrinsic one-sided lamina area; whole leaf structural mass used once"}}},
      {"equivalent_leaf_geometry",
       {{"main_first_azimuth_deg", 90},
        {"phyllotaxis_deg", 137},
        {"branch_inclination_to_vertical_deg", 30},
        {"cotyledon_azimuth_deg", Json::array({0, 180})},
        {"foliage_inclination_to_vertical_deg", Json::array({90, 90, 70})},
        {"rectangle_aspect", Json::array({5, 1, 2})},
        {"class_order", Json::array({"cotyledon", "main rank 1", "other"})},
        {"origin", "A pp. 3,5-6 and AS pp. 2-5"},
        {"confidence", "M reported architectural angles and leaflet aspect; D equivalent rectangles and "
                       "explicit orientation"}}},
      {"stem_allometry",
       {{"length_pair_mm", Json::array({Json::array({5.07, 0.24}), Json::array({12.85, 0.21})})},
        {"diameter_pair_mm", Json::array({4.85, 0.11})},
        {"length_classes", Json::array({"main ranks 0 to 5", "higher main ranks and branch stems"})},
        {"origin", "A p. 11 and admitted W4 internode normalization"},
        {"confidence", "M fitted numerical pairs; D millimetre normalization and class extension"}}},
      {"leaf_tissue_fraction",
       {{"tissue_order", Json::array({"petiole", "rachis", "petiolules", "blade"})},
        {"cotyledon", Json::array({0.05, 0.0, 0.0, 0.95})},
        {"main_rank_one", Json::array({0.13, 0.0, 0.06, 0.81})},
        {"other", Json::array({0.10, 0.145, 0.005, 0.75})},
        {"origin", "AS pp. 4-5"},
        {"confidence", "M reported fractions; D other class extended to branch leaves"}}},
      {"leaf_shedding",
       {{"strict_age_degree_days", 400},
        {"strict_absorbed_par_umol_photons_m2_s", 2},
        {"origin", "A p. 11 and B p. 4; strict inequality and averaging D"}}},
      {"design_provenance", "W4_FULL_PLANT_CONTRACT.md and W4_FULL_PLANT_ADMISSION.md"}};
}

} // namespace

namespace detail {

Json state_json(const State& state) { return write_state(state); }
Json diagnostics_json(const DayDiagnostics& day) { return write_diagnostics(day); }
Json resolved_parameters_json(const Scenario& scenario) { return resolved_parameters(scenario); }

} // namespace detail

Scenario parse_scenario(const Json& document) {
  const Record root{document, ""};
  root.fields({"format", "model_profile", "parameter_set", "initial", "days", "provenance"});
  if (root.get("format").text() != scenario_format) reject("/format", "unsupported W4 plant scenario format");
  const auto profile = root.get("model_profile");
  profile.fields({"id", "version"});
  if (profile.get("id").text() != profile_id || profile.get("version").integer() != profile_version)
    reject(profile.path, "unsupported W4 plant profile");
  Scenario scenario;
  scenario.parameter_set = root.get("parameter_set").text();
  scenario.provenance = root.get("provenance").value;
  validate_provenance(document, scenario.provenance);
  const auto initial = root.get("initial");
  initial.fields({}, {"reserve_ch2o_mg", "relative_growth_rates_per_day", "light_mode", "subdivision_depth",
                      "par_absorptance"});
  if (initial.value.contains("reserve_ch2o_mg"))
    scenario.initial.reserve_ch2o_mg = initial.get("reserve_ch2o_mg").number();
  if (initial.value.contains("relative_growth_rates_per_day")) {
    const auto history =
        initial.get("relative_growth_rates_per_day").array([](const Record& rate) { return rate.number(); });
    if (history.size() != scenario.initial.relative_growth_rates_per_day.size())
      reject("/initial/relative_growth_rates_per_day", "expected five chronological rates");
    std::ranges::copy(history, scenario.initial.relative_growth_rates_per_day.begin());
  }
  if (initial.value.contains("light_mode")) {
    const auto mode = initial.get("light_mode").text();
    if (mode == light_name(LightMode::prescribed_absorbed))
      scenario.config.light_mode = LightMode::prescribed_absorbed;
    else if (mode != light_name(LightMode::geometry_resolved_direct))
      reject("/initial/light_mode", "unsupported light mode");
  }
  if (initial.value.contains("subdivision_depth"))
    scenario.config.subdivision_depth = initial.get("subdivision_depth").integer();
  if (initial.value.contains("par_absorptance"))
    scenario.config.par_absorptance = initial.get("par_absorptance").number();
  scenario.days =
      root.get("days").array([&](const Record& day) { return read_day(day, scenario.config.light_mode); });
  defaults_provenance(scenario, initial.value);
  initialize(scenario);
  return scenario;
}

Json make_bundle(const Scenario& scenario, const RunResult& result) {
  if (result.snapshots.empty() || result.snapshots.front().day != 0 ||
      result.snapshots.size() - 1 != result.days.size() ||
      result.snapshots.back().day != result.days.size() || result.days.size() > scenario.days.size())
    reject("/snapshots", "expected a committed plant prefix");
  return {{"format", run_format},
          {"scenario", write_scenario(scenario)},
          {"committed_day", result.snapshots.back().day},
          {"snapshots", array_of(result.snapshots, write_state)},
          {"days", array_of(result.days, write_diagnostics)},
          {"closing_state", write_state(result.snapshots.back())},
          {"implementation",
           {{"profile_revision", profile_version},
            {"resolved_parameters", resolved_parameters(scenario)},
            {"build", Json::parse(foundation::build_info_json())}}}};
}

RunResult resume_to(const Json& bundle, unsigned target_day) {
  const Record root{bundle, ""};
  root.fields({"format", "scenario", "committed_day", "snapshots", "days", "closing_state", "implementation"},
              {"daily_hashes"});
  if (root.get("format").text() != run_format) reject("/format", "unsupported W4 plant run format");
  const auto implementation = root.get("implementation");
  implementation.fields({"profile_revision", "resolved_parameters", "build"});
  if (implementation.get("profile_revision").integer() != profile_version)
    reject(implementation.path, "incompatible W4 plant implementation");
  const auto build = implementation.get("build");
  if (!build.value.is_object()) reject(build.path, "expected build identification");
  for (const auto field : {"core_version", "git_hash", "compiler", "build_type"})
    if (!build.value.contains(field) ||
        build.get(field).text().find_first_not_of(" \t\r\n") == std::string::npos)
      reject(build.path + "/" + field, "required build identifier is missing or empty");
  const auto committed = root.get("committed_day").integer();
  const auto scenario = parse_scenario(root.get("scenario").value);
  if (target_day < committed || target_day > scenario.days.size())
    reject("/committed_day", "require committed day <= target <= forcing horizon");
  if (implementation.get("resolved_parameters").value.dump() != resolved_parameters(scenario).dump())
    reject(implementation.path + "/resolved_parameters", "stored parameter set differs from replay");

  auto prefix = run_to(scenario, committed);
  const auto replay = make_bundle(scenario, prefix);
  for (const auto field : {"snapshots", "days", "closing_state"})
    if (bundle.at(field).dump() != replay.at(field).dump())
      reject("/" + std::string(field), "stored record differs from canonical W4 plant replay");
  if (bundle.contains("daily_hashes")) {
    const auto expected =
        array_of(replay.at("snapshots"), [](const Json& state) { return Json(hash128(state.dump())); });
    if (bundle.at("daily_hashes").dump() != expected.dump())
      reject("/daily_hashes", "stored hashes differ from replay");
  }
  if (target_day == committed) return prefix;
  return run_to(scenario, target_day);
}

} // namespace cropsim::sim::w4_plant_v1
