#include <cstdio>
#include <iostream>
#include <stdexcept>

#include "cropsim/sim/w4_controlled.hpp"

#include "command.hpp"

namespace cropsim::cli {

std::optional<int> try_run_w4_controlled(const nlohmann::json& document, const std::string& input,
                                        std::optional<int> target, const std::string& output) {
  if (!document.is_object() || !document.contains("format") || !document.at("format").is_string())
    return std::nullopt;
  const auto& format = document.at("format").get_ref<const std::string&>();
  const bool resume = format == "cropsim-w4-controlled-run-1";
  if (!resume && format != "cropsim-w4-controlled-scenario-1") return std::nullopt;
  namespace controlled = sim::w4_controlled_v1;
  try {
    if (target && *target < 0) throw std::invalid_argument("--days must be nonnegative for W4 controlled runs");
    const auto scenario = controlled::parse_scenario(resume ? document.at("scenario") : document);
    const auto end = target ? static_cast<unsigned>(*target)
                            : static_cast<unsigned>(scenario.plant_scenario().days.size());
    const auto result = resume ? controlled::resume_to(document, end) : controlled::run_to(scenario, end);
    const auto bundle = controlled::make_bundle(scenario, result);
    const auto snapshot = bundle.at("closing_state").dump(2);
    if (!output.empty()) write_w4_bundle_atomically(output, bundle.dump(2));
    std::cout << snapshot << '\n' << std::flush;
    return std::cout ? exit_code::ok : exit_code::io;
  } catch (const nlohmann::json::exception& error) {
    std::fprintf(stderr, "error: %s: %s\n", input.c_str(), error.what());
    return exit_code::validation;
  } catch (const std::invalid_argument& error) {
    std::fprintf(stderr, "error: %s: %s\n", input.c_str(), error.what());
    return exit_code::validation;
  } catch (const std::overflow_error& error) {
    std::fprintf(stderr, "error: %s: %s\n", input.c_str(), error.what());
    return exit_code::validation;
  }
}

} // namespace cropsim::cli
