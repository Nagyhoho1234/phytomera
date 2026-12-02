#include <algorithm>
#include <cstdint>
#include <filesystem>
#include <string>

#include <catch2/catch_test_macros.hpp>

#include "cropsim/foundation/status.hpp"
#include "cropsim/sim/simulation.hpp"

using cropsim::foundation::ErrorCode;
using cropsim::foundation::ErrorException;
using cropsim::sim::Json;
using cropsim::sim::Simulation;
using cropsim::sim::read_document;

namespace {
const auto source_root = std::filesystem::path(__FILE__).parent_path().parent_path().parent_path().parent_path();
const auto fixtures = source_root / "tests" / "data" / "single_plant" / "state";

Json spec(const char* name) {
  auto input = read_document((fixtures / name).string());
  input["template"] = (fixtures / input.at("template").get<std::string>()).lexically_normal().string();
  return input;
}

void expect_step_failure(Simulation& simulation, int target, ErrorCode code) {
  try {
    simulation.run_to(target);
    FAIL("run_to unexpectedly accepted day " << target);
  } catch (const ErrorException& failure) {
    REQUIRE(failure.error().code == code);
  }
}

uint64_t advance_to_tuber_initiation(Simulation& simulation) {
  for (int day = 1; day <= simulation.last_day(); ++day) {
    const auto previous_bytes = simulation.state_bytes();
    simulation.run_to(day);
    const auto& events = simulation.at(day).events;
    if (std::ranges::any_of(events, [](const Json& event) { return event.at("kind") == "tuber_initiation"; }))
      return previous_bytes;
  }
  FAIL("potato fixture did not initiate tubers");
  return 0;
}
} // namespace

TEST_CASE("Versioned forcing refusal preserves full state before a covered retry", "[single-plant-state]") {
  auto input = spec("tomato-managed.json");
  input["environment"] = {{"daily_temperature", {20, 21, 22, 23, 24, 21, 22, 24, 23, 21, 20, 22}}};
  Simulation subject(input), reference(input);
  subject.run_to(8);
  const auto prefix = subject.bundle();

  expect_step_failure(subject, 13, ErrorCode::validation);
  REQUIRE(subject.current_day() == 8);
  REQUIRE(subject.bundle() == prefix);
  expect_step_failure(subject, 13, ErrorCode::validation);
  REQUIRE(subject.bundle() == prefix);

  subject.run_to(12);
  reference.run_to(12);
  REQUIRE(subject.bundle() == reference.bundle());
}

TEST_CASE("Memory refusal leaves no trace at the potato tuber-initiation boundary", "[single-plant-state]") {
  auto input = spec("potato-safety.json");
  Simulation reference(input);
  const auto exact_budget = advance_to_tuber_initiation(reference);
  const int event_day = reference.current_day();
  REQUIRE(event_day > 1);
  REQUIRE(exact_budget >= 1024);
  REQUIRE(reference.state_bytes() > exact_budget);

  input["memory_budget_bytes"] = exact_budget;
  Simulation bounded(input);
  bounded.run_to(event_day - 1);
  REQUIRE(bounded.state_bytes() == exact_budget);
  const auto checkpoint = bounded.bundle();
  REQUIRE(checkpoint["manifest"]["state_bytes"] == exact_budget);
  REQUIRE(checkpoint["manifest"]["memory_budget_bytes"] == exact_budget);
  // The target exercises previously unused parameters before it attempts to commit the day.
  REQUIRE(checkpoint["manifest"]["used_parameters"] != reference.diagnostics()["used_parameters"]);

  SECTION("Same-handle retries preserve all frames, provenance and continuation") {
    expect_step_failure(bounded, event_day, ErrorCode::out_of_memory);
    REQUIRE(bounded.current_day() == event_day - 1);
    CHECK(bounded.diagnostics()["used_parameters"] == checkpoint["manifest"]["used_parameters"]);
    CHECK(bounded.bundle() == checkpoint);
    expect_step_failure(bounded, event_day, ErrorCode::out_of_memory);
    CHECK(bounded.bundle() == checkpoint);
  }

  SECTION("An exact-budget checkpoint reopens under its original limit") {
    auto reopened = Simulation::from_bundle(read_document(checkpoint.dump()));
    REQUIRE(reopened.bundle() == checkpoint);
    expect_step_failure(reopened, event_day, ErrorCode::out_of_memory);
    REQUIRE(reopened.bundle() == checkpoint);

    auto with_room = checkpoint;
    with_room["run_spec"]["memory_budget_bytes"] = reference.state_bytes();
    with_room["manifest"]["memory_budget_bytes"] = reference.state_bytes();
    auto retry = Simulation::from_bundle(read_document(with_room.dump()));
    retry.run_to(event_day);
    const auto retried = retry.bundle();
    const auto uninterrupted = reference.bundle();
    REQUIRE(retry.state_bytes() == reference.state_bytes());
    CHECK(retried["frames"] == uninterrupted["frames"]);
    CHECK(retried["continuation"] == uninterrupted["continuation"]);
    CHECK(retried["manifest"]["used_parameters"] == uninterrupted["manifest"]["used_parameters"]);
    const auto& events = retry.at(event_day).events;
    CHECK(std::ranges::count_if(events, [](const Json& event) { return event.at("kind") == "tuber_initiation"; }) == 1);
  }
}

TEST_CASE("Late parameter validation leaves tuber initiation pending on retry", "[single-plant-state]") {
  auto input = spec("potato-safety.json");
  Simulation reference(input);
  advance_to_tuber_initiation(reference);
  const int event_day = reference.current_day();

  // This parameter is first needed by developing tubers, after the candidate graph has been created.
  input["overrides"] = {{"/phenology/simulation/fruit_radius_m", {{"v", -1}, {"unit", "m"}, {"conf", "D"}}}};
  Simulation subject(input);
  subject.run_to(event_day - 1);
  const auto prefix = subject.bundle();
  expect_step_failure(subject, event_day, ErrorCode::validation);
  CHECK(subject.bundle() == prefix);
  expect_step_failure(subject, event_day, ErrorCode::validation);
  REQUIRE(subject.bundle() == prefix);
}

TEST_CASE("Geometry and scan observations preserve committed history and future steps", "[single-plant-state]") {
  const auto input = spec("tomato-managed.json");
  Simulation observed(input), reference(input);
  observed.run_to(48);
  const auto before = observed.bundle();
  constexpr int observed_day = 42;
  const auto mesh = observed.mesh(observed_day, 0, 1, 0, .5);
  REQUIRE_FALSE(mesh.vertices.empty());
  CHECK_FALSE(mesh.organ_classes.empty());
  const Json scanner{{"positions", {{1.8, 0, 1.3}, {0, -1.8, 1.3}}},
                     {"target", {0, 0, .4}}, {"fov_deg", 60}, {"angular_step_deg", 3}};
  const auto points = cropsim::sim::scan(mesh, scanner, observed_day, 11);
  REQUIRE_FALSE(points.empty());
  const auto plant_returns = std::ranges::count_if(points, [](const auto& point) { return point.organ_id != 0; });
  REQUIRE(plant_returns > 0);
  CHECK(std::ranges::all_of(points, [&](const auto& point) {
    return point.day == observed_day && (point.organ_id == 0 || mesh.organ_classes.contains(point.organ_id));
  }));
  REQUIRE_THROWS(observed.mesh(48, 0, 1, 0, .5));
  REQUIRE(observed.current_day() == 48);
  REQUIRE(observed.bundle() == before);

  observed.run_to(60);
  reference.run_to(60);
  REQUIRE(observed.bundle() == reference.bundle());
}
