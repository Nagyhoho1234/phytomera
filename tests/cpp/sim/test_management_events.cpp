#include <algorithm>
#include <filesystem>

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_string.hpp>

#include "cropsim/sim/simulation.hpp"

using Catch::Matchers::ContainsSubstring;
using cropsim::sim::Day;
using cropsim::sim::Json;
using cropsim::sim::read_document;
using cropsim::sim::Simulation;

namespace {
const auto root = std::filesystem::path(__FILE__).parent_path().parent_path().parent_path().parent_path();

Json spec(const std::string& variant = "S") {
  return {{"run_spec_version", 2},
          {"template", (root / "data/crops/tomato/tomato.yaml").string()},
          {"paramset", "rx958_managed_reference"},
          {"variant", variant},
          // organ ids and day-29 geometry below belong to the frozen version-1 architecture
          {"model_profile",
           {{"id", variant == "S" ? "reduced-dm" : variant == "B" ? "botanical" : "fractal-anchored"}, {"version", 1}}},
          {"seed", 42},
          {"scenario", {{"harvest", "keep_ripe"}, {"leaf_removal", false}}}};
}

Json organ_event(const std::string& id, int day, const std::string& phase, const std::string& action,
                 uint32_t organ_id) {
  return {{"id", id},
          {"day", day},
          {"phase", phase},
          {"action", action},
          {"target", {{"kind", "organ"}, {"id", organ_id}}}};
}

Json top_event(const std::string& id, int day) {
  return {{"id", id},
          {"day", day},
          {"phase", "start_of_day"},
          {"action", "top"},
          {"target", {{"kind", "primary_shoot"}}}};
}

Json effects(const Day& day) {
  auto result = Json::array();
  for (const auto& event : day.events)
    if (event.at("kind") == "management") result.push_back(event);
  return result;
}

void check_closure(const Day& day) {
  CHECK(day.seed_source_dry_g + day.assimilated_dry_g ==
        Catch::Approx(day.dry_biomass_g + day.reserve_dry_g + day.respired_dry_g + day.harvest_dry_g +
                      day.removed_dry_g)
            .epsilon(1e-10));
}

struct RipeFruit {
  int day;
  uint32_t id, truss;
};

RipeFruit first_ripe(const Simulation& reference) {
  for (int day = 1; day <= reference.current_day(); ++day)
    for (const auto& organ : reference.at(day).organs)
      if (organ.type == "fruit" && !organ.harvested && !organ.removed && organ.maturity >= 1. - 1e-9)
        return {day, organ.id, organ.parent};
  FAIL("reference has no ripe fruit");
  return {};
}
} // namespace

TEST_CASE("SP03 eventless v2 preserves each v1 daily trajectory", "[management]") {
  for (const auto* variant : {"F", "B", "S"}) {
    auto old = spec(variant);
    auto upgraded = old;
    old["run_spec_version"] = 1;
    upgraded["management"]["events"] = Json::array();
    Simulation v1(old), v2(upgraded);
    v1.run_to(105);
    v2.run_to(105);
    CHECK(v1.bundle().at("format") == "cropsim-run-2");
    const auto new_bundle = v2.bundle();
    CHECK(new_bundle.at("format") == "cropsim-run-3");
    CHECK(new_bundle.at("frames") == v1.bundle().at("frames"));
    CHECK(Simulation::from_bundle(new_bundle).bundle() == new_bundle);
    auto tampered = new_bundle;
    tampered["continuation"]["cumulative_harvest"] = 123;
    CHECK_THROWS_WITH(Simulation::from_bundle(tampered), ContainsSubstring("/cumulative_harvest"));
  }
}

