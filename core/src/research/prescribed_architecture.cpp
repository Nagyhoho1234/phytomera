#include "cropsim/research/prescribed_architecture.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <initializer_list>
#include <iterator>
#include <map>
#include <optional>
#include <set>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include <nlohmann/json.hpp>

namespace cropsim::research::prescribed_architecture_v1 {
namespace {

using nlohmann::json;

constexpr auto input_schema = "cropsim.prescribed_architecture.v1";
constexpr auto result_schema = "cropsim.prescribed_architecture.result.v1";
constexpr unsigned max_day = 4095;
constexpr unsigned max_order = 32767;
constexpr std::size_t max_events = 32768;

enum class OrganKind { shoot, node, truss, position };

struct OrganFields {
  const char* plural;
  const char* parent;
  OrganKind parent_kind;
  std::size_t limit;
};

constexpr OrganFields organ_fields[]{
    {"shoots", "parent_node_id", OrganKind::node, 256},
    {"nodes", "shoot_id", OrganKind::shoot, 2048},
    {"trusses", "node_id", OrganKind::node, 2048},
    {"positions", "truss_id", OrganKind::truss, 4096},
};

enum class State {
  planned,
  appeared,
  bud,
  flower,
  floral_aborted,
  green,
  ripe,
  aborted,
  shed,
  removed,
  harvested,
  unknown,
};

constexpr std::array state_names{"planned", "appeared", "bud", "flower", "floral_aborted", "green",
                                 "ripe", "aborted", "shed", "removed", "harvested", "unknown"};
constexpr std::array terminal_exits{State::aborted, State::shed, State::removed, State::harvested};

constexpr std::size_t index(OrganKind kind) { return static_cast<std::size_t>(kind); }
constexpr std::size_t index(State state) { return static_cast<std::size_t>(state); }
constexpr const char* name(State state) { return state_names[index(state)]; }

struct Transition {
  const char* name;
  OrganKind target;
  State from;
  State other_from;
  State to;
};

using enum State;
using enum OrganKind;
constexpr Transition transitions[]{
    {"appear_shoot", shoot, planned, planned, appeared},
    {"appear_node", node, planned, planned, appeared},
    {"appear_truss", truss, planned, planned, appeared},
    {"appear_position", position, planned, planned, bud},
    {"anthesis", position, bud, bud, flower},
    {"floral_abort", position, bud, flower, floral_aborted},
    {"set", position, flower, flower, green},
    {"ripen", position, green, green, ripe},
    {"abort", position, green, green, aborted},
    {"shed", position, green, ripe, shed},
    {"remove", position, green, ripe, removed},
    {"harvest", position, green, ripe, harvested},
};

[[noreturn]] void reject(std::string_view context, std::string_view cause) {
  throw std::invalid_argument(std::string(context) + ": " + std::string(cause));
}

void fields(const json& object, std::initializer_list<const char*> expected, std::string_view context) {
  if (!object.is_object()) reject(context, "expected object");
  for (const auto* key : expected) {
    if (!object.contains(key)) reject(context, std::string("missing field ") + key);
  }
  if (object.size() != expected.size()) reject(context, "unexpected fields");
}

const json& array(const json& value, std::size_t min, std::size_t max, std::string_view context) {
  if (!value.is_array() || value.size() < min || value.size() > max)
    reject(context, "expected array within item bounds");
  return value;
}

const std::string& string(const json& value, std::string_view context) {
  if (!value.is_string()) reject(context, "expected string");
  return value.get_ref<const std::string&>();
}

constexpr bool ascii_alnum(char symbol) {
  return (symbol >= 'A' && symbol <= 'Z') || (symbol >= 'a' && symbol <= 'z') ||
         (symbol >= '0' && symbol <= '9');
}

const std::string& identifier(const json& value, std::string_view context) {
  const auto& id = string(value, context);
  if (id.empty() || id.size() > 64 || !ascii_alnum(id.front()) ||
      !std::ranges::all_of(id, [](char c) { return ascii_alnum(c) || c == '.' || c == '_' || c == '-'; }))
    reject(context, "invalid identifier");
  return id;
}

unsigned integer(const json& value, unsigned limit, std::string_view context) {
  if (value.is_number_unsigned()) {
    const auto number = value.get<json::number_unsigned_t>();
    if (number <= limit) return static_cast<unsigned>(number);
  } else if (value.is_number_integer()) {
    const auto number = value.get<json::number_integer_t>();
    if (number >= 0 && number <= static_cast<json::number_integer_t>(limit)) return static_cast<unsigned>(number);
  }
  reject(context, "expected nonnegative integer within bounds");
}

void evidence_text(const json& value, std::string_view context) {
  const auto& text = string(value, context);
  if (text.empty() || text.size() > 4 * 1024) reject(context, "evidence text length out of bounds");

  // A direct JSON caller may construct strings without going through the UTF-8 parser.
  std::size_t scalars = 0;
  for (std::size_t offset = 0; offset < text.size(); ++scalars) {
    const auto lead = static_cast<unsigned char>(text[offset++]);
    if (lead < 0x80) {
      if (lead < 0x20 || lead == 0x7f) reject(context, "control character in evidence text");
      continue;
    }
    unsigned remaining = 0;
    std::uint32_t scalar = 0;
    std::uint32_t minimum = 0;
    if (lead >= 0xc2 && lead <= 0xdf) {
      remaining = 1;
      scalar = lead & 0x1fU;
      minimum = 0x80;
    } else if (lead >= 0xe0 && lead <= 0xef) {
      remaining = 2;
      scalar = lead & 0x0fU;
      minimum = 0x800;
    } else if (lead >= 0xf0 && lead <= 0xf4) {
      remaining = 3;
      scalar = lead & 0x07U;
      minimum = 0x10000;
    } else {
      reject(context, "invalid evidence UTF-8");
    }
    if (text.size() - offset < remaining) reject(context, "truncated evidence UTF-8");
    for (unsigned next = 0; next < remaining; ++next) {
      const auto continuation = static_cast<unsigned char>(text[offset++]);
      if ((continuation & 0xc0U) != 0x80U) reject(context, "invalid evidence UTF-8");
      scalar = (scalar << 6) | (continuation & 0x3fU);
    }
    if (scalar < minimum || scalar > 0x10ffff || (scalar >= 0xd800 && scalar <= 0xdfff))
      reject(context, "invalid evidence Unicode scalar");
  }
  if (scalars > 1024) reject(context, "evidence text length out of bounds");
}

using IdIndex = std::map<std::string, std::size_t, std::less<>>;

std::size_t lookup(const IdIndex& ids, const std::string& id, std::string_view context) {
  const auto iter = ids.find(id);
  if (iter == ids.end()) reject(context, "unknown reference " + id);
  return iter->second;
}

// Each edge points from a prerequisite toward its dependent.
void check_acyclic(std::vector<unsigned> pending, const std::vector<std::vector<std::size_t>>& dependents,
                   std::string_view context) {
  std::vector<std::size_t> ready;
  for (std::size_t i = 0; i < pending.size(); ++i) {
    if (pending[i] == 0) ready.push_back(i);
  }
  for (std::size_t i = 0; i < ready.size(); ++i) {
    for (const auto child : dependents[ready[i]]) {
      if (--pending[child] == 0) ready.push_back(child);
    }
  }
  if (ready.size() != pending.size()) reject(context, "cyclic dependencies");
}

struct Provenance {
  IdIndex ids;
  json normalized = json::array();
};

const std::string& cited(const json& value, const Provenance& sources, std::string_view context) {
  const auto& id = identifier(value, context);
  lookup(sources.ids, id, context);
  return id;
}

Provenance provenance(const json& records) {
  Provenance sources;
  const auto& rows = array(records, 1, 256, "envelope.provenance");
  std::vector<unsigned> pending(rows.size());
  std::vector<std::vector<std::size_t>> dependents(rows.size());
  std::vector<std::vector<std::string>> dependencies(rows.size());

  for (std::size_t i = 0; i < rows.size(); ++i) {
    const auto& row = rows[i];
    if (!row.is_object() || !row.contains("kind")) reject("envelope.provenance", "expected record with kind");
    const auto& kind = string(row["kind"], "envelope.provenance.kind");
    if (kind == "derived") {
      fields(row, {"id", "kind", "source", "locator", "inputs"}, "envelope.provenance");
      for (const auto& input : array(row["inputs"], 1, 32, "envelope.provenance.inputs"))
        dependencies[i].push_back(identifier(input, "envelope.provenance.inputs"));
      std::ranges::sort(dependencies[i]);
      if (std::ranges::adjacent_find(dependencies[i]) != dependencies[i].end())
        reject("envelope.provenance.inputs", "duplicate dependency");
    } else {
      fields(row, {"id", "kind", "source", "locator"}, "envelope.provenance");
      if (kind != "synthetic" && kind != "user_prescribed" && kind != "measured")
        reject("envelope.provenance.kind", "unsupported kind");
    }
    const auto& id = identifier(row["id"], "envelope.provenance.id");
    if (!sources.ids.emplace(id, i).second) reject("envelope.provenance", "duplicate ID " + id);
    evidence_text(row["source"], "envelope.provenance.source");
    evidence_text(row["locator"], "envelope.provenance.locator");
  }
  for (std::size_t i = 0; i < rows.size(); ++i) {
    for (const auto& dependency : dependencies[i]) {
      dependents[lookup(sources.ids, dependency, "envelope.provenance.inputs")].push_back(i);
      ++pending[i];
    }
  }
  check_acyclic(std::move(pending), dependents, "envelope.provenance");

  for (const auto& [id, i] : sources.ids) {
    auto row = rows[i];
    if (!dependencies[i].empty()) row["inputs"] = std::move(dependencies[i]);
    sources.normalized.push_back(std::move(row));
  }
  return sources;
}

struct Organ {
  OrganKind kind;
  std::optional<std::size_t> parent;
};

struct Graph {
  IdIndex ids;
  std::vector<Organ> organs;
  unsigned capacity = 0;
};

Graph inventory(const json& value, const Provenance& sources) {
  fields(value, {"shoots", "nodes", "trusses", "positions"}, "topology.inventory");
  Graph result;
  std::vector<std::optional<std::string>> parents;
  std::size_t roots = 0;
  for (std::size_t type = 0; type < std::size(organ_fields); ++type) {
    const auto kind = static_cast<OrganKind>(type);
    const auto& spec = organ_fields[type];
    const auto context = std::string("topology.") + spec.plural;
    const auto& rows = array(value[spec.plural], kind == shoot ? 1 : 0, spec.limit, context);
    for (const auto& row : rows) {
      fields(row, {"id", spec.parent, "provenance"}, context);
      const auto& id = identifier(row["id"], context);
      cited(row["provenance"], sources, context + "." + id);
      if (!result.ids.emplace(id, result.organs.size()).second) reject("topology.inventory", "duplicate ID " + id);
      result.organs.push_back({kind, std::nullopt});
      if (kind == shoot && row[spec.parent].is_null()) {
        parents.push_back(std::nullopt);
        ++roots;
      } else {
        parents.push_back(identifier(row[spec.parent], context + "." + id));
      }
    }
    if (kind == position) result.capacity = static_cast<unsigned>(rows.size());
  }
  if (roots != 1) reject("topology.inventory", "expected exactly one root shoot");
  std::vector<unsigned> pending(result.organs.size());
  std::vector<std::vector<std::size_t>> dependents(result.organs.size());
  for (const auto& [id, i] : result.ids) {
    if (!parents[i]) continue;
    auto& organ = result.organs[i];
    const auto parent = lookup(result.ids, *parents[i], "topology.parent of " + id);
    if (result.organs[parent].kind != organ_fields[index(organ.kind)].parent_kind)
      reject("topology.inventory", "parent has wrong kind for " + id);
    organ.parent = parent;
    pending[i] = 1;
    dependents[parent].push_back(i);
  }
  check_acyclic(std::move(pending), dependents, "topology.inventory");
  return result;
}

State position_state(const json& value, bool complete, const std::string& id) {
  const auto& label = string(value, "opening.position " + id);
  const auto found = std::ranges::find_if(state_names, [&](const char* candidate) { return label == candidate; });
  if (found == state_names.end() || label == name(planned) || label == name(appeared) ||
      (complete && label == name(unknown)))
    reject("opening", "invalid position state for " + id);
  return static_cast<State>(found - state_names.begin());
}

std::vector<State> opening_states(const json& declared, const Graph& graph, const Provenance& sources, bool complete) {
  std::vector<State> states(graph.organs.size(), planned);
  for (std::size_t type = 0; type < std::size(organ_fields); ++type) {
    const auto kind = static_cast<OrganKind>(type);
    const auto& spec = organ_fields[type];
    const auto context = std::string("opening.") + spec.plural;
    for (const auto& row : array(declared[spec.plural], 0, spec.limit, context)) {
      if (kind == position) {
        fields(row, {"id", "state", "provenance"}, "opening.positions");
      } else {
        fields(row, {"id", "provenance"}, "opening organs");
      }
      const auto& id = identifier(row["id"], "opening.id");
      cited(row["provenance"], sources, context + "." + id);
      const auto i = lookup(graph.ids, id, "opening");
      if (graph.organs[i].kind != kind) reject("opening", "wrong organ kind for " + id);
      if (states[i] != planned) reject("opening", "duplicate ID " + id);
      states[i] = kind == position ? position_state(row["state"], complete, id) : appeared;
    }
  }
  for (const auto& [id, i] : graph.ids) {
    const auto parent = graph.organs[i].parent;
    if (states[i] != planned && parent && states[*parent] != appeared)
      reject("opening", "parent has not appeared for " + id);
  }
  return states;
}

struct Event {
  const json* row;
  unsigned day;
  unsigned order;
  std::size_t organ;
  const Transition* transition;
};

std::vector<Event> ordered_events(const json& rows, unsigned first_day, unsigned last_day, const Graph& graph,
                                  const Provenance& sources, std::set<std::string>& ids, const char* phase) {
  std::vector<Event> events;
  events.reserve(rows.size());
  const auto scope = std::string(phase) + " event";
  for (const auto& row : rows) {
    fields(row, {"id", "day", "order", "kind", "target_id", "provenance"}, scope);
    const auto& id = identifier(row["id"], scope + ".id");
    const auto context = scope + " " + id;
    if (!ids.insert(id).second) reject(context, "duplicate ID");
    cited(row["provenance"], sources, context + ".provenance");
    const auto day = integer(row["day"], max_day, context + ".day");
    const auto order = integer(row["order"], max_order, context + ".order");
    if (day < first_day || day > last_day) reject(context, "day outside phase");
    const auto& target = identifier(row["target_id"], context + ".target_id");
    const auto organ = lookup(graph.ids, target, context);
    const auto& action = string(row["kind"], context + ".kind");
    const auto* transition = std::ranges::find_if(transitions, [&](const Transition& entry) {
      return action == entry.name;
    });
    if (transition == std::end(transitions)) reject(context, "unsupported kind");
    if (graph.organs[organ].kind != transition->target) reject(context, "target has wrong kind");
    events.push_back({&row, day, order, organ, transition});
  }
  const auto key = [](const Event& event) { return std::pair{event.day, event.order}; };
  std::ranges::sort(events, {}, key);
  if (const auto tie = std::ranges::adjacent_find(events, {}, key); tie != events.end())
    reject(scope, "duplicate (day, order) at day " + std::to_string(tie->day) + ", order " +
                        std::to_string(tie->order));
  return events;
}

using ExitCounts = std::array<unsigned, terminal_exits.size()>;

unsigned sum(const ExitCounts& exits) {
  unsigned total = 0;
  for (const auto count : exits) total += count;
  return total;
}

json exit_object(const ExitCounts& exits) {
  auto row = json::object();
  for (std::size_t i = 0; i < exits.size(); ++i) row[name(terminal_exits[i])] = exits[i];
  return row;
}

struct Counts {
  std::array<unsigned, state_names.size()> positions{};
  std::array<unsigned, index(position)> structures{};
  unsigned capacity = 0;

