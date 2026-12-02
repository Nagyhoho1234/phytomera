#include <algorithm>
#include <cmath>
#include <set>
#include <tuple>

#include "simulation_detail.hpp"

namespace cropsim::sim {
using detail::invalid;

namespace {
bool active(const Organ& organ) {
  return !organ.removed && !organ.harvested;
}

bool in_subtree(const Day& day, uint32_t organ_id, uint32_t root) {
  while (organ_id != 0 && organ_id != root) organ_id = day.organs[organ_id - 1].parent;
  return organ_id == root;
}

bool attached(const Day& day, const Organ& organ) {
  if (organ.parent == 0) return false;
  for (auto parent = organ.parent; parent != 0; parent = day.organs[parent - 1].parent)
    if (!active(day.organs[parent - 1])) return false;
  return true;
}

bool can_prune(const Organ& organ) {
  return organ.type == "leaf" || organ.type == "cotyledon" || organ.type == "inflorescence";
}

bool ripe_fruit(const Organ& organ) {
  return organ.type == "fruit" && organ.maturity >= 1. - 1e-9;
}

bool same_mass(double reported, double expected) {
  const auto tolerance = 1e-9 * std::max({1., std::abs(reported), std::abs(expected)});
  return std::isfinite(reported) && std::isfinite(expected) && std::abs(reported - expected) <= tolerance;
}

bool exact_event_indices(const Json& record) {
  return record.at("day").is_number_integer() &&
         (!record.at("target").contains("id") || record.at("target").at("id").is_number_integer());
}

Json effect(Json result, const Day& day, const std::vector<uint32_t>& ids) {
  double fresh = 0, dry = 0;
  for (const auto id : ids) {
    fresh += day.organs[id - 1].mass;
    dry += day.organs[id - 1].dry_mass;
  }
  if (!std::isfinite(fresh) || !std::isfinite(dry) || fresh < 0 || dry < 0)
    invalid("management event mass must be finite and nonnegative");
  result["kind"] = "management";
  result["affected_organ_ids"] = ids;
  result["fresh_mass_g"] = fresh;
  result["dry_mass_g"] = dry;
  return result;
}
} // namespace

Json Simulation::ManagementEvent::encode() const {
  const char* phase_name = phase == ManagementPhase::start_of_day ? "start_of_day" : "end_of_day";
  const char* action_name = action == ManagementAction::top       ? "top"
                            : action == ManagementAction::harvest ? "harvest"
                                                                  : "prune";
  const Json target =
      organ_id == 0 ? Json{{"kind", "primary_shoot"}} : Json{{"kind", "organ"}, {"id", organ_id}};
  return {{"id", id}, {"day", day}, {"phase", phase_name}, {"action", action_name}, {"target", target}};
}

[[noreturn]] void Simulation::ManagementEvent::reject(const std::string& reason) const {
  invalid("run spec /management/events/" + std::to_string(input_index) + " (\"" + id + "\", day " +
          std::to_string(day) + "): " + reason);
}

void Simulation::prepare_management_events() {
  if (!spec_.contains("management") || !spec_.at("management").contains("events")) return;
  const auto& events = spec_.at("management").at("events");
  if (!events.empty() && crop_ != "tomato")
    invalid("run spec /management/events: scheduled actions require a tomato template");
  const int horizon = management_ > 0 ? std::min(safety_, management_) : safety_;
  std::set<std::string> ids;
  std::set<std::pair<int, uint32_t>> targets;
  bool topped = false;
  management_events_.reserve(events.size());
  for (size_t i = 0; i < events.size(); ++i) {
    const auto& input = events[i];
    const auto& action = input.at("action").get_ref<const std::string&>();
    auto event = ManagementEvent{input.at("id").get<std::string>(),
                                 input.at("day").get<int>(),
                                 input.at("phase") == "start_of_day" ? ManagementPhase::start_of_day
                                                                     : ManagementPhase::end_of_day,
                                 action == "top"       ? ManagementAction::top
                                 : action == "harvest" ? ManagementAction::harvest
                                                       : ManagementAction::prune,
                                 input.at("target").value("id", uint32_t{0}),
                                 i};
    if (event.id.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-") !=
        std::string::npos)
      event.reject("expected an ASCII event identifier");
    if (!ids.insert(event.id).second) event.reject("duplicate event identifier");
    if (event.day > horizon)
      event.reject("event day exceeds resolved hard horizon " + std::to_string(horizon));
    if (event.action == ManagementAction::top) {
      if (topped) event.reject("primary shoot can be topped once");
      topped = true;
    }
    if (!targets.emplace(event.day, event.organ_id).second) event.reject("duplicate same-day target");
    management_events_.push_back(std::move(event));
  }
  std::sort(management_events_.begin(), management_events_.end(), [](const auto& a, const auto& b) {
    return std::tie(a.day, a.phase, a.action, a.organ_id, a.id) <
           std::tie(b.day, b.phase, b.action, b.organ_id, b.id);
  });
}

std::span<const Simulation::ManagementEvent> Simulation::management_due(const StepDraft& draft) const {
  const auto pending = std::span(management_events_).subspan(draft.continuation.next_management_event);
  if (pending.empty()) return {};
  if (pending.front().day < draft.day.day) invalid("management continuation would skip a scheduled event");
  const auto end = std::find_if(pending.begin(), pending.end(),
                                [&](const auto& event) { return event.day != draft.day.day; });
  return pending.first(static_cast<size_t>(end - pending.begin()));
}

void Simulation::apply_management_events(StepDraft& draft, std::span<const ManagementEvent> events,
                                         ManagementPhase phase) {
  if (std::none_of(events.begin(), events.end(), [&](const auto& e) { return e.phase == phase; })) return;
  auto& day = draft.day;
  std::map<uint32_t, std::string_view> pruned;
  for (const auto& event : events)
    if (event.action == ManagementAction::prune) pruned.emplace(event.organ_id, event.id);
  for (const auto& event : events) {
    if (event.organ_id == 0 || event.organ_id > day.organs.size()) continue;
    for (auto parent = day.organs[event.organ_id - 1].parent; parent != 0;
         parent = day.organs[parent - 1].parent) {
      const auto ancestor = pruned.find(parent);
      if (ancestor != pruned.end())
        event.reject("target is within a subtree pruned by same-day event " + std::string(ancestor->second));
    }
  }

  bool pruned_at_opening = false;
  for (const auto& event : events) {
    if (event.phase != phase) continue;
    std::vector<uint32_t> affected;
    if (event.action == ManagementAction::top) {
      if (std::none_of(day.organs.begin(), day.organs.end(),
                       [](const auto& o) { return o.type == "stem" && o.parent == 0 && active(o); }))
        event.reject("primary shoot has no live stem at the start of day");
      draft.continuation.primary_shoot_topped = true;
    } else {
      if (event.organ_id > day.organs.size())
        event.reject("organ " + std::to_string(event.organ_id) + " does not exist in this phase");
      auto& target = day.organs[event.organ_id - 1];
      if (!active(target)) event.reject("target organ is already harvested or removed");
      if (event.action == ManagementAction::harvest) {
        if (!ripe_fruit(target) || !attached(day, target))
          event.reject("harvest requires a live attached ripe tomato fruit");
        target.harvested = true;
        affected.push_back(target.id);
        draft.continuation.cumulative_harvest += target.mass;
        day.harvest_dry_g += target.dry_mass;
      } else {
        if (!can_prune(target)) event.reject("prune requires a leaf, cotyledon, or inflorescence");
        for (auto& organ : day.organs)
          if (active(organ) && in_subtree(day, organ.id, target.id)) {
            organ.removed = true;
            affected.push_back(organ.id);
          }
        pruned_at_opening = phase == ManagementPhase::start_of_day;
      }
    }
    day.events.push_back(effect(event.encode(), day, affected));
    ++draft.continuation.next_management_event;
  }
  if (pruned_at_opening && carbon_enabled_) {
    auto& resources = draft.post_prune_opening.emplace();
    for (const auto& organ : day.organs)
      if (active(organ)) {
        resources.dry_biomass += organ.dry_mass;
        if (organ.type == "leaf" || organ.type == "cotyledon") resources.leaf_area += organ.area;
      }
  }
}

void Simulation::validate_managed_day(const Day& day) const {
  const auto label = "management day " + std::to_string(day.day);
  double standing_fresh = 0, standing_dry = 0, removed_dry = 0, harvested_fresh = 0, harvested_dry = 0;
  for (const auto& organ : day.organs) {
    if (!std::isfinite(organ.mass) || !std::isfinite(organ.dry_mass) || organ.mass < 0 ||
        organ.dry_mass < 0 || (organ.removed && organ.harvested))
      invalid(label + " has invalid organ stocks");
    if (organ.removed) {
      removed_dry += organ.dry_mass;
    } else if (organ.harvested) {
      harvested_fresh += organ.mass;
      harvested_dry += organ.dry_mass;
    } else {
      standing_fresh += organ.mass;
      standing_dry += organ.dry_mass;
    }
  }
  if (!same_mass(day.biomass_g, standing_fresh) || !same_mass(day.dry_biomass_g, standing_dry) ||
      !same_mass(day.removed_dry_g, removed_dry) || !same_mass(day.harvest_g, harvested_fresh) ||
      !same_mass(day.harvest_dry_g, harvested_dry))
    invalid(label + " ledger does not match organ stocks");
  if (!carbon_enabled_) return;
  const double supply = day.seed_source_dry_g + day.assimilated_dry_g;
  const double accounted =
      day.dry_biomass_g + day.reserve_dry_g + day.respired_dry_g + day.harvest_dry_g + day.removed_dry_g;
  const double tolerance = 1e-9 * std::max({1., std::abs(supply), std::abs(accounted)});
  if (day.seed_source_dry_g < 0 || day.assimilated_dry_g < 0 || day.respired_dry_g < 0 ||
      day.reserve_dry_g < -tolerance || !same_mass(supply, accounted))
    invalid(label + " violates dry-matter closure");
}

Json Simulation::resolved_management_events() const {
  auto plan = Json::array();
  for (const auto& event : management_events_) plan.push_back(event.encode());
  return plan;
}

Json Simulation::management_checkpoint() const {
  return {{"next_event", continuation_.next_management_event},
          {"primary_shoot_topped", continuation_.primary_shoot_topped},
          {"schedule_hash", hash128(resolved_management_events().dump())}};
}

void Simulation::restore_management(const Json& checkpoint, const Json& resolved) {
  if (!checkpoint.is_object() || checkpoint.size() != 3)
    invalid(
        "bundle /continuation/management must contain next_event, primary_shoot_topped and schedule_hash");
  const auto expected_hash = management_checkpoint().at("schedule_hash");
  if (!checkpoint.contains("schedule_hash") || checkpoint.at("schedule_hash") != expected_hash)
    invalid("bundle /continuation/management/schedule_hash does not match the management plan");
  if (resolved.contains("management_events")) {
    const auto& advertised = resolved.at("management_events");
    if (advertised != resolved_management_events() ||
        !std::all_of(advertised.begin(), advertised.end(), exact_event_indices))
      invalid("bundle /manifest/resolved_inputs/management_events does not match the management plan");
  }
  size_t next = 0;
  bool topped = false;
  const Day* opening = nullptr;
  for (const auto& day : days_) {
    if (!day.events.is_array()) invalid("bundle frame events must be an array");
    if (day.day > safety_ || (opening && opening->terminal)) invalid("bundle has frames past a terminal day");
    validate_managed_day(day);
    if (opening && day.organs.size() < opening->organs.size()) invalid("bundle loses committed organ IDs");
    for (const auto& organ : day.organs) {
      if ((organ.removed && organ.harvested) || organ.birth < 0 || organ.birth > day.day)
        invalid("bundle organ lifecycle is contradictory");
      if (opening && organ.id <= opening->organs.size()) {
        const auto& previous = opening->organs[organ.id - 1];
        if (organ.parent != previous.parent || organ.type != previous.type || organ.birth != previous.birth ||
            (previous.removed && !organ.removed) || (previous.harvested && !organ.harvested))
          invalid("bundle changes committed organ identity or reinstates inactive tissue");
      }
    }

    for (const auto& record : day.events) {
      if (!record.is_object() || !record.contains("kind") || !record.at("kind").is_string())
        invalid("bundle frame event kind must be a string");
      if (record.at("kind") != "management") continue;
      if (next == management_events_.size() || management_events_[next].day != day.day)
        invalid("bundle management history contains an event outside the executed plan");
      const auto& event = management_events_[next];
      std::vector<uint32_t> affected;
      if (event.action == ManagementAction::top) {
        if (!opening || std::none_of(opening->organs.begin(), opening->organs.end(), [](const auto& o) {
              return o.type == "stem" && o.parent == 0 && active(o);
            }))
          invalid("bundle management topping lacks an opening primary stem");
        topped = true;
      } else {
        if (event.organ_id > day.organs.size()) invalid("bundle management history targets an absent organ");
        const auto& target = day.organs[event.organ_id - 1];
        const auto available_at_opening = opening && event.organ_id <= opening->organs.size();
        if (event.phase == ManagementPhase::start_of_day && !available_at_opening)
          invalid("bundle management history targets tissue absent at start of day");
        if (available_at_opening && !active(opening->organs[event.organ_id - 1]))
          invalid("bundle management history reuses inactive tissue");
        if (event.action == ManagementAction::harvest) {
          if (!target.harvested || !ripe_fruit(target) || !attached(day, target))
            invalid("bundle management harvest lacks an attached ripe harvested fruit");
          affected.push_back(target.id);
        } else {
          if (!can_prune(target) || !target.removed)
            invalid("bundle management prune lacks a supported removed target");
          for (const auto& organ : day.organs) {
            if (!in_subtree(day, organ.id, target.id)) continue;
            if (opening && organ.id <= opening->organs.size() && !active(opening->organs[organ.id - 1]))
              continue;
            if (!organ.removed) invalid("bundle management prune leaves an active descendant");
            affected.push_back(organ.id);
          }
        }
      }
      if (record != effect(event.encode(), day, affected) || !exact_event_indices(record) ||
          !std::all_of(record.at("affected_organ_ids").begin(), record.at("affected_organ_ids").end(),
                       [](const auto& id) { return id.is_number_integer(); }))
        invalid("bundle management history does not match the event plan and organ records");
      ++next;
    }
    if (next < management_events_.size() && management_events_[next].day <= day.day)
      invalid("bundle management history is missing an executed scheduled event");
    if (topped && opening && day.leaf_count != opening->leaf_count)
      invalid("bundle records new primary nodes after topping");
    opening = &day;
  }

  if (!checkpoint.contains("next_event") || !checkpoint.at("next_event").is_number_integer() ||
      checkpoint.at("next_event") != next)
    invalid("bundle /continuation/management/next_event does not match executed events");
  if (!checkpoint.contains("primary_shoot_topped") || !checkpoint.at("primary_shoot_topped").is_boolean() ||
      checkpoint.at("primary_shoot_topped") != topped)
    invalid("bundle /continuation/management/primary_shoot_topped does not match executed events");
  if (topped) {
    const double progress = continuation_.leaf_progress;
    const double maximum = std::trunc(detail::number(parameter_block(), "max_leaf_count", 120));
    if (!std::isfinite(progress) || progress < 0 ||
        std::min(maximum, std::trunc(progress)) != days_.back().leaf_count)
      invalid("bundle /continuation/leaf_progress conflicts with the topped primary shoot");
  }
  continuation_.next_management_event = next;
  continuation_.primary_shoot_topped = topped;
}
} // namespace cropsim::sim
