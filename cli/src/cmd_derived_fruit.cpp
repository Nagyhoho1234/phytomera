#include <cstdio>
#include <filesystem>
#include <string>
#include <string_view>
#include <system_error>

#include <CLI/CLI.hpp>
#include <nlohmann/json.hpp>

#include "cropsim/research/derived_fruit_io.hpp"

#include "command.hpp"

namespace cropsim::cli {
namespace {

namespace fruit = research::derived_fruit;
std::string input_path;
std::string output_path;

std::filesystem::path utf8_path(const std::string& value) {
  return std::filesystem::path(std::u8string(value.begin(), value.end()));
}

int diagnostic(int code, std::string_view status, const char* message) {
  const nlohmann::json error = {{"status", status}, {"message", message}};
  const auto json = error.dump(-1, ' ', false, nlohmann::json::error_handler_t::replace);
  std::fprintf(stderr, "%s\n", json.c_str());
  return code;
}

void setup(CLI::App& command) {
  command.description("Run the opt-in derived-fruit/1 carbon and water research model");
  command.add_option("--input", input_path, "UTF-8 request JSON file")->required();
  command.add_option("--output", output_path, "New result file in an existing physical directory")->required();
}

int run(const GlobalOptions&) {
  constexpr int invalid_request = 2;
  constexpr int numerical_failure = 3;
  constexpr int publication_failure = 4;
  fruit::Request request;
  try {
    request = fruit::load_request(utf8_path(input_path));
  } catch (const fruit::InvalidRequest& error) {
    return diagnostic(invalid_request, "invalid_request", error.what());
  } catch (const std::system_error& error) {
    return diagnostic(invalid_request, "invalid_request", error.what());
  }

  std::string payload;
  try {
    payload = fruit::encode_result(fruit::simulate(request));
  } catch (const fruit::InvalidRequest& error) {
    return diagnostic(invalid_request, "invalid_request", error.what());
  } catch (const fruit::NumericalFailure& error) {
    std::fputs(fruit::encode_failure(error).c_str(), stderr);
    return numerical_failure;
  }

  try {
    fruit::publish_result(utf8_path(output_path), payload);
  } catch (const std::system_error& error) {
    return diagnostic(publication_failure, "publication_failure", error.what());
  }
  return exit_code::ok;
}

CROPSIM_CLI_COMMAND("derived-fruit", setup, run);

} // namespace
} // namespace cropsim::cli
