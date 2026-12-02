#include <algorithm>
#include <cstdint>
#include <filesystem>
#include <string>

#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_string.hpp>

#include "cropsim/foundation/status.hpp"
#include "cropsim/sim/simulation.hpp"

using Catch::Matchers::ContainsSubstring;
using cropsim::foundation::ErrorCode;
using cropsim::foundation::ErrorException;
using cropsim::sim::Day;
using cropsim::sim::Json;
using cropsim::sim::Mesh;
using cropsim::sim::Organ;
using cropsim::sim::Simulation;
using cropsim::sim::read_document;

namespace {
Json reference_input() {
  const auto root = std::filesystem::path(CROPSIM_GOLDEN_DIR).parent_path().parent_path();
  const auto directory = root / "tests/data/single_plant/event_acceptance";
  auto input = read_document((directory / "rx958-reference.json").string());
  input["template"] = (directory / input.at("template").get<std::string>()).lexically_normal().string();
  return input;
}

bool live_leaf(const Organ& organ) {
  return organ.type == "leaf" && !organ.harvested && !organ.removed && organ.area > 0;
}

const Organ& leaf_in(const Day& opening) {
  const auto leaf = std::ranges::find_if(opening.organs, live_leaf);
  REQUIRE(leaf != opening.organs.end());
  return *leaf;
}

Json action(const char* id, const char* phase, const char* kind, int day, uint32_t organ_id) {
  return {{"id", id}, {"day", day}, {"phase", phase}, {"action", kind},
          {"target", {{"kind", "organ"}, {"id", organ_id}}}};
}

void check_refusal(Simulation& simulation, int day, ErrorCode expected, const char* detail) {
  try {
    simulation.run_to(day);
    FAIL("committed unexpectedly through day " << day);
  } catch (const ErrorException& failure) {
    CHECK(failure.error().code == expected);
    CHECK_THAT(std::string(failure.what()), ContainsSubstring(detail));
  }
}

struct FruitBoundary {
  int day;
  uint32_t id;
  uint32_t truss;
};

FruitBoundary first_fruit(const Simulation& reference, double maturity) {
  for (int day = 1; day <= reference.current_day(); ++day)
    for (const auto& organ : reference.at(day).organs)
      if (organ.type == "fruit" && organ.maturity >= maturity && !organ.removed && !organ.harvested)
        return {day, organ.id, organ.parent};
  FAIL("reference did not produce the required fruit boundary");
  return {};
}

bool has_triangles(const Mesh& mesh, uint32_t id) {
  return std::ranges::any_of(mesh.indices, [&](uint32_t corner) {
    return mesh.vertices.at(corner).organ_id == id;
  });
}
} // namespace

TEST_CASE("Management day refused at the byte limit can resume exactly once", "[management-acceptance]") {
  auto input = reference_input();
  Simulation reference(input);
  reference.run_to(90);
  const auto fruit = first_fruit(reference, 0);
  const auto& opening = reference.at(fruit.day - 1);
  const auto& leaf = leaf_in(opening);
  const auto second = std::ranges::find_if(opening.organs, [&](const Organ& other) {
    return live_leaf(other) && other.id != leaf.id;
  });
  REQUIRE(second != opening.organs.end());
  input["management"]["events"] =
      Json::array({action("late-leaf", "end_of_day", "prune", fruit.day, second->id),
                   action("opening-leaf", "start_of_day", "prune", fruit.day, leaf.id)});
  Simulation continuous(input);
  continuous.run_to(fruit.day - 1);
  const auto opening_bytes = continuous.state_bytes();
  const auto used_before = continuous.diagnostics().at("used_parameters");
  continuous.run_to(fruit.day);
  const auto expected = continuous.bundle();
  REQUIRE(continuous.state_bytes() > opening_bytes);
  REQUIRE(used_before != expected["manifest"]["used_parameters"]);

  input["memory_budget_bytes"] = opening_bytes;
  Simulation bounded(input);
  bounded.run_to(fruit.day - 1);
  const auto prefix = bounded.bundle();
  REQUIRE(bounded.state_bytes() == opening_bytes);
  REQUIRE(prefix["continuation"]["management"]["next_event"] == 0);
  auto reopened = Simulation::from_bundle(read_document(prefix.dump()));
  REQUIRE(reopened.bundle() == prefix);
  for (auto* subject : {&bounded, &reopened}) {
    for (int attempt = 0; attempt < 2; ++attempt) {
      check_refusal(*subject, fruit.day, ErrorCode::out_of_memory, "memory budget");
      CHECK(subject->bundle() == prefix);
    }
  }

  // Change only the execution budget after closing the limited handle.
  auto retry_input = prefix;
  retry_input["run_spec"]["memory_budget_bytes"] = continuous.state_bytes();
  retry_input["manifest"]["memory_budget_bytes"] = continuous.state_bytes();
  auto retry = Simulation::from_bundle(read_document(retry_input.dump()));
  retry.run_to(fruit.day);
  const auto committed = retry.bundle();
  CHECK(committed["frames"] == expected["frames"]);
  CHECK(committed["continuation"] == expected["continuation"]);
  CHECK(committed["manifest"]["used_parameters"] == expected["manifest"]["used_parameters"]);
  CHECK(committed["manifest"]["state_bytes"] == expected["manifest"]["state_bytes"]);
  CHECK(committed["continuation"]["management"]["next_event"] == 2);
}

