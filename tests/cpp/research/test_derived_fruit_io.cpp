#include "cropsim/research/derived_fruit_io.hpp"

#include <cmath>
#include <filesystem>
#include <fstream>
#include <future>
#include <iterator>
#include <limits>
#include <random>
#include <string>
#include <string_view>
#include <utility>

#include <catch2/catch_test_macros.hpp>
#include <nlohmann/json.hpp>

namespace {

namespace fs = std::filesystem;
namespace fruit = cropsim::research::derived_fruit;
using Json = nlohmann::json;

constexpr std::string_view valid = R"json({
  "contract": "derived-fruit/1",
  "opening": {"sucrose_umol": 0, "hexose_umol": 0, "repeat_umol": 0, "water_g": 1},
  "parameters": {"hydrolysis_per_min": 0, "maintenance_umol_per_min": 0,
                 "construction_umol_per_min": 0, "growth_oxidation_per_repeat": 0},
  "forcing": [{"end_min": 1, "accepted_sucrose_umol_per_min": 0, "phloem_solvent_g_per_min": 0,
               "xylem_solvent_g_per_min": -0, "evaporation_g_per_min": 0, "temperature_c": 20}],
  "sample_minutes": []
})json";

std::string change(std::string_view needle, std::string_view replacement) {
  std::string result(valid);
  const auto offset = result.find(needle);
  REQUIRE(offset != std::string::npos);
  result.replace(offset, needle.size(), replacement);
  return result;
}

struct Scratch {
  fs::path path;
  Scratch() {
    std::random_device random;
    for (int attempt = 0; attempt < 16; ++attempt) {
      auto candidate = fs::temp_directory_path() / ("cropsim-derived-fruit-test-" + std::to_string(random()));
      if (fs::create_directory(candidate)) {
        path = std::move(candidate);
        return;
      }
    }
    throw std::runtime_error("cannot reserve test directory");
  }
  ~Scratch() {
    std::error_code ignored;
    fs::remove_all(path, ignored);
  }
};

std::string read(const fs::path& path) {
  std::ifstream input(path, std::ios::binary);
  REQUIRE(input.good());
  return {std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
}

} // namespace

TEST_CASE("derived fruit JSON preserves binary64 inputs and rejects malformed documents", "[derived-fruit][io]") {
  const auto valid_request = fruit::parse_request(valid);
  CHECK(valid_request.opening.water_g == 1);
  CHECK_FALSE(std::signbit(valid_request.forcing[0].forcing.xylem_solvent_g_per_min));
  CHECK(fruit::parse_request(change(R"("water_g": 1)", R"("water_g": 5e-324)")).opening.water_g
        == std::numeric_limits<double>::denorm_min());
  CHECK(fruit::parse_request(change(R"("water_g": 1)", R"("water_g": -0e99999999999)")).opening.water_g == 0);
  CHECK(fruit::parse_request(change(R"("water_g")", R"("water_\u0067")")).opening.water_g == 1);

  for (const auto token : {"1e309", "-1e309", "1e-500", "-1e-500", "1e-324", "NaN", "Infinity",
                           "true", "false", "null", "\"1\"", "01", "1.0x"}) {
    CAPTURE(token);
    CHECK_THROWS_AS(fruit::parse_request(change(R"("water_g": 1)", std::string(R"("water_g": )") + token)),
                    fruit::InvalidRequest);
  }
  CHECK_THROWS_AS(fruit::parse_request(change(R"("water_g": 1)", R"("water_g": 0, "water_\u0067": 1)")),
                  fruit::InvalidRequest);
  CHECK_THROWS_AS(fruit::parse_request(change(R"("water_g": 1)", R"("water_other_g": 1)")), fruit::InvalidRequest);
  CHECK_THROWS_AS(fruit::parse_request(change("[]", "[[[0]]]")), fruit::InvalidRequest);
  CHECK_THROWS_AS(fruit::parse_request("\xEF\xBB\xBF" + std::string(valid)), fruit::InvalidRequest);
  CHECK_THROWS_AS(fruit::parse_request(change("derived-fruit/1", "derived-fruit\xC0\xAF" "1")),
                  fruit::InvalidRequest);
  CHECK_THROWS_AS(fruit::parse_request(std::string(valid) + '\0' + "junk"), fruit::InvalidRequest);
  CHECK_THROWS_AS(fruit::parse_request(std::string(valid) + " {}"), fruit::InvalidRequest);
}

