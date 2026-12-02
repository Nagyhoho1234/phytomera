#include <CLI/CLI.hpp>
#include <cstdio>

#include "command.hpp"
#include "cropsim/foundation/build_info.hpp"

namespace {

void setup(CLI::App& sub) { sub.description("print the build info JSON, identical to cs_build_info() of the DLL"); }

int run(const cropsim::cli::GlobalOptions&) {
  std::printf("%s\n", cropsim::foundation::build_info_json().c_str());
  return cropsim::cli::exit_code::ok;
}

}  // namespace

CROPSIM_CLI_COMMAND("abi-info", setup, run);
