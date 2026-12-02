#include <CLI/CLI.hpp>
#include <cstdio>
#include <nlohmann/json.hpp>

#include "command.hpp"
#include "cropsim/foundation/build_info.hpp"

namespace {

void setup(CLI::App& sub) { sub.description("print core, ABI and build versions"); }

int run(const cropsim::cli::GlobalOptions& g) {
  const auto info = nlohmann::json::parse(cropsim::foundation::build_info_json());
  if (g.json) {
    std::printf("%s\n", info.dump(2).c_str());
  } else {
    std::printf("cropsim %s (abi %s) git %s, %s, %s\n", info["core_version"].get<std::string>().c_str(),
                info["abi"].get<std::string>().c_str(), info["git_hash"].get<std::string>().c_str(),
                info["compiler"].get<std::string>().c_str(), info["build_type"].get<std::string>().c_str());
  }
  return cropsim::cli::exit_code::ok;
}

}  // namespace

CROPSIM_CLI_COMMAND("version", setup, run);
