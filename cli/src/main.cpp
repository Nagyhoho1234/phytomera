#include <algorithm>
#include <cstdio>
#include <iostream>

#include <CLI/CLI.hpp>

#include "cropsim/foundation/build_info.hpp"
#include "cropsim/foundation/process_errors.hpp"
#include "cropsim/foundation/status.hpp"
#include "cropsim/version.hpp"

#include "command.hpp"

namespace cropsim::cli {

std::vector<CommandSpec>& command_registry() {
  static std::vector<CommandSpec> r;
  return r;
}

} // namespace cropsim::cli

int main(int argc, char** argv) {
  cropsim::foundation::suppress_error_dialogs();
  using namespace cropsim::cli;
  try {
    CLI::App app{"cropsim: fractal crop growth simulation (core version " +
                     std::string(cropsim::version::k_core_version) + ")",
                 "cropsim"};
    argv = app.ensure_utf8(argv);
    app.require_subcommand(1);
    app.fallthrough(); // global flags may follow the subcommand name
    GlobalOptions global;
    app.add_option("--log-level", global.log_level, "trace|debug|info|warn|error|critical")
        ->check(CLI::IsMember({"trace", "debug", "info", "warn", "error", "critical"}));
    app.add_option("--log-file", global.log_file, "write the log to this file");
    app.add_option("--threads", global.threads, "worker threads (0 = default)");
    app.add_flag("--json", global.json, "machine-readable output on stdout");

    auto commands = command_registry();
    std::sort(commands.begin(), commands.end(), [](const CommandSpec& a, const CommandSpec& b) {
      return std::string(a.name) < std::string(b.name);
    });
    for (const CommandSpec& c : commands) {
      CLI::App* sub = app.add_subcommand(c.name);
      if (c.setup != nullptr) c.setup(*sub);
    }

    try {
      app.parse(argc, argv);
    } catch (const CLI::ParseError& e) {
      const int rc = app.exit(e);
      return rc == 0 ? exit_code::ok : exit_code::usage;
    }

    for (const CommandSpec& c : commands) {
      if (app.got_subcommand(c.name)) {
        try {
          return c.run(global);
        } catch (...) {
          const auto err = cropsim::foundation::error_from_current_exception();
          std::fprintf(stderr, "error: %s\n", err.message.c_str());
          if (err.code == cropsim::foundation::ErrorCode::validation ||
              err.code == cropsim::foundation::ErrorCode::invalid_argument)
            return exit_code::validation;
          if (err.code == cropsim::foundation::ErrorCode::io) return exit_code::io;
          return err.code == cropsim::foundation::ErrorCode::internal ? exit_code::internal
                                                                      : exit_code::runtime;
        }
      }
    }
    return exit_code::usage;
  } catch (const std::exception& e) {
    std::fprintf(stderr, "internal error: %s\n", e.what());
    return cropsim::cli::exit_code::internal;
  } catch (...) {
    std::fprintf(stderr, "internal error\n");
    return cropsim::cli::exit_code::internal;
  }
}