TEST_CASE("derived fruit validates limits and the entire request before returning", "[derived-fruit][io]") {
  // The parsed binary64 1e-6 is immediately below the exact authored minimum.
  CHECK_THROWS_AS(fruit::parse_request(change(R"("end_min": 1)", R"("end_min": 0.000001)")), fruit::InvalidRequest);
  CHECK(fruit::parse_request(change(R"("end_min": 1)", R"("end_min": 0.0000010000000000000002)")).forcing.size()
        == 1);
  auto dry = Json::parse(valid);
  dry["opening"]["water_g"] = 0;
  auto next = dry["forcing"][0];
  next["end_min"] = 2;
  next["temperature_c"] = 41;
  dry["forcing"].push_back(next);
  CHECK_THROWS_AS(fruit::parse_request(dry.dump()), fruit::InvalidRequest);
  CHECK_THROWS_AS(fruit::parse_request(change("[]", "[0, -0]")), fruit::InvalidRequest);
  CHECK_THROWS_AS(fruit::parse_request(change("[]", "[1.0000000000000002]")), fruit::InvalidRequest);

  std::string padded(valid);
  padded.resize(4'194'304, ' ');
  CHECK(fruit::parse_request(padded).sample_minutes.empty());
  padded.push_back(' ');
  CHECK_THROWS_AS(fruit::parse_request(padded), fruit::InvalidRequest);

  std::string samples = "[0";
  for (int i = 1; i < 16'384; ++i) samples += ",0." + std::to_string(10'000 + i);
  CHECK(fruit::parse_request(change("[]", samples + "]")).sample_minutes.size() == 16'384);
  CHECK_THROWS_AS(fruit::parse_request(change("[]", samples + ",1]")), fruit::InvalidRequest);
}

TEST_CASE("derived fruit encodes committed results and failure checkpoints", "[derived-fruit][io]") {
  const auto result = fruit::simulate(fruit::parse_request(valid));
  const auto encoded = fruit::encode_result(result);
  CHECK(encoded == fruit::encode_result(result));
  REQUIRE(encoded.back() == '\n');
  const auto decoded = Json::parse(encoded);
  CHECK(decoded.at("contract") == "derived-fruit/1");
  CHECK(decoded.at("status") == "completed");
  CHECK(decoded.at("event_evidence").empty());
  REQUIRE(decoded.at("rows").size() == 2);
  CHECK(decoded.at("rows").front().at("rates_left").is_null());
  CHECK(decoded.at("rows").back().at("rates_right").is_null());
  CHECK(decoded.at("rows").front().at("rates_right").size() == 14);
  CHECK(decoded.at("rows").back().at("cumulative").size() == 13);

  fruit::NumericalFailure failure("test detail", "water", {"1", "2"}, result.rows.back().checkpoint);
  const auto error = Json::parse(fruit::encode_failure(failure));
  CHECK(error.at("status") == "numerical_failure");
  CHECK(error.at("channel") == "water");
  CHECK(error.at("checkpoint").at("time_min") == 1);
  CHECK(error.at("checkpoint").at("water_g") == 1);
  CHECK_FALSE(error.at("checkpoint").contains("rates_right"));
  failure.checkpoint.inventory.water_g = std::numeric_limits<double>::infinity();
  CHECK_THROWS_AS(fruit::encode_failure(failure), std::logic_error);
}

TEST_CASE("derived fruit publishes once and preserves every existing destination", "[derived-fruit][io]") {
  Scratch scratch;
  const auto published = scratch.path / fs::path(u8"result-árvíz.json");
  const auto alias = scratch.path / "alias.json";
  fruit::publish_result(published, "retained\n");
  CHECK(read(published) == "retained\n");
  fs::create_hard_link(published, alias);
  CHECK_THROWS_AS(fruit::publish_result(published, "replace"), fs::filesystem_error);
  CHECK_THROWS_AS(fruit::publish_result(alias, "replace"), fs::filesystem_error);
  CHECK_THROWS_AS(fruit::publish_result(scratch.path / "." / published.filename(), "replace"), fs::filesystem_error);
  CHECK_THROWS_AS(fruit::publish_result(scratch.path / "missing" / "new.json", "replace"), fs::filesystem_error);
  CHECK_THROWS_AS(fruit::publish_result(scratch.path, "replace"), fs::filesystem_error);
  CHECK(read(published) == "retained\n");
  CHECK(read(alias) == "retained\n");

  const auto contested = scratch.path / "contested.json";
  const auto attempt = [&](std::string_view value) {
    try {
      fruit::publish_result(contested, value);
      return true;
    } catch (const fs::filesystem_error&) {
      return false;
    }
  };
  auto first = std::async(std::launch::async, attempt, "one\n");
  auto second = std::async(std::launch::async, attempt, "two\n");
  const auto first_won = first.get();
  CHECK(first_won != second.get());
  CHECK(read(contested) == (first_won ? "one\n" : "two\n"));
  CHECK(std::distance(fs::directory_iterator(scratch.path), fs::directory_iterator{}) == 3);
}
