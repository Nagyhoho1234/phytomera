#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>

#include <CLI/CLI.hpp>
#include <nlohmann/json.hpp>

#include "cropsim/research/a2_008_internode.hpp"

#include "command.hpp"

namespace {

namespace experiment = cropsim::research::a2_008_internode_experiment_v1;
namespace exit_code = cropsim::cli::exit_code;
using Json = nlohmann::json;

std::string input_path;

double number_field(const Json& object, const char* field) {
  const auto& value = object.at(field);
  if (!value.is_number()) throw std::invalid_argument(std::string(field) + " must be a JSON number");
  return value.get<double>();
}

std::uint32_t uint32_field(const Json& object, const char* field) {
  const auto& value = object.at(field);
  if (value.is_number_unsigned()) {
    const auto number = value.get<Json::number_unsigned_t>();
    if (number <= std::numeric_limits<std::uint32_t>::max()) return static_cast<std::uint32_t>(number);
  } else if (value.is_number_integer()) {
    const auto number = value.get<Json::number_integer_t>();
    if (number >= 0 && number <= std::numeric_limits<std::uint32_t>::max())
      return static_cast<std::uint32_t>(number);
  }
  throw std::invalid_argument(std::string(field) + " must be an integer token in [0, 4294967295]");
}

std::vector<experiment::OrganInput> read_organs(const Json& input) {
  const auto& organs = input.at("organs");
  if (!organs.is_array()) throw std::invalid_argument("organs must be a JSON array");
  std::vector<experiment::OrganInput> result;
  result.reserve(organs.size());
  for (const auto& organ : organs) {
    result.push_back({uint32_field(organ, "id"), uint32_field(organ, "rank"),
                      number_field(organ, "age_degree_days"), number_field(organ, "structural_dm_mg"),
                      number_field(organ, "maximum_structural_dm_mg"),
                      number_field(organ, "peak_age_degree_days"), number_field(organ, "end_age_degree_days"),
                      number_field(organ, "cost_mg_ch2o_per_mg_structural_dm")});
  }
  return result;
}

Json write_result(const experiment::DayResult& day,
                  const std::vector<experiment::OrganInput>& opening_organs) {
  Json results = Json::array();
  Json next_organs = Json::array();
  for (std::size_t i = 0; i < day.organs.size(); ++i) {
    const auto& organ = day.organs[i];
    const auto& input = opening_organs[i];
    results.push_back({{"id", organ.id},
                       {"rank", organ.rank},
                       {"age_degree_days", organ.age_degree_days},
                       {"opening_potential_dm_mg", organ.opening_potential_dm_mg},
                       {"closing_potential_dm_mg", organ.closing_potential_dm_mg},
                       {"potential_increment_dm_mg", organ.potential_increment_dm_mg},
                       {"eligible_growth_dm_mg", organ.eligible_growth_dm_mg},
                       {"demand_ch2o_mg", organ.demand_ch2o_mg},
                       {"allocation_ch2o_mg", organ.allocation_ch2o_mg},
                       {"structural_gain_dm_mg", organ.structural_gain_dm_mg},
                       {"structural_dm_mg", organ.structural_dm_mg},
                       {"length_m", organ.length_m},
                       {"diameter_m", organ.diameter_m}});
    next_organs.push_back({{"id", organ.id},
                           {"rank", organ.rank},
                           {"age_degree_days", organ.age_degree_days},
                           {"structural_dm_mg", organ.structural_dm_mg},
                           {"maximum_structural_dm_mg", input.maximum_structural_dm_mg},
                           {"peak_age_degree_days", input.peak_age_degree_days},
                           {"end_age_degree_days", input.end_age_degree_days},
                           {"cost_mg_ch2o_per_mg_structural_dm", input.cost_mg_ch2o_per_mg_structural_dm}});
  }

  const Json provenance{
      {"source_id", "A2-008"},
      {"source_doi", "10.1093/insilicoplants/diaf024"},
      {"published_model_basis",
       {"[M] Potential Eq. 12 and base temperature 5.7 C (article pp. 5, 8, 11 and supplement p. 3).",
        "[M] Reference internode formation cost (article p. 5 Table 1 and supplement p. 7 Table S2).",
        "[M] Relative sink strengths Eq. 14 (article p. 8).",
        "[M] Structural allometry Eq. 4 and coefficients (article pp. 5-6 and supplement p. 3 Table S2)."}},
      {"experiment_conventions",
       {"[D] Daily nonnegative thermal advance with the last partial potential interval.",
        "[D] Single internode-only pool with prescribed post-maintenance supply and an accessible opening "
        "reserve.",
        "[D] Formation cost as total carbohydrate withdrawn per unit of realized structural dry mass.",
        "[D] Unmet potential expires at day end. Organs are present for the full input day.",
        "[D] Structural mg input to allometry, mm-scale coefficients, and rank 5 in the lower length "
        "branch."}},
      {"curve_and_cost_parameters",
       "Caller supplied for each organ. Rank selects length coefficients only."}};
  const Json limitations = {"Standalone research calculation for the represented main-stem internodes.",
                            "Supply, organ births and initialization are prescribed externally.",
                            "Outside scope: photosynthesis, inhibition, maintenance, other sinks, reserve "
                            "capacity, respiration and yield.",
                            "Empirical allometry validation and reproduction of the published whole-plant "
                            "run require separate evidence."};
  return {{"experiment", "a2_008_internode_experiment_v1"},
          {"provenance", provenance},
          {"limitations", limitations},
          {"organs", std::move(results)},
          {"total_demand_ch2o_mg", day.total_demand_ch2o_mg},
          {"total_allocation_ch2o_mg", day.total_allocation_ch2o_mg},
          {"closing_reserve_ch2o_mg", day.closing_reserve_ch2o_mg},
          {"next_step",
           {{"opening_reserve_ch2o_mg", day.closing_reserve_ch2o_mg}, {"organs", std::move(next_organs)}}}};
}

void setup(CLI::App& command) {
  command.description(
      "Run one day of the standalone A2-008 internode growth experiment and write JSON to stdout.");
  command.add_option("input", input_path, "One-day experiment JSON file")->required();
}

int run(const cropsim::cli::GlobalOptions&) {
  const std::filesystem::path path(std::u8string(input_path.begin(), input_path.end()));
  std::ifstream file(path, std::ios::binary);
  if (!file) {
    std::fprintf(stderr, "error: cannot open experiment input %s\n", input_path.c_str());
    return exit_code::io;
  }

  try {
    const auto input = Json::parse(file);
    const auto organs = read_organs(input);
    const auto day = experiment::advance_day(number_field(input, "mean_temperature_c"),
                                             number_field(input, "opening_reserve_ch2o_mg"),
                                             number_field(input, "net_input_ch2o_mg"), organs);
    std::cout << write_result(day, organs).dump(2) << '\n' << std::flush;
    return std::cout ? exit_code::ok : exit_code::io;
  } catch (const Json::exception& error) {
    std::fprintf(stderr, "error: %s\n", error.what());
    return exit_code::validation;
  } catch (const std::invalid_argument& error) {
    std::fprintf(stderr, "error: %s\n", error.what());
    return exit_code::validation;
  } catch (const std::overflow_error& error) {
    std::fprintf(stderr, "error: %s\n", error.what());
    return exit_code::validation;
  }
}

} // namespace

CROPSIM_CLI_COMMAND("research-a2-008-internode", setup, run);
