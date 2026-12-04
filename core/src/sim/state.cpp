#include <algorithm>
#include <cmath>

#include "simulation_detail.hpp"

namespace cropsim::sim {
using detail::invalid;

namespace {
Json vec(Vec v) {
  return Json::array({v.x, v.y, v.z});
}

uint64_t committed_day_bytes(const Day& day) {
  // The live initializer has no graph or events and is outside the store budget.
  if (day.day == 0 && day.organs.empty() && day.events.is_array() && day.events.empty()) return 0;
  return sizeof(Day) + day.organs.size() * sizeof(Organ) + day.events.dump().size();
}
} // namespace

uint32_t detail::append_organ(Day& day, std::string type, uint32_t parent, Vec start, Vec end, double radius,
                              double width) {
  Organ organ;
  organ.id = static_cast<uint32_t>(day.organs.size() + 1);
  organ.parent = parent;
  organ.type = std::move(type);
  organ.birth = day.day;
  organ.a = start;
  organ.b = end;
  organ.radius = radius;
  organ.width = width;
  day.organs.push_back(organ);
  return organ.id;
}

const Day& Simulation::at(int d) const {
  if (d < 0 || d > current_day())
    throw foundation::ErrorException({foundation::ErrorCode::out_of_range, "day not simulated", {}});
  return days_[static_cast<size_t>(d)];
}

void Simulation::commit_day(StepDraft&& draft) {
  const auto bytes = committed_day_bytes(draft.day);
  if (bytes > memory_budget_ - state_bytes_)
    throw foundation::ErrorException(
        {foundation::ErrorCode::out_of_memory,
         "immutable day-store memory budget exceeded; retained days remain available",
         {}});

  Json next_records;
  if (!draft.parameters.values.empty()) {
    next_records = parameters_.records;
    for (auto it = draft.parameters.records.begin(); it != draft.parameters.records.end(); ++it)
      next_records[it.key()] = it.value();
  }
  days_.push_back(std::move(draft.day));
  if (!draft.parameters.values.empty()) {
    parameters_.values.merge(draft.parameters.values);
    parameters_.records.swap(next_records);
  }
  continuation_ = draft.continuation;
  state_bytes_ += bytes;
}

Json Simulation::snapshot(int day) const {
  const auto& d = at(day);
  Json organs = Json::array();
  const bool initiation = leaf_initiation_active();
  double height = 0, area = 0, uncounted_area = 0;
  int initiated = 0;
  Json counts = Json::object();
  for (const auto& o : d.organs) {
    if (initiation && (o.type == "leaf" || o.type == "cotyledon") && !o.counted) {
      // v2.2 tomato S: an uncounted leaf is drawn at its own growth scale, so its undrawn template tip does not lift the height
      height = std::max(height, std::max(o.a.z, o.a.z + (o.b.z - o.a.z) * o.growth));
    } else {
      height = std::max(height, std::max(o.a.z, o.b.z));
    }
    counts[o.type] = counts.value(o.type, 0) + 1;
    // Model version 2 reports the intercepting canopy: cotyledons count (the S source already uses them).  Coupled yield
    // runs carry Y's leaf area on cotyledons too (E5), so the reported area is the same number there.
    if ((o.type == "leaf" || ((model_version_ >= 2 || coupled_) && o.type == "cotyledon")) && !o.removed) area += o.area;
    if (initiation && o.type == "leaf") {
      ++initiated;
      if (!o.counted && !o.removed) uncounted_area += o.area;
    }
    Json organ = {{"id", o.id},
                      {"parent", o.parent},
                      {"type", o.type},
                      {"birth_day", o.birth},
                      {"start", vec(o.a)},
                      {"end", vec(o.b)},
                      {"radius_m", o.radius},
                      {"width_m", o.width},
                      {"mass_g", o.mass},
                      {"dry_mass_g", o.dry_mass},
                      {"leaf_area_m2", o.area},
                      {"potential_mass_g", o.potential_mass},
                      {"growth", o.growth},
                      {"development_age", o.development_age},
                      {"reproductive_started", o.reproductive_started},
                      {"maturity", o.maturity},
                      {"harvested", o.harvested},
                      {"removed", o.removed}};
    if (model_version_ >= 2) {
      organ["thermal_age"] = o.thermal_age;
      organ["elongation"] = o.elongation;
      organ["potential_area_m2"] = o.potential_area;
      if (initiation) {  // v2.2 tomato S only: additive fields, absent elsewhere so other frames stay byte-identical
        organ["counted"] = o.counted;
        organ["initiation_tt"] = o.initiation_tt;
        organ["count_tt"] = o.count_tt;
        organ["unit_stage"] = o.unit_stage;
      }
    }
    organs.push_back(std::move(organ));
  }
  Json frame = {{"day", d.day},
          {"crop", crop_},
          {"variant", variant_},
          {"variants", group_variants_},
          {"carbon_feedback",
           carbon_enabled_ ? "whole-plant dry-matter budget; activated by any S organ group" : "disabled"},
          {"model",
           {{"name", variant_ == "F"   ? "anchored parametric L-system architecture approximation"
                     : variant_ == "S" ? "reduced radiation-use-efficiency source-sink approximation"
                                       : "botanical phytomer architecture approximation"},
            {"status", "scientific_approximation"},
            {"validated_yield_forecast", false}}},
          {"stage", d.stage},
          {"lifecycle",
           {{"terminal", d.terminal},
            {"last_day", d.terminal ? d.day : (management_ > 0 ? std::min(safety_, management_) : safety_)},
            {"planned_terminal_day", maturity_endpoint_
                                         ? Json(nullptr)
                                         : Json(management_ > 0 ? std::min(safety_, management_) : safety_)},
            {"safety_max_days", safety_},
            {"physiological_maturity_day", d.maturity_day > 0 ? Json(d.maturity_day) : Json(nullptr)},
            {"reference_physiological_maturity_day", maturity_ > 0 ? Json(maturity_) : Json(nullptr)},
            {"actual_flowering_day", d.flowering_day > 0 ? Json(d.flowering_day) : Json(nullptr)},
            {"actual_emergence_day", d.emergence_day > 0 ? Json(d.emergence_day) : Json(nullptr)},
            {"first_harvest_day", first_harvest_},
            {"stop_reason", d.stop_reason},
            {"definition", template_["phenology"]["lifecycle"]}}},
          {"metrics",
           {{"height_m", height},
            {"leaf_area_m2", area},
            {"leaf_count", d.leaf_count},
            {"organ_count", d.organs.size()},
            {"organ_counts", counts},
            {"biomass_g", d.biomass_g},
            {"fresh_biomass_g", d.biomass_g},
            {"dry_biomass_g", d.dry_biomass_g},
            {"harvest_dry_g", d.harvest_dry_g},
            {"seed_source_dry_g", d.seed_source_dry_g},
            {"assimilated_dry_g", d.assimilated_dry_g},
            {"respired_dry_g", d.respired_dry_g},
            {"reserve_dry_g", d.reserve_dry_g},
            {"removed_dry_g", d.removed_dry_g},
            {"harvest_g", d.harvest_g},
            {"thermal_time_degC_day", d.thermal_time},
            {"lifecycle_thermal_time_degC_day", d.lifecycle_thermal_time},
            {"leaf_thermal_time_degC_day",
             effective_leaf_clock() == "tomato_log_rate" ? Json(nullptr) : Json(d.leaf_thermal_time)},
            {"temperature_degC", d.temperature}}},
          {"events", d.events},
          {"organs", organs},
          {"simulated_data", true}};
  if (model_version_ >= 2) {  // version 2 adds fields only; version 1 frames keep their exact layout
    frame["model_version"] = model_version_;
    frame["metrics"]["seed_pool_dry_g"] = d.seed_pool_dry_g;
    frame["metrics"]["sink_satisfaction"] = d.sink_satisfaction;
    frame["metrics"]["seed_supply_ended"] = d.seed_supply_ended;
    frame["metrics"]["leaf_thermal_time_degC_day"] = d.leaf_thermal_time;
    // free non-structural reserve (assimilate pool, without the unmobilised propagule pool) and the standing plant dry
    // matter including it: destructive oven-dry weights contain the non-structural carbohydrates (track E review)
    const double reserve = std::max(0., d.reserve_dry_g - d.seed_pool_dry_g);
    frame["metrics"]["nonstructural_reserve_dry_g"] = reserve;
    frame["metrics"]["total_dry_matter_g"] = d.dry_biomass_g + reserve;
    if (initiation) {  // v2.2 tomato S: leaf_count stays the counted (tomato-038 >= 5 cm) leaves
      frame["metrics"]["initiated_leaf_count"] = initiated;
      frame["metrics"]["uncounted_leaf_area_m2"] = uncounted_area;
    }
  }
  if (!d.yield.is_null()) {  // yield-coupled runs only (track C3); other runs keep their exact frame layout
    frame["yield"] = d.yield;
    if (d.yield.contains("metrics"))
      for (auto it = d.yield["metrics"].begin(); it != d.yield["metrics"].end(); ++it)
        frame["metrics"][it.key()] = it.value();
  }
  return frame;
}
Json Simulation::metrics() const {
  auto result = Json::array();
  for (const auto& d : days_) {
    auto j = snapshot(d.day)["metrics"];
    if (!j.contains("nonstructural_reserve_dry_g")) {  // version 1: one legacy reserve pool (frames stay unchanged)
      const double reserve = std::max(0., d.reserve_dry_g);
      j["nonstructural_reserve_dry_g"] = reserve;
      j["total_dry_matter_g"] = d.dry_biomass_g + reserve;
    }
    j["day"] = d.day;
    j["stage"] = d.stage;
    result.push_back(j);
  }
  return result;
}
Json Simulation::bundle() const {
  auto frames = Json::array();
  for (const auto& d : days_) frames.push_back(snapshot(d.day));
  Json result = {{"format", versioned_management_ ? "cropsim-run-3" : "cropsim-run-2"},
          {"run_spec", spec_},
          {"resolved_template", template_},
          {"last_day", current_day()},
          {"frames", frames},
          {"continuation",
           {{"leaf_progress", continuation_.leaf_progress},
            {"cumulative_harvest", continuation_.cumulative_harvest},
            {"carbon", continuation_.carbon},
            {"development_days", continuation_.development_days},
            {"germination_progress", continuation_.germination_progress},
            {"tubers_initiated", continuation_.tubers_initiated}}},
          {"manifest", diagnostics()}};
  if (leaf_initiation_active()) result["continuation"]["leaf_initiation_progress"] = continuation_.leaf_initiation_progress;
  if (versioned_management_) result["continuation"]["management"] = management_checkpoint();
  return result;
}
Simulation Simulation::from_bundle(const Json& bundle) {
  const auto format = bundle.value("format", std::string{});
  const bool version3 = format == "cropsim-run-3";
  if (!version3 && format != "cropsim-run-2")
    invalid("bundle format must be cropsim-run-2 or cropsim-run-3; legacy replay requires source templates");
  const auto& spec = bundle.at("run_spec");
  if (version3 != (spec.contains("run_spec_version") && spec.at("run_spec_version") == 2))
    invalid("bundle /run_spec/run_spec_version: cropsim-run-3 and run specification v2 must be used together");
  const auto& c = bundle.at("continuation");
  const auto& manifest = bundle.at("manifest");
  const auto resolved = manifest.value("resolved_inputs", Json::object());
  if (!version3 && (c.contains("management") || resolved.contains("management_events") ||
                    (resolved.contains("run_spec_version") && resolved.at("run_spec_version") == 2)))
    invalid("bundle format cropsim-run-2 cannot contain versioned management continuation or manifest");
  if (version3 && resolved.contains("run_spec_version") &&
      (!resolved.at("run_spec_version").is_number_integer() || resolved.at("run_spec_version") != 2))
    invalid("bundle /manifest/resolved_inputs/run_spec_version must match run specification v2");
  if (!spec.contains("run_spec_version") && spec.contains("environment")) {
    const auto& environment = spec.at("environment");
    if (environment.contains("daily_weather") && environment.contains("weather_hash")) {
      const Json hash = hash128(environment.at("daily_weather").dump());
      if (hash != environment.at("weather_hash"))
        invalid("bundle /run_spec/environment/weather_hash: does not match the embedded weather rows");
    }
  }
  Simulation s(spec, bundle.at("resolved_template"));
  s.days_.clear();
  for (const auto& frame : bundle.at("frames")) {
    Day d;
    d.day = frame.at("day");
    if (d.day != static_cast<int>(s.days_.size()) ||
        (version3 && (!frame.at("day").is_number_integer() || frame.at("day") != d.day)))
      invalid("bundle day sequence is not contiguous");
    d.stage = frame.at("stage");
    d.terminal = frame.at("lifecycle").at("terminal");
    d.stop_reason = frame.at("lifecycle").at("stop_reason");
    auto life = frame["lifecycle"];
    if (!life["actual_emergence_day"].is_null()) d.emergence_day = life["actual_emergence_day"];
    if (!life["actual_flowering_day"].is_null()) d.flowering_day = life["actual_flowering_day"];
    if (!life["physiological_maturity_day"].is_null()) d.maturity_day = life["physiological_maturity_day"];
    auto m = frame.at("metrics");
    d.leaf_count = m.at("leaf_count");
    d.temperature = m.at("temperature_degC");
    d.thermal_time = m.at("thermal_time_degC_day");
    d.lifecycle_thermal_time = m.at("lifecycle_thermal_time_degC_day");
    d.leaf_thermal_time =
        m["leaf_thermal_time_degC_day"].is_number() ? m["leaf_thermal_time_degC_day"].get<double>() : 0;
    d.biomass_g = m.at("biomass_g");
    if (version3 && (!m.contains("fresh_biomass_g") || !m.at("fresh_biomass_g").is_number() ||
                     m.at("fresh_biomass_g") != d.biomass_g))
      invalid("bundle frame metrics/fresh_biomass_g does not match the standing fresh-mass metric");
    d.harvest_g = m.at("harvest_g");
    d.seed_source_dry_g = m.at("seed_source_dry_g");
    d.dry_biomass_g = m.at("dry_biomass_g");
    d.harvest_dry_g = m.at("harvest_dry_g");
    d.assimilated_dry_g = m.at("assimilated_dry_g");
    d.respired_dry_g = m.at("respired_dry_g");
    d.reserve_dry_g = m.at("reserve_dry_g");
    d.removed_dry_g = m.at("removed_dry_g");
    if (s.model_version_ >= 2) {
      d.seed_pool_dry_g = m.at("seed_pool_dry_g");
      d.sink_satisfaction = m.at("sink_satisfaction");
      d.seed_supply_ended = m.at("seed_supply_ended");
    }
    d.carbon_g = d.assimilated_dry_g;
    d.events = frame.at("events");
    if (frame.contains("yield")) d.yield = frame.at("yield");
    if (!version3 && d.events.is_array() && std::any_of(d.events.begin(), d.events.end(), [](const auto& event) {
          return event.contains("kind") && event.at("kind") == "management";
        }))
      invalid("bundle format cropsim-run-2 cannot contain versioned management frame records");
    for (const auto& j : frame.at("organs")) {
      Organ o;
      o.id = j.at("id");
      if (o.id != d.organs.size() + 1) invalid("bundle organ ids are not contiguous");
      o.parent = j.at("parent");
      if (o.parent >= o.id) invalid("bundle parent must precede organ");
      o.type = j.at("type");
      o.birth = j.at("birth_day");
      if (version3 && (!j.at("id").is_number_integer() || j.at("id") != o.id ||
                       !j.at("parent").is_number_integer() || j.at("parent") != o.parent ||
                       !j.at("birth_day").is_number_integer() || j.at("birth_day") != o.birth))
        invalid("bundle organ id, parent and birth require exact integer values");
      auto a = j.at("start").get<std::vector<double>>(), b = j.at("end").get<std::vector<double>>();
      if (a.size() != 3 || b.size() != 3) invalid("bundle coordinate dimensions invalid");
      o.a = {a[0], a[1], a[2]};
      o.b = {b[0], b[1], b[2]};
      o.radius = j.at("radius_m");
      o.width = j.at("width_m");
      o.mass = j.at("mass_g");
      o.dry_mass = j.at("dry_mass_g");
      o.area = j.at("leaf_area_m2");
      o.maturity = j.at("maturity");
      o.harvested = j.at("harvested");
      o.removed = j.at("removed");
      o.potential_mass = j.at("potential_mass_g");
      o.growth = j.at("growth");
      o.development_age = j.at("development_age");
      o.reproductive_started = j.at("reproductive_started");
      if (s.model_version_ >= 2) {
        o.thermal_age = j.at("thermal_age");
        o.elongation = j.at("elongation");
        o.potential_area = j.at("potential_area_m2");
        if (j.contains("counted")) {
          o.counted = j.at("counted");
          o.initiation_tt = j.at("initiation_tt");
          o.count_tt = j.at("count_tt");
          o.unit_stage = j.at("unit_stage");
        }
      }
      d.organs.push_back(o);
    }
    const auto bytes = committed_day_bytes(d);
    if (bytes > s.memory_budget_ - s.state_bytes_)
      throw foundation::ErrorException(
          {foundation::ErrorCode::out_of_memory, "bundle exceeds day-store memory budget", {}});
    s.days_.push_back(std::move(d));
    s.state_bytes_ += bytes;
  }
  if (s.days_.empty() || s.current_day() != bundle.at("last_day").get<int>() ||
      (version3 && (!bundle.at("last_day").is_number_integer() || bundle.at("last_day") != s.current_day())))
    invalid("bundle last_day mismatch");
  if (version3) {
    const auto& last = s.days_.back();
    if (!c.at("cumulative_harvest").is_number() || c.at("cumulative_harvest") != last.harvest_g)
      invalid("bundle /continuation/cumulative_harvest does not match the final frame");
    if (!c.at("carbon").is_number() || c.at("carbon") != last.assimilated_dry_g)
      invalid("bundle /continuation/carbon does not match the final frame");
  }
  s.continuation_.leaf_progress = c.at("leaf_progress");
  if (c.contains("leaf_initiation_progress")) s.continuation_.leaf_initiation_progress = c.at("leaf_initiation_progress");
  s.continuation_.cumulative_harvest = c.at("cumulative_harvest");
  s.continuation_.carbon = c.at("carbon");
  s.continuation_.development_days = c.at("development_days");
  s.continuation_.germination_progress = c.at("germination_progress");
  s.continuation_.tubers_initiated = c.at("tubers_initiated");
  if (version3) {
    if (!c.contains("management")) invalid("bundle /continuation/management is required for cropsim-run-3");
    s.restore_management(c.at("management"), resolved);
  }
  s.restore_parameters(manifest.at("used_parameters"));
  if (manifest.contains("yield_coupling")) s.yield_manifest_ = manifest.at("yield_coupling");
  if (s.coupled_ && s.yield_manifest_.contains("last_day"))  // the live run ended with the yield forcing
    s.management_ = s.management_ > 0 ? std::min(s.management_, s.yield_manifest_.at("last_day").get<int>())
                                      : s.yield_manifest_.at("last_day").get<int>();
  return s;
}

void Simulation::restore_parameters(const Json& records) {
  const auto& block = parameter_block();
  if (records.is_object()) {
    for (auto it = records.begin(); it != records.end(); ++it) {
      const auto cached = it.value().find("used_si_value");
      if (cached == it.value().end()) continue;
      const auto path =
          (Json::json_pointer("/manifest/used_parameters") / it.key() / "used_si_value").to_string();
      if (!cached->is_number() || !std::isfinite(cached->get<double>()))
        invalid("bundle " + path + ": expected a finite number");
      const double value = cached->get<double>();
      const auto configured = block.find(it.key());
      if (configured != block.end() && configured->contains("v") && !configured->at("v").is_null()) {
        if (resolve_parameter(it.key(), value, parameters_) != value)
          invalid("bundle " + path + ": conflicts with the resolved crop template");
      } else {
        // A missing value may use different defaults at different call sites.
        // Retain the value first resolved before the checkpoint.
        validate_parameter_value(it.key(), value);
        parameters_.values.insert_or_assign(it.key(), value);
      }
    }
  }
  parameters_.records = records;
}
} // namespace cropsim::sim
