#include <filesystem>
#include <limits>

#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_string.hpp>

#include "cropsim/sim/simulation.hpp"

using Catch::Matchers::ContainsSubstring;
using cropsim::sim::Day;
using cropsim::sim::Json;
using cropsim::sim::Organ;
using cropsim::sim::read_document;
using cropsim::sim::Simulation;

namespace {
const auto root = std::filesystem::path(__FILE__).parent_path().parent_path().parent_path().parent_path();

Json spec(const std::string& crop) {
  return {{"template", (root / "data" / "crops" / crop / (crop + ".yaml")).string()}};
}
} // namespace

TEST_CASE("SP02 day-store admits an empty initializer and charges populated zero-day frames",
          "[state-store]") {
  auto bounded = spec("tomato");
  bounded["memory_budget_bytes"] = 1024;
  Simulation initialized(bounded);
  auto checkpoint = initialized.bundle();
  REQUIRE(initialized.state_bytes() == 0);
  auto restored = Simulation::from_bundle(checkpoint);
  CHECK(restored.state_bytes() == 0);
  CHECK(restored.snapshot(0) == initialized.snapshot(0));

  SECTION("Decoded day zero with organs cannot evade the budget") {
    Simulation source(spec("tomato"));
    source.run_to(60);
    auto organs = source.snapshot(60).at("organs");
    REQUIRE(organs.size() > 10);
    for (auto& organ : organs) organ["birth_day"] = 0;
    checkpoint["frames"][0]["organs"] = std::move(organs);
    CHECK_THROWS_WITH(Simulation::from_bundle(checkpoint),
                      ContainsSubstring("bundle exceeds day-store memory budget"));
  }
  SECTION("Decoded day zero with events cannot evade the budget") {
    checkpoint["frames"][0]["events"] =
        Json::array({{{"kind", "annotation"}, {"text", std::string(4096, 'x')}}});
    CHECK_THROWS_WITH(Simulation::from_bundle(checkpoint),
                      ContainsSubstring("bundle exceeds day-store memory budget"));
  }
}

TEST_CASE("SP02 historical v2 checkpoint respects the active layout budget", "[state-store]") {
  const auto fixture = root / "tests/data/single_plant/baseline/weather-checkpoint-v2.json";
  auto checkpoint = read_document(fixture.string());
  const auto historical_charge = checkpoint.at("manifest").at("state_bytes").get<uint64_t>();
  // The ten frames after day zero contain 16 organ records and 48 encoded event bytes.
  constexpr uint64_t expected_charge = 10 * sizeof(Day) + 16 * sizeof(Organ) + 48;
  const auto check_replay = [&] {
    const auto restored = Simulation::from_bundle(checkpoint);
    CHECK(restored.state_bytes() == expected_charge);
    const auto replayed = restored.bundle();
    CHECK(replayed.at("frames") == checkpoint.at("frames"));
    CHECK(replayed.at("continuation") == checkpoint.at("continuation"));
  };
  check_replay();

  auto& memory_budget = checkpoint["run_spec"]["memory_budget_bytes"];
  memory_budget = expected_charge;
  check_replay();
  memory_budget = expected_charge - 1;
  CHECK_THROWS_WITH(Simulation::from_bundle(checkpoint),
                    ContainsSubstring("bundle exceeds day-store memory budget"));

  memory_budget = historical_charge;
  if (expected_charge <= historical_charge) {
    check_replay();
  } else {
    CHECK_THROWS_WITH(Simulation::from_bundle(checkpoint),
                      ContainsSubstring("bundle exceeds day-store memory budget"));
  }
}

TEST_CASE("SP02 maize resume retains the first resolution of an unknown root depth", "[state-store]") {
  auto input = spec("maize");
  input["overrides"] = {
      {"/phenology/simulation/root_depth_m", {{"v", nullptr}, {"conf", "?"}, {"unit", "m"}}}};
  Simulation continuous(input);
  for (int day = 1; day <= 30 && continuous.at(continuous.current_day()).emergence_day == 0; ++day)
    continuous.run_to(day);
  const auto emergence = continuous.at(continuous.current_day()).emergence_day;
  REQUIRE(emergence > 0);
  const auto first_lateral_day = emergence + 7;
  continuous.run_to(first_lateral_day - 1);
  auto checkpoint = continuous.bundle();
  auto& used = checkpoint["manifest"]["used_parameters"]["root_depth_m"];
  REQUIRE(used.at("used_si_value") == 1.5);

  SECTION("Resume crosses the first weekly lateral birth with the original depth") {
    auto resumed = Simulation::from_bundle(checkpoint);
    continuous.run_to(first_lateral_day);
    resumed.run_to(first_lateral_day);
    CHECK(resumed.snapshot(first_lateral_day) == continuous.snapshot(first_lateral_day));
    CHECK(resumed.bundle() == continuous.bundle());
  }
  SECTION("Malformed effective values report the offending field") {
    const auto path = "/manifest/used_parameters/root_depth_m/used_si_value";
    used["used_si_value"] = "1.5";
    CHECK_THROWS_WITH(Simulation::from_bundle(checkpoint), ContainsSubstring(path));
    used["used_si_value"] = std::numeric_limits<double>::infinity();
    CHECK_THROWS_WITH(Simulation::from_bundle(checkpoint), ContainsSubstring(path));
  }
  SECTION("Old provenance records without effective values can still be read") {
    used.erase("used_si_value");
    const auto resumed = Simulation::from_bundle(checkpoint);
    CHECK(resumed.snapshot(resumed.current_day()) == continuous.snapshot(continuous.current_day()));
  }
}

TEST_CASE("SP02 resumed cache cannot replace explicit crop-template values", "[state-store]") {
  auto input = spec("maize");
  input["overrides"] = {{"/phenology/simulation/root_depth_m", {{"v", 150}, {"conf", "D"}, {"unit", "cm"}}}};
  Simulation source(input);
  source.run_to(30);
  auto checkpoint = source.bundle();
  auto& cached = checkpoint["manifest"]["used_parameters"]["root_depth_m"]["used_si_value"];
  REQUIRE(cached == 1.5);
  CHECK_NOTHROW(Simulation::from_bundle(checkpoint));
  cached = 0.8;
  CHECK_THROWS_WITH(Simulation::from_bundle(checkpoint),
                    ContainsSubstring("conflicts with the resolved crop template"));
}

TEST_CASE("SP02 snapshots and diagnostics handle an omitted optional leaf-clock record", "[state-store]") {
  const auto input = spec("tomato");
  auto crop = read_document(input.at("template").get<std::string>());
  SECTION("Simulation block is absent") {
    crop["phenology"].erase("simulation");
  }
  SECTION("Simulation block has no leaf clock field") {
    crop["phenology"]["simulation"].erase("leaf_clock");
  }
  Simulation source(input, crop);
  CHECK(source.snapshot(0).at("metrics").at("leaf_thermal_time_degC_day").is_null());
  const auto manifest = source.diagnostics();
  CHECK(manifest.at("clock_metadata").at("leaf_clock").at("v") == "tomato_log_rate");
  CHECK(manifest.at("clock_metadata").at("leaf_clock").at("conf") == "D");
  source.run_to(30);
  CHECK(source.crop_template() == crop);
  CHECK(source.snapshot(30).at("metrics").at("leaf_thermal_time_degC_day").is_null());
  auto resumed = Simulation::from_bundle(source.bundle());
  source.run_to(33);
  resumed.run_to(33);
  CHECK(resumed.bundle() == source.bundle());
}