  unsigned at(State state) const { return positions[index(state)]; }
  unsigned standing() const { return at(green) + at(ripe); }
  unsigned floral() const { return at(bud) + at(flower) + at(floral_aborted); }
  unsigned known_appeared() const { return capacity - at(planned) - at(unknown); }

  ExitCounts exits() const {
    ExitCounts result{};
    for (std::size_t i = 0; i < result.size(); ++i) result[i] = at(terminal_exits[i]);
    return result;
  }

  Counts(const Graph& graph, const std::vector<State>& states) : capacity(graph.capacity) {
    for (std::size_t i = 0; i < states.size(); ++i) {
      const auto kind = graph.organs[i].kind;
      if (kind == position) {
        ++positions[index(states[i])];
      } else if (states[i] == appeared) {
        ++structures[index(kind)];
      }
    }
  }

  void apply(OrganKind kind, State before, State after) {
    if (kind == position) {
      if (at(before) == 0) throw std::logic_error("position accounting underflow");
      --positions[index(before)];
      ++positions[index(after)];
    } else {
      ++structures[index(kind)];
    }
  }
};

struct OpeningStock {
  unsigned standing = 0;
  ExitCounts exits{};
};

struct LedgerTotals {
  unsigned sets = 0;
  ExitCounts exits{};