TEST_CASE("SP03 topping and two-phase pruning execute in sorted order and resume once", "[management]") {
  const auto fixtures = root / "tests/data/single_plant/events";
  auto input = read_document((fixtures / "rx958-top-and-prune.json").string());
  input["template"] = (fixtures / input.at("template").get<std::string>()).lexically_normal().string();
  Simulation continuous(input);
  continuous.run_to(42);
  auto resumed_before = Simulation::from_bundle(continuous.bundle());
  continuous.run_to(43);
  const auto records = effects(continuous.at(43));
  REQUIRE(records.size() == 4);
  CHECK(records[0].at("id") == "stop-primary");
  CHECK(records[0].at("dry_mass_g") == 0);
  CHECK(records[0].at("affected_organ_ids").empty());
  CHECK(records[1].at("affected_organ_ids") == Json::array({5}));
  CHECK(records[2].at("affected_organ_ids") == Json::array({7}));
  CHECK(records[3].at("affected_organ_ids") == Json::array({9}));
  const auto manifest = continuous.diagnostics();
  CHECK(manifest.at("resolved_inputs").at("management_events")[0].at("id") == "stop-primary");
  CHECK(continuous.spec().at("management").at("events")[0].at("id") == "prune-after-growth");
  check_closure(continuous.at(43));

  const auto checkpoint = continuous.bundle();
  auto resumed_after = Simulation::from_bundle(checkpoint);
  CHECK(checkpoint.at("continuation").at("management").at("next_event") == 4);
  CHECK(checkpoint.at("continuation").at("management").at("primary_shoot_topped") == true);
  continuous.run_to(150);
  resumed_before.run_to(150);
  resumed_after.run_to(150);
  CHECK(resumed_before.bundle() == continuous.bundle());
  CHECK(resumed_after.bundle() == continuous.bundle());
  CHECK(continuous.at(150).leaf_count == continuous.at(42).leaf_count);
  CHECK(std::any_of(continuous.at(150).organs.begin(), continuous.at(150).organs.end(), [](const auto& o) {
    return o.type == "fruit" && o.birth > 43 && o.maturity >= 1. - 1e-9 && !o.removed;
  }));
  check_closure(continuous.at(150));

  auto tampered = checkpoint;
  tampered["continuation"]["management"]["next_event"] = 3;
  CHECK_THROWS_WITH(Simulation::from_bundle(tampered), ContainsSubstring("/next_event"));
  tampered = checkpoint;
  tampered["continuation"]["management"]["primary_shoot_topped"] = false;
  CHECK_THROWS_WITH(Simulation::from_bundle(tampered), ContainsSubstring("/primary_shoot_topped"));
  tampered = checkpoint;
  tampered["run_spec"]["management"]["events"][0]["id"] = "changed";
  CHECK_THROWS_WITH(Simulation::from_bundle(tampered), ContainsSubstring("/schedule_hash"));
  tampered = checkpoint;
  tampered["frames"][43]["events"].erase(0);
  CHECK_THROWS_WITH(Simulation::from_bundle(tampered), ContainsSubstring("management history"));
  tampered = checkpoint;
  tampered["format"] = "cropsim-run-2";
  CHECK_THROWS_WITH(Simulation::from_bundle(tampered), ContainsSubstring("/run_spec/run_spec_version"));
  tampered = checkpoint;
  tampered["continuation"]["leaf_progress"] = 0;
  CHECK_THROWS_WITH(Simulation::from_bundle(tampered), ContainsSubstring("/leaf_progress"));
  tampered = checkpoint;
  tampered["frames"][43]["metrics"]["removed_dry_g"] = 123.;
  tampered["frames"][43]["metrics"]["dry_biomass_g"] =
      checkpoint.at("frames")[43].at("metrics").at("dry_biomass_g").get<double>() +
      checkpoint.at("frames")[43].at("metrics").at("removed_dry_g").get<double>() - 123.;
  CHECK_THROWS_WITH(Simulation::from_bundle(tampered),
                    ContainsSubstring("ledger does not match organ stocks"));
  tampered = checkpoint;
  tampered["frames"][43]["metrics"]["reserve_dry_g"] = 123.;
  CHECK_THROWS_WITH(Simulation::from_bundle(tampered), ContainsSubstring("violates dry-matter closure"));
  tampered = checkpoint;
  tampered["manifest"]["resolved_inputs"]["management_events"][0]["id"] = "changed";
  CHECK_THROWS_WITH(Simulation::from_bundle(tampered), ContainsSubstring("/management_events"));
  tampered = checkpoint;
  tampered["frames"][43]["events"][1]["target"]["id"] = 5.0;
  CHECK_THROWS_WITH(Simulation::from_bundle(tampered), ContainsSubstring("management history"));
  tampered = checkpoint;
  tampered["format"] = "cropsim-run-2";
  tampered["run_spec"]["run_spec_version"] = 1;
  tampered["run_spec"].erase("management");
  tampered["run_spec"].erase("scenario_info");
  tampered["manifest"].erase("resolved_inputs");
  CHECK_THROWS_WITH(Simulation::from_bundle(tampered),
                    ContainsSubstring("cannot contain versioned management"));
  tampered["continuation"].erase("management");
  CHECK_THROWS_WITH(Simulation::from_bundle(tampered),
                    ContainsSubstring("versioned management frame records"));
}

