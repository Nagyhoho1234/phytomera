#include <algorithm>
#include <array>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <string>

#include <catch2/catch_test_macros.hpp>
#include <nlohmann/json.hpp>

#include "cropsim/research/prescribed_architecture.hpp"

namespace {

using nlohmann::json;
using cropsim::research::prescribed_architecture_v1::evaluate;

std::filesystem::path fixture_root() {
  return std::filesystem::path(CROPSIM_GOLDEN_DIR).parent_path().parent_path() /
         "examples/research/development_topology";
}

json read_json(const std::filesystem::path& path) {
  std::ifstream input(path);
  REQUIRE(input.is_open());
  return json::parse(input);
}

json scenario(const char* label) {
  return read_json(fixture_root() / (std::string(label) + ".scenario.json"));
}

}  // namespace

TEST_CASE("Prescribed architecture accounts for a complete branch history", "[research][prescribed_architecture]") {
  const auto result = evaluate(scenario("branched-complete"));
  const auto& opening = result.at("opening");
  CHECK(opening.at("day").is_null());
  CHECK(opening.at("planned_capacity") == 10);
  // One fruit remained ripe and one was removed before the run.
  CHECK(opening.at("standing") == 1);
  CHECK(opening.at("lifetime_set") == 2);
  CHECK(opening.at("opening_known_exits").at("removed") == 1);
  CHECK(opening.at("floral_aborted") == 1);

  const auto& days = result.at("daily");
  REQUIRE(days.size() == 5);
  constexpr std::array expected_standing{2, 3, 2, 2, 2};
  constexpr std::array expected_issued{4, 6, 7, 7, 7};
  for (std::size_t i = 0; i < days.size(); ++i) {
    CAPTURE(i);
    CHECK(days[i].at("standing") == expected_standing[i]);
    CHECK(days[i].at("lifetime_set") == expected_issued[i]);
  }
  const auto& closing = days.back();
  CHECK(closing.at("run_set") == 5);
  CHECK(closing.at("never_issued") == 3);
  const json run_exits{{"aborted", 1}, {"shed", 1}, {"removed", 1}, {"harvested", 1}};
  const json lifetime_exits{{"aborted", 1}, {"shed", 1}, {"removed", 2}, {"harvested", 1}};
  CHECK(closing.at("run_exits") == run_exits);
  CHECK(closing.at("lifetime_exits") == lifetime_exits);
  CHECK(result.at("closing_state").at("shoots") == json::array({"lateral", "main"}));

  const auto& ledger = result.at("ledger");
  REQUIRE(ledger.size() == 42);
  CHECK(ledger.front().at("phase") == "opening");
  CHECK(ledger[15].at("phase") == "run");
  CHECK(ledger[15].at("before") == "ripe");
  CHECK(ledger[15].at("after") == "shed");
}

TEST_CASE("Prescribed architecture carries partial opening stock and unknown positions separately",
          "[research][prescribed_architecture]") {
  const auto result = evaluate(scenario("partial-opening"));
  const auto& opening = result.at("opening");
  const auto& closing = result.at("daily").back();
  CHECK(opening.at("standing") == 2);
  CHECK(opening.at("known_lifetime_set") == 3);
  CHECK(opening.at("opening_known_exits").at("harvested") == 1);
  CHECK(closing.at("unknown_positions") == 1);
  CHECK(closing.at("appeared_positions") == 6);
  CHECK(closing.at("never_issued") == 3);
  CHECK(closing.at("standing") == 1);
  CHECK(closing.at("run_set") == 1);
  CHECK(closing.at("run_exits").at("harvested") == 2);
  CHECK(closing.at("known_lifetime_set") == 4);
  CHECK(closing.at("lifetime_set").is_null());
  CHECK(closing.at("lifetime_exits").is_null());
  CHECK(result.at("closing_state").at("positions").front().at("state") == "unknown");
  const auto& ledger = result.at("ledger");
  CHECK(std::any_of(ledger.begin(), ledger.end(), [](const json& row) {
    return row.at("kind") == "harvest" && row.at("before") == "green";
  }));
}

TEST_CASE("Prescribed architecture rejects graph, opening and late event violations", "[research][prescribed_architecture]") {
  auto input = scenario("branched-complete");
  SECTION("A branch cannot attach to its own node") {
    input["inventory"]["shoots"][1]["parent_node_id"] = "n3";
  }
  SECTION("Complete history must reproduce the declared opening maturity") {
    input["opening"]["positions"][1]["state"] = "green";
  }
  SECTION("An event clock key cannot tie another target") {
    input["events"][1]["day"] = input["events"][0]["day"];
    input["events"][1]["order"] = input["events"][0]["order"];
  }
  SECTION("A late event cannot recycle a harvested position") {
    input["events"].push_back({{"id", "retry-set"}, {"day", 7}, {"order", 31}, {"kind", "set"},
                               {"target_id", "a5"}, {"provenance", "fixture"}});
  }
  SECTION("A programmatic JSON number with a fractional type is invalid") {
    input["end_day"] = 7.0;
  }
  const auto original = input;
  CHECK_THROWS_AS(evaluate(input), std::invalid_argument);
  CHECK(input == original);
}

TEST_CASE("Prescribed architecture replay is independent of declaration order", "[research][prescribed_architecture]") {
  auto input = scenario("branched-complete");
  const auto expected = evaluate(input);
  const auto reverse_array = [](json& value) { std::reverse(value.begin(), value.end()); };
  reverse_array(input["events"]);
  for (auto& items : input["inventory"]) reverse_array(items);
  for (auto& items : input["opening"]) {
    if (items.is_array()) reverse_array(items);
  }
  for (auto& record : input["provenance"]) {
    if (record.contains("inputs")) reverse_array(record["inputs"]);
  }
  reverse_array(input["provenance"]);
  CHECK(evaluate(input) == expected);
}

TEST_CASE("Prescribed architecture matches the frozen executable traces", "[research][prescribed_architecture]") {
  for (const auto* label : {"boundary-clock", "branched-complete", "one-removed", "one-set",
                            "partial-opening", "synthetic-capacity-85", "two-retained"}) {
    CAPTURE(label);
    const auto expected = read_json(fixture_root() / "results/reference" / (std::string(label) + ".result.json"));
    CHECK(evaluate(scenario(label)) == expected);
  }
}
