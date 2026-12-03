#include <filesystem>
#include <limits>
#include <memory>
#include <string>

#include <catch2/catch_test_macros.hpp>
#include <nlohmann/json.hpp>
#include <windows.h>

#include "cropsim/cropsim.h"

namespace {
template <typename Symbol> Symbol bind(HMODULE dll, const char* name) {
  const auto symbol = reinterpret_cast<Symbol>(GetProcAddress(dll, name));
  REQUIRE(symbol != nullptr);
  return symbol;
}
} // namespace

TEST_CASE("Scanner ABI acknowledges only published explicit observation seeds", "[capi][observation-seed]") {
  wchar_t executable[4096]{};
  REQUIRE(GetModuleFileNameW(nullptr, executable, 4096) > 0);
  const auto dll =
      LoadLibraryW((std::filesystem::path(executable).parent_path() / "cropsim_native.dll").c_str());
  REQUIRE(dll != nullptr);
  const std::unique_ptr<std::remove_pointer_t<HMODULE>, decltype(&FreeLibrary)> library(dll, FreeLibrary);
  const auto context_create = bind<decltype(&cs_context_create)>(dll, "cs_context_create");
  const auto context_destroy = bind<decltype(&cs_context_destroy)>(dll, "cs_context_destroy");
  const auto sim_create = bind<decltype(&cs_sim_create)>(dll, "cs_sim_create");
  const auto sim_run = bind<decltype(&cs_sim_run_to)>(dll, "cs_sim_run_to");
  const auto scan_create = bind<decltype(&cs_scan_create)>(dll, "cs_scan_create");
  const auto scan_run = bind<decltype(&cs_scan_run)>(dll, "cs_scan_run");
  const auto scan_stats = bind<decltype(&cs_scan_stats)>(dll, "cs_scan_stats");
  const auto job_wait = bind<decltype(&cs_job_wait)>(dll, "cs_job_wait");
  const auto job_cancel = bind<decltype(&cs_job_cancel)>(dll, "cs_job_cancel");
  const auto job_destroy = bind<decltype(&cs_job_destroy)>(dll, "cs_job_destroy");
  const auto last_error = bind<decltype(&cs_last_error_message)>(dll, "cs_last_error_message");

  using nlohmann::json;
  cs_context_desc desc{};
  desc.struct_size = sizeof(desc);
  desc.worker_threads = 1;
  cs_context* raw_context = nullptr;
  REQUIRE(context_create(&desc, &raw_context) == CS_OK);
  const std::unique_ptr<cs_context, decltype(context_destroy)> context(raw_context, context_destroy);
  const auto root = std::filesystem::path(__FILE__).parent_path().parent_path().parent_path();
  const json spec{
      {"template", (root / "data/crops/tomato/tomato.yaml").string()}, {"seed", 42}, {"variant", "B"}};
  cs_sim* sim = nullptr;
  REQUIRE(sim_create(context.get(), spec.dump().c_str(), &sim) == CS_OK);
  REQUIRE(sim_run(sim, 61) == CS_OK);

  const auto create_scan = [&](const json& options) {
    cs_scan* scanner = nullptr;
    REQUIRE(scan_create(context.get(), options.dump().c_str(), &scanner) == CS_OK);
    return scanner;
  };
  const auto submit_scan = [&](cs_scan* scanner, int day, int below) {
    cs_job* raw_job = nullptr;
    REQUIRE(scan_run(scanner, sim, day, below, &raw_job) == CS_OK);
    return std::unique_ptr<cs_job, decltype(job_destroy)>(raw_job, job_destroy);
  };
  const auto stats = [&](cs_scan* scanner) {
    size_t needed = 0;
    REQUIRE(scan_stats(scanner, nullptr, 0, &needed) == CS_E_BUFFER_TOO_SMALL);
    std::string buffer(needed, '\0');
    REQUIRE(scan_stats(scanner, buffer.data(), buffer.size(), &needed) == CS_OK);
    return json::parse(buffer.c_str());
  };

  json options{{"positions", {{2, 0, 1}}}, {"target", {0, 0, .7}}, {"angular_step_deg", 2}, {"fov_deg", 20}};
  constexpr auto maximum = (std::numeric_limits<uint64_t>::max)();
  options["observation_seed"] = maximum;
  options["range_noise_m"] = .002;
  auto* observed = create_scan(options);
  CHECK_FALSE(stats(observed).contains("effective_observation_seed"));
  auto job = submit_scan(observed, 60, 1);
  REQUIRE(job_wait(job.get(), 30000) == CS_OK);
  const auto published = stats(observed);
  CHECK(published.at("effective_observation_seed").get<uint64_t>() == maximum);
  CHECK(published.at("point_count").get<size_t>() > 0);
  CHECK(published.at("fiction") == true);

  options["observation_seed"] = true;
  auto* rejected = create_scan(options);
  const auto rejected_job = submit_scan(rejected, 60, 1);
  REQUIRE(job_wait(rejected_job.get(), 30000) == CS_E_VALIDATION);
  size_t needed = 0;
  char message[256]{};
  REQUIRE(last_error(message, sizeof(message), &needed) == CS_OK);
  CHECK(std::string(message).find("/observation_seed") != std::string::npos);
  const auto rejected_stats = stats(rejected);
  CHECK_FALSE(rejected_stats.contains("effective_observation_seed"));
  CHECK(rejected_stats.at("point_count") == 0);

  // The single worker processes the dense, empty observation before the two cancelled requests.
  const json blocker_config{{"positions", {{0, 0, 10}, {0, 0, 11}}},
                            {"target", {0, 0, 12}},
                            {"angular_step_deg", .025},
                            {"fov_deg", 20}};
  auto* blocker = create_scan(blocker_config);
  options["observation_seed"] = 0;
  auto* untouched = create_scan(options);
  auto blocker_job = submit_scan(blocker, 60, 1);
  auto cancelled = submit_scan(observed, 61, 0);
  job_cancel(cancelled.get());
  auto first_cancelled = submit_scan(untouched, 61, 0);
  job_cancel(first_cancelled.get());
  REQUIRE(job_wait(cancelled.get(), 30000) == CS_E_CANCELLED);
  REQUIRE(job_wait(first_cancelled.get(), 30000) == CS_E_CANCELLED);
  REQUIRE(job_wait(blocker_job.get(), 30000) == CS_OK);
  CHECK(stats(observed) == published);
  const auto untouched_stats = stats(untouched);
  CHECK_FALSE(untouched_stats.contains("effective_observation_seed"));
  CHECK(untouched_stats.at("point_count") == 0);
  CHECK_FALSE(stats(blocker).contains("effective_observation_seed"));
}