TEST_CASE("SP03 start pruning excludes removed opening source and maintenance stock", "[management]") {
  auto input = spec();
  Simulation reference(input);
  reference.run_to(20);
  const int event_day = 14; // reference grows a new leaf on this day
  const auto& opening = reference.at(event_day - 1);
  REQUIRE(reference.at(event_day).leaf_count > opening.leaf_count);
  auto events = Json::array();
  double removed_dry = 0, removed_area = 0;
  for (const auto& organ : opening.organs)
    if ((organ.type == "leaf" || organ.type == "cotyledon") && !organ.removed) {
      events.push_back(
          organ_event("prune-" + std::to_string(organ.id), event_day, "start_of_day", "prune", organ.id));
      removed_dry += organ.dry_mass;
      removed_area += organ.area;
    }
  REQUIRE(removed_area > 0);
  REQUIRE(reference.at(event_day).assimilated_dry_g > opening.assimilated_dry_g);
  input["management"]["events"] = events;
  Simulation pruned(input);
  pruned.run_to(event_day);
  const auto& day = pruned.at(event_day);
  CHECK(day.leaf_count == reference.at(event_day).leaf_count);
  CHECK(day.assimilated_dry_g == opening.assimilated_dry_g);
  const auto maintenance = reference.diagnostics()
                               .at("used_parameters")
                               .at("maintenance_respiration_per_day")
                               .at("used_si_value")
                               .get<double>();
  const auto expected = std::min(opening.reserve_dry_g, (opening.dry_biomass_g - removed_dry) * maintenance);
  CHECK(day.respired_dry_g - opening.respired_dry_g == Catch::Approx(expected).margin(1e-11));
  CHECK(day.removed_dry_g == Catch::Approx(removed_dry));
  check_closure(day);
}

TEST_CASE("SP03 harvest and descendant pruning book each stock to the correct ledger once", "[management]") {
  auto input = spec();
  Simulation reference(input);
  reference.run_to(165);
  const auto ripe = first_ripe(reference);
  const auto& opening = reference.at(ripe.day - 1);
  const auto leaf = std::find_if(opening.organs.begin(), opening.organs.end(),
                                 [](const auto& o) { return o.type == "leaf" && !o.removed; });
  REQUIRE(leaf != opening.organs.end());
  input["scenario"]["harvest"] = "remove_ripe";
  input["management"] = {
      {"first_harvest_day", ripe.day + 2},
      {"events", Json::array({organ_event("prune-leaf", ripe.day, "end_of_day", "prune", leaf->id),
                              organ_event("export-fruit", ripe.day, "end_of_day", "harvest", ripe.id),
                              organ_event("prune-truss", ripe.day + 1, "end_of_day", "prune", ripe.truss)})}};
  Simulation managed(input);
  managed.run_to(ripe.day);
  auto resumed = Simulation::from_bundle(managed.bundle());
  managed.run_to(ripe.day + 2);
  resumed.run_to(ripe.day + 2);
  CHECK(resumed.bundle() == managed.bundle());
  const auto harvest = effects(managed.at(ripe.day));
  REQUIRE(harvest.size() == 2);
  CHECK(harvest[0].at("id") == "export-fruit");
  CHECK(harvest[1].at("id") == "prune-leaf");
  CHECK(managed.at(ripe.day).assimilated_dry_g == reference.at(ripe.day).assimilated_dry_g);
  CHECK(managed.at(ripe.day).harvest_dry_g == harvest[0].at("dry_mass_g").get<double>());
  const auto prune = effects(managed.at(ripe.day + 1)).at(0);
  const auto ids = prune.at("affected_organ_ids").get<std::vector<uint32_t>>();
  CHECK(std::find(ids.begin(), ids.end(), ripe.id) == ids.end());
  CHECK(std::find(ids.begin(), ids.end(), ripe.truss) != ids.end());
  CHECK(ids.size() > 2);
  const auto& after = managed.at(ripe.day + 2);
  CHECK(after.organs.at(ripe.id - 1).harvested);
  CHECK_FALSE(after.organs.at(ripe.id - 1).removed);
  for (const auto id : ids) {
    CHECK(after.organs.at(id - 1).removed);
    CHECK_FALSE(after.organs.at(id - 1).harvested);
  }
  CHECK(after.removed_dry_g ==
        Catch::Approx(prune.at("dry_mass_g").get<double>() + harvest[1].at("dry_mass_g").get<double>()));
  check_closure(after);
}