TEST_CASE("Invalid phase eligibility leaves the pending day and its provenance untouched",
          "[management-acceptance]") {
  auto input = reference_input();
  Simulation reference(input);
  reference.run_to(90);
  const auto fruit = first_fruit(reference, 0);
  const auto& opening = reference.at(fruit.day - 1);
  const auto leaf = leaf_in(opening).id;
  REQUIRE(std::ranges::none_of(opening.organs, [&](const Organ& organ) { return organ.id == fruit.id; }));
  input["management"]["events"] =
      Json::array({action("valid-opening-prune", "start_of_day", "prune", fruit.day, leaf)});
  std::string expected;
  SECTION("A target born later the same day is absent at opening") {
    input["management"]["events"].push_back(
        action("too-early", "start_of_day", "prune", fruit.day, fruit.id));
    expected = "does not exist in this phase";
  }
  SECTION("After growth the new fruit exists and still cannot be harvested") {
    input["management"]["events"].push_back(
        action("still-unripe", "end_of_day", "harvest", fruit.day, fruit.id));
    expected = "ripe tomato fruit";
  }
  Simulation subject(input);
  subject.run_to(fruit.day - 2);
  // The earlier successful day commits before the scheduled day fails.
  check_refusal(subject, fruit.day, ErrorCode::validation, expected.c_str());
  REQUIRE(subject.current_day() == fruit.day - 1);
  auto independent_prefix = Simulation(input);
  independent_prefix.run_to(fruit.day - 1);
  const auto saved = independent_prefix.bundle();
  CHECK(subject.bundle() == saved);
  auto reopened = Simulation::from_bundle(read_document(saved.dump()));
  for (auto* attempt : {&subject, &reopened}) {
    check_refusal(*attempt, fruit.day, ErrorCode::validation, expected.c_str());
    CHECK(attempt->bundle() == saved);
  }
}

TEST_CASE("Committed harvest and prune boundaries control native mesh visibility",
          "[management-acceptance]") {
  auto input = reference_input();
  Simulation reference(input);
  reference.run_to(145);
  const auto ripe = first_fruit(reference, 1 - 1e-9);
  const int prune_day = ripe.day + 1;
  const auto leaf = leaf_in(reference.at(ripe.day - 1)).id;
  const auto& fruit_frame = reference.at(ripe.day);
  const auto sibling = std::ranges::find_if(fruit_frame.organs, [&](const Organ& organ) {
    return organ.type == "fruit" && organ.parent == ripe.truss && organ.id != ripe.id &&
           organ.radius > 0;
  });
  REQUIRE(sibling != fruit_frame.organs.end());
  input["management"]["events"] =
      Json::array({action("remove-truss", "start_of_day", "prune", prune_day, ripe.truss),
                   action("pick-ripe", "end_of_day", "harvest", ripe.day, ripe.id),
                   action("remove-leaf", "end_of_day", "prune", ripe.day, leaf)});
  Simulation subject(input);
  subject.run_to(prune_day);
  const auto saved = subject.bundle();
  for (int lod = 0; lod <= 3; ++lod) {
    CAPTURE(lod);
    const auto opening = subject.mesh(ripe.day - 1, 0, lod, 0, .5);
    const auto closing = subject.mesh(ripe.day - 1, 0, lod, 0, 1);
    for (const auto id : {ripe.id, leaf}) {
      CHECK(opening.organ_classes.contains(id));
      CHECK(has_triangles(opening, id));
      CHECK_FALSE(closing.organ_classes.contains(id));
      CHECK_FALSE(has_triangles(closing, id));
    }
    const auto midway = subject.mesh(ripe.day, 0, lod, 0, .5);
    const auto pruned = subject.mesh(prune_day, 0, lod);
    for (const auto id : {ripe.truss, sibling->id}) {
      CHECK(midway.organ_classes.contains(id));
      CHECK(has_triangles(midway, id));
      CHECK_FALSE(pruned.organ_classes.contains(id));
      CHECK_FALSE(has_triangles(pruned, id));
    }
  }
  CHECK(subject.bundle() == saved);
  auto restored = Simulation::from_bundle(read_document(saved.dump()));
  restored.run_to(prune_day + 1);
  subject.run_to(prune_day + 1);
  CHECK(subject.bundle() == restored.bundle());
}
