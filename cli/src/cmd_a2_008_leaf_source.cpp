#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>

#include <CLI/CLI.hpp>
#include <nlohmann/json.hpp>

#include "cropsim/research/a2_008_leaf_source.hpp"

#include "command.hpp"

namespace {

namespace experiment = cropsim::research::a2_008_leaf_source_v1;
namespace exit_code = cropsim::cli::exit_code;
using Json = nlohmann::json;

std::string input_path;

double number_field(const Json& object, const char* field) {
  const auto& value = object.at(field);
  if (!value.is_number()) throw std::invalid_argument(std::string(field) + " must be a JSON number");
  return value.get<double>();
}

experiment::LeafInput read_leaf(const Json& input) {
  return {number_field(input, "absorbed_par_umol_photons_m2_s"),
          number_field(input, "active_area_m2"),
          number_field(input, "photoperiod_hours"),
          number_field(input, "remaining_photosynthesis_fraction"),
          number_field(input, "quantum_efficiency_umol_co2_per_umol_photons"),
          number_field(input, "convexity"),
          number_field(input, "saturation_umol_co2_m2_s")};
}

Json write_result(const experiment::LeafResult& leaf) {
  const Json provenance{
      {"source_id", "A2-008"},
      {"source_doi", "10.1093/insilicoplants/diaf024"},
      {"followup_doi", "10.1093/insilicoplants/diag030"},
      {"published_model_basis",
       {"[M] Leaf response to absorbed PAR (diaf024 p. 6 Eq. 5 and diag030 supplement p. 4 Eq. 8).",
        "[M] Reference response coefficients and conversion constants (diaf024 p. 5 Table 1 and supplement "
        "pp. 7-8 Table S2).",
        "[M] Fraction of potential photosynthesis remaining after reserve feedback and light interval "
        "conversion (diag030 supplement pp. 4-5 Eqs. 9-12)."}},
      {"experiment_conventions",
       {"[D] Absorbed PAR and matching active area are prescribed and constant during the supplied light "
        "hours.",
        "[D] Remaining photosynthesis fraction and all response parameters are supplied explicitly.",
        "[D] Gross carbohydrate equivalent uses the published CO2-to-CH2O conversion."}}};
  const Json limitations = {
      "Standalone gross leaf source calculation for one leaf or leaf surface patch.",
      "Inputs require absorbed PAR on the same area basis as active area.",
      "The plant caller owns maintenance and its single subtraction from summed gross production.",
      "Outside scope: optical scene and reserve feedback calculations, plant stock, structural growth and "
      "yield.",
      "Whole-plant reproduction and calibration require separate evidence."};

  return {{"experiment", "a2_008_leaf_source_v1"},
          {"provenance", provenance},
          {"limitations", limitations},
          {"potential_umol_co2_m2_s", leaf.potential_umol_co2_m2_s},
          {"adjusted_umol_co2_m2_s", leaf.adjusted_umol_co2_m2_s},
          {"assimilated_co2_umol", leaf.assimilated_co2_umol},
          {"assimilated_co2_mg", leaf.assimilated_co2_mg},
          {"gross_ch2o_mg", leaf.gross_ch2o_mg}};
}

void setup(CLI::App& command) {
  command.description(
      "Calculate gross carbohydrate equivalent from one leaf's absorbed PAR and write JSON to stdout.");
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
    const auto input = read_leaf(Json::parse(file));
    const auto leaf = experiment::evaluate_day(input);
    std::cout << write_result(leaf).dump(2) << '\n' << std::flush;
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

CROPSIM_CLI_COMMAND("research-a2-008-leaf-source", setup, run);