TEST_CASE("SP03 pruning before anthesis prevents new descendants of that truss", "[management]") {
  auto input = spec("B");
  input["management"]["events"] =
      Json::array({organ_event("prune-before-anthesis", 29, "start_of_day", "prune", 24)});
  Simulation pruned(input);
  pruned.run_to(135);
  const auto& day = pruned.at(135);
  REQUIRE(day.organs.at(23).type == "inflorescence");
  CHECK(day.organs.at(23).removed);
  CHECK(std::none_of(day.organs.begin(), day.organs.end(), [](const auto& o) { return o.parent == 24; }));
}

TEST_CASE("SP03 static invalid requests and failed event days do not publish partial work", "[management]") {
  auto input = spec();
  SECTION("Unsupported crops reject an otherwise valid action") {
    input["template"] = (root / "data/crops/maize/maize.yaml").string();
    input["paramset"] = "modern_hybrid";
    input.erase("scenario");
    input["management"]["events"] = Json::array({top_event("top", 20)});
    CHECK_THROWS_WITH(Simulation(input), ContainsSubstring("require a tomato template"));
  }
  SECTION("Repeated topping and duplicate targets reject during construction") {
    input["management"]["events"] = Json::array({top_event("one", 20), top_event("two", 21)});
    CHECK_THROWS_WITH(Simulation(input), ContainsSubstring("can be topped once"));
    input["management"]["events"] = Json::array(
        {organ_event("a", 19, "start_of_day", "prune", 5), organ_event("b", 19, "end_of_day", "prune", 5)});
    CHECK_THROWS_WITH(Simulation(input), ContainsSubstring("duplicate same-day target"));
    input["management"]["termination_day"] = 18;
    CHECK_THROWS_WITH(Simulation(input), ContainsSubstring("hard horizon"));
  }
  SECTION("Failed end event rolls back earlier prune, clocks, evidence and cursor") {
    input["management"]["events"] =
        Json::array({organ_event("early", 14, "start_of_day", "prune", 5),
                     organ_event("late", 14, "end_of_day", "harvest", 4294967295u)});
    Simulation failed(input);
    failed.run_to(13);
    const auto committed = failed.bundle();
    for (int attempt = 0; attempt < 2; ++attempt) {
      CHECK_THROWS_WITH(failed.run_to(14), ContainsSubstring("does not exist in this phase"));
      CHECK(failed.bundle() == committed);
    }
  }
  SECTION("Pruned ancestor and harvest conflict leaves all earlier days immutable") {
    Simulation reference(input);
    reference.run_to(165);
    const auto ripe = first_ripe(reference);
    input["management"]["events"] =
        Json::array({organ_event("truss", ripe.day, "start_of_day", "prune", ripe.truss),
                     organ_event("fruit", ripe.day, "end_of_day", "harvest", ripe.id)});
    Simulation failed(input);
    failed.run_to(ripe.day - 1);
    const auto committed = failed.bundle();
    CHECK_THROWS_WITH(failed.run_to(ripe.day), ContainsSubstring("subtree pruned by same-day event"));
    CHECK(failed.bundle() == committed);
  }
  SECTION("Forcing coverage failure occurs before any scheduled mutation") {
    input["environment"]["daily_temperature"] = std::vector<double>(12, 20.);
    input["management"]["events"] = Json::array({top_event("top", 12)});
    Simulation failed(input);
    failed.run_to(11);
    const auto committed = failed.bundle();
    CHECK_THROWS_WITH(failed.run_to(13), ContainsSubstring("/environment/daily_temperature"));
    CHECK(failed.bundle() == committed);
    REQUIRE_NOTHROW(failed.run_to(12));
    CHECK(effects(failed.at(12)).size() == 1);
  }
}
