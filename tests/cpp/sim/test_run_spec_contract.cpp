#include <algorithm>
#include <filesystem>
#include <limits>

#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_string.hpp>

#include "cropsim/sim/simulation.hpp"

using Catch::Matchers::ContainsSubstring;
using cropsim::sim::Json;
using cropsim::sim::read_document;
using cropsim::sim::Simulation;

namespace {
const auto fixtures = std::filesystem::path(__FILE__).parent_path().parent_path().parent_path() / "data" /
                      "single_plant" / "contracts";
Json fixture(const std::string& name) {
  return read_document((fixtures / (name + ".json")).string());
}
Json run_spec(const std::string& name) {
  auto spec = fixture(name);
  spec["template"] = (fixtures / spec.at("template").get<std::string>()).lexically_normal().string();
  return spec;
}
void check_expected_fields(const Json& actual, const Json& expected, const std::string& path = "") {
  INFO(path);
  for (auto it = expected.begin(); it != expected.end(); ++it) {
    REQUIRE(actual.contains(it.key()));
    if (it.value().is_object())
      check_expected_fields(actual.at(it.key()), it.value(), path + "/" + it.key());
    else
      CHECK(actual.at(it.key()) == it.value());
  }
}
} // namespace

TEST_CASE("V1 contract fixtures resolve through the native constructor", "[run-spec-v1]") {
  const auto expected = fixture("expected-resolved");
  for (auto it = expected.begin(); it != expected.end(); ++it) {
    CAPTURE(it.key());
    const auto spec = run_spec(it.key());
    Simulation simulation(spec);
    auto manifest = simulation.diagnostics();
    const auto& inputs = manifest.at("resolved_inputs");
    check_expected_fields(inputs, it.value());
    CHECK(inputs.at("run_spec_version") == 1);
    CHECK(inputs.at("scenario_info") == spec.at("scenario_info"));
    CHECK(inputs.at("template_hash") == manifest.at("template_hash"));
    CHECK(inputs.at("forcing").at("temperature_basis") == "daily_mean_degC");
  }
}

TEST_CASE("V1 preflight covers requested days through the known hard endpoint", "[run-spec-v1]") {
  Simulation partial(run_spec("potato-botanical-temperature"));
  CHECK_THROWS_WITH(partial.run_to(4), ContainsSubstring("/environment/daily_temperature"));
  CHECK(partial.current_day() == 0);
  partial.run_to(2);
  const auto committed = partial.bundle();
  CHECK_THROWS_WITH(partial.run_to(12), ContainsSubstring("requires day 12"));
  CHECK(partial.bundle() == committed);
  partial.run_to(3);
  CHECK(partial.snapshot(3).at("metrics").at("temperature_degC") == 20);

  Simulation managed(run_spec("rx958-reduced-weather"));
  managed.run_to(18);
  CHECK(managed.current_day() == 3);
  CHECK(managed.at(3).stop_reason == "management_termination");
  REQUIRE_NOTHROW(managed.run_to(18));
}

TEST_CASE("V1 hard horizon preflight preserves an earlier observed maturity", "[run-spec-v1]") {
  auto spec = run_spec("potato-botanical-temperature");
  spec["overrides"] = {
      {"/phenology/lifecycle/endpoint_kind", {{"v", "physiological_maturity"}, {"conf", "D"}}},
      {"/phenology/lifecycle/emergence_day", {{"v", 1}, {"conf", "D"}, {"unit", "d"}}},
      {"/phenology/lifecycle/physiological_maturity_day", {{"v", 2}, {"conf", "D"}, {"unit", "d"}}}};
  spec["environment"]["daily_temperature"] = {20, 20, 20};
  Simulation maturity(spec);
  CHECK_THROWS_WITH(maturity.run_to(12), ContainsSubstring("requires day 12"));
  CHECK(maturity.current_day() == 0);
  maturity.run_to(3);
  CHECK(maturity.current_day() == 2);
  CHECK(maturity.at(2).stop_reason == "physiological_maturity");
  REQUIRE_NOTHROW(maturity.run_to(12));
}

TEST_CASE("V1 embeds CSV weather and validates its integrity on v2 bundle replay", "[run-spec-v1]") {
  auto spec = run_spec("rx958-reduced-weather");
  spec.erase("scenario_info");
  spec["environment"] = {{"mode", "weather_file"}, {"weather_file", (fixtures / "weather.csv").string()}};
  Simulation continuous(spec);
  continuous.run_to(3);
  Simulation partial(spec);
  partial.run_to(1);
  auto bundle = partial.bundle();
  auto& weather_env = bundle["run_spec"]["environment"];
  REQUIRE(weather_env.at("daily_weather").size() == 3);
  CHECK(weather_env.at("daily_weather")[0].at("day").is_number_integer());
  CHECK(weather_env.at("weather_hash").size() == 16);
  weather_env["weather_file"] = "Z:/missing/moved/weather.csv";
  bundle["run_spec"]["template"] = "Z:/missing/moved/template.yaml";
  auto resumed = Simulation::from_bundle(bundle);
  resumed.run_to(3);
  CHECK(resumed.snapshot(3) == continuous.snapshot(3));
  CHECK(resumed.diagnostics().at("resolved_inputs") == continuous.diagnostics().at("resolved_inputs"));
  weather_env["daily_weather"][1]["temperature"] = 20.25;
  CHECK_THROWS_WITH(Simulation::from_bundle(bundle), ContainsSubstring("/environment/weather_hash"));
  CHECK(continuous.diagnostics()["resolved_inputs"]["forcing"]["radiation"]["daily_basis"] ==
        Json::array({"par_mj_m2_day", "par_mj_m2_day", "par_mj_m2_day"}));
}

