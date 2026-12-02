#include <filesystem>

#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_string.hpp>

#include "cropsim/sim/simulation.hpp"

using Catch::Matchers::ContainsSubstring;
using cropsim::sim::Json;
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

TEST_CASE("SP02 historical v2 checkpoint reopens at its original live budget", "[state-store]") {
  const auto fixture = root / "tests/data/single_plant/baseline/weather-checkpoint-v2.json";
  auto checkpoint = read_document(fixture.string());
  const auto original_budget = checkpoint.at("manifest").at("state_bytes").get<uint64_t>();
  checkpoint["run_spec"]["memory_budget_bytes"] = original_budget;
  auto restored = Simulation::from_bundle(checkpoint);
  CHECK(restored.state_bytes() <= original_budget);
  CHECK(restored.bundle().at("frames") == checkpoint.at("frames"));
  CHECK(restored.bundle().at("continuation") == checkpoint.at("continuation"));
}
