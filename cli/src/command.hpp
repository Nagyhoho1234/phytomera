// Self-registering CLI commands (design 6, ADR-25).
//   CROPSIM_CLI_COMMAND("name", setup_fn, run_fn);
// setup_fn(CLI::App& sub) declares options of the subcommand; run_fn(const GlobalOptions&) runs it and
// returns the exit code (0 ok, 1 usage, 2 validation, 3 I/O, 4 runtime error, 5 internal).
#pragma once
#include <optional>
#include <string>
#include <vector>

#include <nlohmann/json_fwd.hpp>

namespace CLI {
class App;
}

namespace cropsim::cli {

struct GlobalOptions {
  std::string log_level = "warn";
  std::string log_file;
  unsigned threads = 0;
  bool json = false;
};

namespace exit_code {
constexpr int ok = 0;
constexpr int usage = 1;
constexpr int validation = 2;
constexpr int io = 3;
constexpr int runtime = 4;
constexpr int internal = 5;
}  // namespace exit_code

using SetupFn = void (*)(CLI::App& sub);
using RunFn = int (*)(const GlobalOptions& global);

struct CommandSpec {
  const char* name;
  SetupFn setup;
  RunFn run;
};

std::vector<CommandSpec>& command_registry();

nlohmann::json read_run_input(const std::string& input);
void write_w4_bundle_atomically(const std::string& output, const std::string& serialized);
std::optional<int> try_run_w4_controlled(const nlohmann::json& document, const std::string& input,
                                        std::optional<int> target, const std::string& output);
std::optional<int> try_run_w4_plant(const nlohmann::json& document, const std::string& input,
                                     std::optional<int> target, const std::string& output, bool hashes);
std::optional<int> try_run_w4(const nlohmann::json& document, const std::string& input,
                              std::optional<int> target, const std::string& output, bool hashes);

// Yield model Y (profile "yield-vanthoor", core/models/yield); returns nullopt for other profiles.
std::optional<int> try_run_yield(const nlohmann::json& document, const std::string& input,
                                 std::optional<int> target, const std::string& output, bool hashes);

struct CommandRegistrar {
  CommandRegistrar(const char* name, SetupFn setup, RunFn run) { command_registry().push_back({name, setup, run}); }
};

}  // namespace cropsim::cli

#define CROPSIM_CLI_CONCAT_(a, b) a##b
#define CROPSIM_CLI_CONCAT(a, b) CROPSIM_CLI_CONCAT_(a, b)
#define CROPSIM_CLI_COMMAND(name, setup_fn, run_fn) \
  static const ::cropsim::cli::CommandRegistrar CROPSIM_CLI_CONCAT(k_registrar_, __LINE__)(name, setup_fn, run_fn)