  void record(State after) {
    if (after == green) ++sets;
    const auto found = std::ranges::find(terminal_exits, after);
    if (found != terminal_exits.end())
      ++exits[static_cast<std::size_t>(found - terminal_exits.begin())];
  }
};

unsigned known_set(const OpeningStock& opening, const LedgerTotals& phase) {
  return opening.standing + sum(opening.exits) + phase.sets;
}

ExitCounts known_exits(const OpeningStock& opening, const LedgerTotals& phase) {
  ExitCounts total{};
  for (std::size_t i = 0; i < total.size(); ++i) total[i] = opening.exits[i] + phase.exits[i];
  return total;
}

void check_inventory(const Counts& counts, const OpeningStock& opening, const LedgerTotals& phase) {
  const auto standing = counts.standing();
  const auto exits = known_exits(opening, phase);
  const auto issued = known_set(opening, phase);
  if (counts.known_appeared() != counts.floral() + issued ||
      counts.capacity != counts.at(planned) + counts.at(unknown) + counts.floral() + issued ||
      opening.standing + phase.sets != standing + sum(phase.exits) ||
      issued != standing + sum(exits) || exits != counts.exits())
    throw std::logic_error("prescribed architecture inventory accounting mismatch");
}

void apply(const Event& event, const Graph& graph, std::vector<State>& states, Counts& counts,
           LedgerTotals& phase, const char* phase_name, json& ledger) {
  const auto& organ = graph.organs[event.organ];
  const auto before = states[event.organ];
  const auto& transition = *event.transition;
  const auto& id = (*event.row)["id"].get_ref<const std::string&>();
  if (before != transition.from && before != transition.other_from)
    reject(std::string(phase_name) + " event " + id, std::string("transition from ") + name(before) + " is not permitted");
  if (before == planned && organ.parent && states[*organ.parent] != appeared)
    reject(std::string(phase_name) + " event " + id, "parent has not appeared");

  states[event.organ] = transition.to;
  counts.apply(organ.kind, before, transition.to);
  phase.record(transition.to);
  auto row = *event.row;
  row["phase"] = phase_name;
  row["before"] = name(before);
  row["after"] = name(transition.to);
  ledger.push_back(std::move(row));
}

json snapshot_state(const Graph& graph, const std::vector<State>& states) {
  json result{{"shoots", json::array()}, {"nodes", json::array()}, {"trusses", json::array()},
              {"positions", json::array()}};
  for (const auto& [id, i] : graph.ids) {
    const auto kind = graph.organs[i].kind;
    if (kind == position) {
      result["positions"].push_back({{"id", id}, {"state", name(states[i])}});
    } else if (states[i] == appeared) {
      result[organ_fields[index(kind)].plural].push_back(id);
    }
  }
  return result;
}

json summary(const Counts& counts, const OpeningStock& opening, const LedgerTotals& run, bool complete,
             json day) {
  const auto issued = known_set(opening, run);
  return {{"day", std::move(day)},
          {"appeared_shoots", counts.structures[index(shoot)]},
          {"appeared_nodes", counts.structures[index(node)]},
          {"appeared_trusses", counts.structures[index(truss)]},
          {"planned_capacity", counts.capacity},
          {"appeared_positions", counts.known_appeared()},
          {"planned_positions", counts.at(planned)},
          {"unknown_positions", counts.at(unknown)},
          {"buds", counts.at(bud)},
          {"flowers", counts.at(flower)},
          {"floral_aborted", counts.at(floral_aborted)},
          {"attached_green", counts.at(green)},
          {"attached_ripe", counts.at(ripe)},
          {"standing", counts.standing()},
          {"never_issued", counts.at(planned) + counts.floral()},
          {"opening_standing", opening.standing},
          {"run_set", run.sets},
          {"opening_known_exits", exit_object(opening.exits)},
          {"run_exits", exit_object(run.exits)},
          {"known_lifetime_set", issued},
          {"lifetime_set", complete ? json(issued) : json(nullptr)},
          {"lifetime_exits", complete ? exit_object(known_exits(opening, run)) : json(nullptr)}};
}

}  // namespace

json evaluate(const json& scenario) {
  fields(scenario, {"schema", "scenario_id", "start_day", "end_day", "provenance", "schedule_provenance",
                    "inventory", "opening", "events"},
         "envelope");
  if (string(scenario["schema"], "envelope.schema") != input_schema) reject("envelope", "unsupported schema");
  const auto& id = identifier(scenario["scenario_id"], "envelope.scenario_id");
  const auto start = integer(scenario["start_day"], max_day, "envelope.start_day");
  const auto end = integer(scenario["end_day"], max_day, "envelope.end_day");
  if (end < start) reject("envelope", "end_day is before start_day");

  const auto& opening = scenario["opening"];
  fields(opening, {"history", "provenance", "shoots", "nodes", "trusses", "positions", "events"}, "opening");
  const auto& history = string(opening["history"], "opening.history");
  const bool complete = history == "complete";
  if (!complete && history != "partial") reject("opening", "unsupported history mode");
  const auto& prefix_rows = array(opening["events"], 0, max_events, "opening.events");
  const auto& run_rows = array(scenario["events"], 0, max_events - prefix_rows.size(), "events");
  if ((!complete || start == 0) && !prefix_rows.empty())
    reject("opening.events", "opening history events are unavailable in this mode or day window");

  auto sources = provenance(scenario["provenance"]);
  const auto& schedule_source = cited(scenario["schedule_provenance"], sources, "envelope.schedule_provenance");
  const auto& opening_source = cited(opening["provenance"], sources, "opening.provenance");
  const auto graph = inventory(scenario["inventory"], sources);
  const auto declared = opening_states(opening, graph, sources, complete);
  std::set<std::string> event_ids;
  const auto prefix = ordered_events(prefix_rows, 0, std::max(start, 1U) - 1, graph, sources, event_ids, "opening");
  const auto events = ordered_events(run_rows, start, end, graph, sources, event_ids, "run");

  auto states = complete ? std::vector<State>(graph.organs.size(), planned) : declared;
  Counts counts(graph, states);
  auto ledger = json::array();
  auto daily = json::array();
  ledger.get_ref<json::array_t&>().reserve(prefix.size() + events.size());
  daily.get_ref<json::array_t&>().reserve(end - start + 1);

  LedgerTotals pre_start;
  for (const auto& event : prefix) {
    apply(event, graph, states, counts, pre_start, "opening", ledger);
    check_inventory(counts, {}, pre_start);
  }
  if (states != declared) {
    for (const auto& [organ_id, i] : graph.ids) {
      if (states[i] != declared[i]) reject("opening", "prefix disagrees with state of " + organ_id);
    }
  }

  const OpeningStock initial{counts.standing(), counts.exits()};
  LedgerTotals run;
  check_inventory(counts, initial, run);
  auto opening_snapshot = snapshot_state(graph, states);
  auto opening_summary = summary(counts, initial, run, complete, nullptr);
  auto next = events.begin();
  for (auto day = start; day <= end; ++day) {
    while (next != events.end() && next->day == day) {
      apply(*next, graph, states, counts, run, "run", ledger);
      check_inventory(counts, initial, run);
      ++next;
    }
    check_inventory(counts, initial, run);
    daily.push_back(summary(counts, initial, run, complete, day));
  }

  return {{"schema", result_schema},
          {"scenario_id", id},
          {"start_day", start},
          {"end_day", end},
          {"history", history},
          {"schedule_provenance", schedule_source},
          {"opening_provenance", opening_source},
          {"provenance", std::move(sources.normalized)},
          {"opening", std::move(opening_summary)},
          {"opening_state", std::move(opening_snapshot)},
          {"daily", std::move(daily)},
          {"closing_state", snapshot_state(graph, states)},
          {"ledger", std::move(ledger)}};
}

}  // namespace cropsim::research::prescribed_architecture_v1
