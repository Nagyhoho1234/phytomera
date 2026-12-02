#include <cstdint>
#include <filesystem>
#include <limits>
#include <string>

#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers.hpp>

#include "cropsim/sim/simulation.hpp"

using cropsim::sim::Json;
using cropsim::sim::Simulation;
using cropsim::sim::read_document;

namespace {
const auto source_root = std::filesystem::path(__FILE__).parent_path().parent_path().parent_path().parent_path();
const auto fixtures = source_root / "tests" / "data" / "single_plant" / "baseline";

std::string template_path(const std::string& crop) {
  return (source_root / "data" / "crops" / crop / (crop + ".yaml")).string();
}
} // namespace

TEST_CASE("Pre-contract weather bundle needs no external files to resume", "[single-plant-baseline]") {
  const auto saved = read_document((fixtures / "weather-checkpoint-v2.json").string());
  auto restored = Simulation::from_bundle(saved);
  REQUIRE(restored.diagnostics()["seed"].get<uint64_t>() == std::numeric_limits<uint64_t>::max());
  REQUIRE(restored.current_day() == 10);
  REQUIRE(restored.snapshot(10)["organs"].size() > 0);
  REQUIRE(restored.bundle()["frames"] == saved["frames"]);

  auto source = saved["run_spec"];
  source["template_path"] = template_path("tomato");
  source["paramset"] = "rx958_managed_reference";
  source["environment"] = {{"mode", "weather_file"}, {"path", (fixtures / "weather.csv").string()}};
  Simulation continuous(source);
  continuous.run_to(continuous.last_day());
  restored.run_to(restored.last_day());

  REQUIRE(restored.current_day() == 18);
  REQUIRE(restored.snapshot(18)["lifecycle"]["stop_reason"] == "management_termination");
  REQUIRE(restored.bundle()["frames"] == continuous.bundle()["frames"]);
  REQUIRE(restored.bundle()["continuation"] == continuous.bundle()["continuation"]);
  REQUIRE(restored.metrics() == continuous.metrics());
}

TEST_CASE("Legacy forcing exhaustion keeps the last available day committed", "[single-plant-baseline]") {
  const char* message = nullptr;
  Json environment;
  SECTION("weather rows") {
    environment = {{"daily_weather", Json::array({{{"day", 1}, {"temperature", 19}},
                                                    {{"day", 2}, {"temperature", 21}}})}};
    message = "weather data exhausted before requested simulation day";
  }
  SECTION("daily temperatures") {
    environment = {{"daily_temperature", {19, 21}}};
    message = "daily_temperature data exhausted; set repeat_daily_temperature explicitly to cycle";
  }
  const Json source{{"template", template_path("tomato")}, {"variant", "S"}, {"environment", environment}};
  Simulation attempted(source), prefix(source);

  REQUIRE_THROWS_WITH(attempted.run_to(3), message);
  REQUIRE(attempted.current_day() == 2);
  REQUIRE(attempted.at(1).temperature == 19);
  REQUIRE(attempted.at(2).temperature == 21);
  prefix.run_to(2);
  REQUIRE(attempted.bundle() == prefix.bundle());

  REQUIRE_THROWS_WITH(attempted.run_to(3), message);
  REQUIRE(attempted.bundle() == prefix.bundle());
}

TEST_CASE("Legacy daily temperature arrays cycle only when requested", "[single-plant-baseline]") {
  const Json source{{"template", template_path("potato")},
                    {"environment", {{"daily_temperature", {16, 24}}, {"repeat_daily_temperature", true}}}};
  Simulation repeated(source);
  repeated.run_to(5);
  for (int day = 1; day <= 5; ++day) {
    CAPTURE(day);
    CHECK(repeated.at(day).temperature == (day % 2 == 1 ? 16 : 24));
  }
}

TEST_CASE("Legacy endpoint ordering preserves coincident events", "[single-plant-baseline]") {
  Json source{{"template", template_path("maize")},
              {"overrides", {{"/phenology/lifecycle/endpoint_kind", {{"v", "physiological_maturity"}, {"conf", "D"}}}}}};
  Simulation reference(source);
  reference.run_to(reference.last_day());
  const int maturity = reference.current_day();
  REQUIRE(reference.at(maturity).maturity_day == maturity);

  source["max_days"] = maturity;
  source["management"] = {{"termination_day", maturity}};
  Simulation coincident(source);
  coincident.run_to(coincident.last_day());
  REQUIRE(coincident.current_day() == maturity);
  CHECK(coincident.at(maturity).stop_reason == "physiological_maturity");
  CHECK(coincident.at(maturity).events.back()["plant_terminated"] == false);

  source["max_days"] = maturity - 1;
  source["management"]["termination_day"] = maturity - 1;
  Simulation early_management(source);
  early_management.run_to(early_management.last_day());
  REQUIRE(early_management.current_day() == maturity - 1);
  CHECK(early_management.at(maturity - 1).stop_reason == "management_termination");
  CHECK(early_management.snapshot(maturity - 1)["lifecycle"]["physiological_maturity_day"].is_null());

  source["management"]["termination_day"] = maturity;
  Simulation early_safety(source);
  early_safety.run_to(early_safety.last_day());
  REQUIRE(early_safety.current_day() == maturity - 1);
  CHECK(early_safety.at(maturity - 1).stop_reason == "safety_limit");
}
