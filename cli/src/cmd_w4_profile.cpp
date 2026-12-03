#include <cerrno>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <random>
#include <set>
#include <sstream>
#include <stdexcept>
#include <system_error>

#include "cropsim/foundation/status.hpp"
#include "cropsim/sim/w4_profile.hpp"

#include "command.hpp"

namespace cropsim::cli {
namespace {

using sim::Json;
namespace w4 = sim::w4_profile_v1;

bool w4_tag(const Json& format) {
  return format.is_string() && format.get_ref<const std::string&>().starts_with("cropsim-w4-");
}

bool w4_document(const Json& document) {
  return document.is_object() && document.contains("format") && w4_tag(document.at("format"));
}

std::filesystem::path utf8path(const std::string& path) {
  return std::filesystem::path(std::u8string(path.begin(), path.end()));
}

[[noreturn]] void io_error(std::string message) {
  throw foundation::ErrorException({foundation::ErrorCode::io, std::move(message), {}});
}

struct StagingFile {
  std::filesystem::path path;
  bool pending = false;

  ~StagingFile() {
    if (pending) {
      std::error_code ignored;
      std::filesystem::remove(path, ignored);
    }
  }
};

void atomic_output(const std::string& output, const std::string& serialized) {
  const auto target = utf8path(output);
  StagingFile staging;
  std::random_device random;
  std::FILE* file = nullptr;
  for (int attempt = 0; attempt < 16; ++attempt) {
    staging.path = target;
    staging.path += ".w4-tmp-" + std::to_string(random());
#ifdef _WIN32
    const auto open_error = _wfopen_s(&file, staging.path.c_str(), L"wbx");
#else
    file = std::fopen(staging.path.c_str(), "wbx");
    const int open_error = file ? 0 : errno;
#endif
    if (file) break;
    if (open_error != EEXIST)
      io_error("cannot create W4 staging file beside " + output + ": " +
               std::error_code(open_error, std::generic_category()).message());
  }
  if (!file) io_error("cannot reserve W4 staging file beside " + output);
  staging.pending = true;
  const auto written = std::fwrite(serialized.data(), 1, serialized.size(), file);
  const int closed = std::fclose(file);
  if (written != serialized.size() || closed != 0)
    io_error("cannot write or close W4 staging file beside " + output);

  std::error_code failure;
  std::filesystem::rename(staging.path, target, failure);
  if (failure) io_error("cannot replace " + output + ": " + failure.message());
  staging.pending = false;
}

} // namespace

void write_w4_bundle_atomically(const std::string& output, const std::string& serialized) {
  atomic_output(output, serialized);
}

Json read_run_input(const std::string& input) {
  const auto begin = input.find_first_not_of(" \r\n\t");
  std::string source;
  if (begin != std::string::npos && (input[begin] == '{' || input[begin] == '[')) {
    source = input;
  } else {
    if (input.empty()) return sim::read_document(input);
    std::ifstream file(utf8path(input), std::ios::binary);
    if (!file) io_error("cannot read " + input);
    std::ostringstream bytes;
    bytes << file.rdbuf();
    if (file.bad()) io_error("cannot read " + input);
    source = bytes.str();
  }

  std::vector<std::set<std::string>> keys;
  std::string root_key;
  std::string duplicate;
  bool saw_w4_format = false;
  const auto on_parse = [&](int depth, Json::parse_event_t event, Json& value) {
    switch (event) {
    case Json::parse_event_t::object_start:
      keys.emplace_back();
      break;
    case Json::parse_event_t::key: {
      const auto& key = value.get_ref<const std::string&>();
      if (depth == 1) root_key = key;
      if (!keys.back().insert(key).second && duplicate.empty()) duplicate = key.empty() ? "(empty key)" : key;
      break;
    }
    case Json::parse_event_t::value:
      if (depth == 1 && root_key == "format" && w4_tag(value)) saw_w4_format = true;
      break;
    case Json::parse_event_t::object_end:
      keys.pop_back();
      break;
    default:
      break;
    }
    return true;
  };
  Json document;
  try {
    document = Json::parse(source, on_parse);
  } catch (const Json::exception& error) {
    if (saw_w4_format) throw std::invalid_argument(input + ": invalid W4 JSON: " + error.what());
    auto legacy = sim::read_document(input);
    if (w4_document(legacy)) throw std::invalid_argument(input + ": W4 runs require strict JSON");
    return legacy;
  }
  if (saw_w4_format || w4_document(document)) {
    // The JSON lexer can treat a literal NUL as EOF even with trailing bytes.
    if (source.find('\0') != std::string::npos)
      throw std::invalid_argument(input + ": invalid W4 JSON: literal NUL byte");
    if (!duplicate.empty()) throw std::invalid_argument(input + ": duplicate W4 JSON member " + duplicate);
  }
  return document;
}

std::optional<int> try_run_w4(const Json& document, const std::string& input, std::optional<int> target,
                              const std::string& output, bool hashes) {
  if (!w4_document(document)) return std::nullopt;
  try {
    const auto format = document.at("format").get<std::string>();
    const bool resume = format == "cropsim-w4-run-1";
    if (!resume && format != "cropsim-w4-scenario-1")
      throw std::invalid_argument("unsupported W4 format " + format);
    if (target && *target < 0) throw std::invalid_argument("--days must be nonnegative for W4 runs");
    const auto scenario = w4::parse_scenario(resume ? document.at("scenario") : document);
    const auto end = target ? static_cast<unsigned>(*target) : static_cast<unsigned>(scenario.days.size());
    const auto result = resume ? w4::resume_to(document, end) : w4::run_to(scenario, end);
    auto bundle = w4::make_bundle(scenario, result);
    if (hashes) {
      auto digest = Json::array();
      for (const auto& state : bundle.at("snapshots")) digest.push_back(sim::hash128(state.dump()));
      bundle["daily_hashes"] = std::move(digest);
    }
    const auto snapshot = bundle.at("closing_state").dump(2);
    if (!output.empty()) write_w4_bundle_atomically(output, bundle.dump(2));
    std::cout << snapshot << '\n' << std::flush;
    return std::cout ? exit_code::ok : exit_code::io;
  } catch (const Json::exception& error) {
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