TEST_CASE("V1 preserves unsigned seed and memory budget boundaries", "[run-spec-v1]") {
  auto spec = run_spec("tomato-fractal-mixed");
  for (uint64_t seed :
       std::array<uint64_t, 4>{0, 42, uint64_t{1} << 63, std::numeric_limits<uint64_t>::max()}) {
    spec["seed"] = seed;
    spec["memory_budget_bytes"] = std::max(seed, uint64_t{1024});
    Simulation simulation(spec);
    CHECK(simulation.diagnostics()["resolved_inputs"]["biological_seed"].get<uint64_t>() == seed);
    CHECK(simulation.diagnostics()["memory_budget_bytes"].get<uint64_t>() == std::max(seed, uint64_t{1024}));
  }
  for (const auto& invalid : {Json(-1), Json(10.5), Json(42.0), Json::parse("18446744073709551616")}) {
    auto candidate = spec;
    candidate["seed"] = invalid;
    CHECK_THROWS_WITH(Simulation(candidate), ContainsSubstring("/seed"));
    candidate = spec;
    candidate["memory_budget_bytes"] = invalid;
    CHECK_THROWS_WITH(Simulation(candidate), ContainsSubstring("/memory_budget_bytes"));
  }
  spec["memory_budget_bytes"] = 1023;
  CHECK_THROWS_WITH(Simulation(spec), ContainsSubstring("/memory_budget_bytes"));
}

TEST_CASE("V1 rejects ineffective controls and reports their field paths", "[run-spec-v1]") {
  CHECK_THROWS_WITH(Simulation(run_spec("future-events-rejected")), ContainsSubstring("/management"));
  const auto spec = run_spec("rx958-reduced-weather");
  auto invalid = spec;
  invalid["environment"]["co2_ppm"] = 900;
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/environment"));
  invalid = spec;
  invalid["scenario"]["truss_pruning"] = true;
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/scenario"));
  invalid = spec;
  invalid["scenario"]["propagule"] = "true_seed";
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/scenario/propagule"));
  invalid = spec;
  invalid["clock"] = "maize_apsim_bilinear";
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/clock"));
  invalid = spec;
  invalid["variant"] = "B";
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/variant"));
  invalid = spec;
  invalid["model_profile"]["version"] = 3;
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/model_profile/version"));
  invalid = spec;
  invalid["run_spec_version"] = 1.0;
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/run_spec_version"));
  invalid["run_spec_version"] = 3;
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/run_spec_version"));
  invalid = spec;
  invalid["environment"]["daily_weather"][1]["day"] = 4;
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/environment/daily_weather/1/day"));
  invalid["environment"]["daily_weather"][1]["day"] = 2.5;
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/environment/daily_weather/1/day"));
  invalid["environment"]["daily_weather"][1]["day"] = 2.0;
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/environment/daily_weather/1/day"));
  invalid = spec;
  invalid["management"]["termination_day"] = 3.5;
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/management/termination_day"));
  invalid = spec;
  invalid["scenario_info"]["evidence"][0]["path"] = "/missing";
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/scenario_info/evidence/0/path"));
  invalid = spec;
  invalid["template"] = "Z:/missing/template.yaml";
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/template"));
  invalid = spec;
  invalid["paramset"] = "Z:/missing/paramset.yaml";
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/paramset"));
  invalid = spec;
  invalid["overrides"] = {{"/missing", {{"v", 1}, {"conf", "D"}}}};
  CHECK_THROWS_WITH(Simulation(invalid), ContainsSubstring("/overrides/~1missing"));
}

TEST_CASE("V1 mapped template overrides retain explicit physical-page provenance", "[run-spec-v1]") {
  auto spec = run_spec("rx958-reduced-weather");
  auto& override = spec["overrides"]["/phenology/lifecycle/first_harvest_day"];
  override = {{"v", 106}, {"conf", "M"}, {"src", {"example"}}};
  CHECK_THROWS_WITH(Simulation(spec), ContainsSubstring("/overrides"));
  override["rows"] = {"other-example:p7"};
  override["unit"] = "d";
  override["scope"] = {{"v", "Synthetic provenance syntax fixture"}};
  CHECK_THROWS_WITH(Simulation(spec),
                    ContainsSubstring("/overrides/~1phenology~1lifecycle~1first_harvest_day/rows"));
  override["rows"] = {"example:p7"};
  Simulation simulation(spec);
  CHECK(simulation.crop_template()["phenology"]["lifecycle"]["first_harvest_day"] == override);
}
