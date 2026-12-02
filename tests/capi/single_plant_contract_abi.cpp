#include <filesystem>
#include <limits>
#include <memory>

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

TEST_CASE("V1 ABI validates budget and forcing before changing simulation state", "[capi][run-spec-v1]") {
  wchar_t executable[4096]{};
  REQUIRE(GetModuleFileNameW(nullptr, executable, 4096) > 0);
  const auto dll =
      LoadLibraryW((std::filesystem::path(executable).parent_path() / "cropsim_native.dll").c_str());
  REQUIRE(dll != nullptr);
  const std::unique_ptr<std::remove_pointer_t<HMODULE>, decltype(&FreeLibrary)> library(dll, FreeLibrary);
  const auto context_create = bind<decltype(&cs_context_create)>(dll, "cs_context_create");
  const auto context_destroy = bind<decltype(&cs_context_destroy)>(dll, "cs_context_destroy");
  const auto sim_create = bind<decltype(&cs_sim_create)>(dll, "cs_sim_create");
  const auto sim_destroy = bind<decltype(&cs_sim_destroy)>(dll, "cs_sim_destroy");
  const auto diagnostics = bind<decltype(&cs_sim_get_diagnostics)>(dll, "cs_sim_get_diagnostics");
  const auto last_error = bind<decltype(&cs_last_error_message)>(dll, "cs_last_error_message");

  cs_context_desc desc{};
  desc.struct_size = sizeof(desc);
  desc.worker_threads = 1;
  desc.memory_budget_bytes = 1000000;
  cs_context* raw_context = nullptr;
  REQUIRE(context_create(&desc, &raw_context) == CS_OK);
  const std::unique_ptr<cs_context, decltype(context_destroy)> context(raw_context, context_destroy);
  const auto root = std::filesystem::path(__FILE__).parent_path().parent_path().parent_path();
  using nlohmann::json;
  json spec{{"run_spec_version", 1}, {"template", (root / "data/crops/tomato/tomato.yaml").string()}};

  SECTION("Context budget cap follows validation of the requested budget") {
    for (const auto& budget : {json(-1), json(2000000.5), json(0), json::parse("18446744073709551616")}) {
      CAPTURE(budget);
      spec["memory_budget_bytes"] = budget;
      cs_sim* sim = nullptr;
      CHECK(sim_create(context.get(), spec.dump().c_str(), &sim) == CS_E_VALIDATION);
      REQUIRE(sim == nullptr);
      char message[256]{};
      size_t needed = 0;
      REQUIRE(last_error(message, sizeof(message), &needed) == CS_OK);
      CHECK(std::string(message).find("/memory_budget_bytes") != std::string::npos);
    }
    auto invalid_evidence = spec;
    invalid_evidence.erase("memory_budget_bytes");
    invalid_evidence["scenario_info"] = {
        {"id", "invalid-evidence"},
        {"evidence",
         json::array({{{"path", "/memory_budget_bytes"}, {"conf", "D"}, {"note", "Runtime-only"}}})}};
    cs_sim* rejected_sim = nullptr;
    CHECK(sim_create(context.get(), invalid_evidence.dump().c_str(), &rejected_sim) == CS_E_VALIDATION);
    REQUIRE(rejected_sim == nullptr);
    char message[256]{};
    size_t error_size = 0;
    REQUIRE(last_error(message, sizeof(message), &error_size) == CS_OK);
    CHECK(std::string(message).find("/scenario_info/evidence/0/path") != std::string::npos);

    spec["memory_budget_bytes"] = (std::numeric_limits<uint64_t>::max)();
    spec["seed"] = (std::numeric_limits<uint64_t>::max)();
    cs_sim* raw_sim = nullptr;
    REQUIRE(sim_create(context.get(), spec.dump().c_str(), &raw_sim) == CS_OK);
    const std::unique_ptr<cs_sim, decltype(sim_destroy)> sim(raw_sim, sim_destroy);
    size_t needed = 0;
    REQUIRE(diagnostics(sim.get(), nullptr, 0, &needed) == CS_E_BUFFER_TOO_SMALL);
    std::string buffer(needed, char{});
    REQUIRE(diagnostics(sim.get(), buffer.data(), buffer.size(), &needed) == CS_OK);
    const auto report = json::parse(buffer.c_str());
    CHECK(report.at("memory_budget_bytes") == desc.memory_budget_bytes);
    CHECK(report.at("resolved_inputs").at("biological_seed").get<uint64_t>() ==
          (std::numeric_limits<uint64_t>::max)());
  }

  SECTION("Async jobs validate the whole requested horizon before enqueueing") {
    const auto run_async = bind<decltype(&cs_sim_run_to_async)>(dll, "cs_sim_run_to_async");
    const auto current_day = bind<decltype(&cs_sim_current_day)>(dll, "cs_sim_current_day");
    const auto job_wait = bind<decltype(&cs_job_wait)>(dll, "cs_job_wait");
    const auto job_destroy = bind<decltype(&cs_job_destroy)>(dll, "cs_job_destroy");
    spec["environment"]["daily_temperature"] = {18, 19};
    cs_sim* raw_sim = nullptr;
    REQUIRE(sim_create(context.get(), spec.dump().c_str(), &raw_sim) == CS_OK);
    const std::unique_ptr<cs_sim, decltype(sim_destroy)> sim(raw_sim, sim_destroy);
    cs_job* raw_job = nullptr;
    CHECK(run_async(sim.get(), 3, &raw_job) == CS_E_VALIDATION);
    REQUIRE(raw_job == nullptr);
    int32_t day = -1;
    REQUIRE(current_day(sim.get(), &day) == CS_OK);
    CHECK(day == 0);
    REQUIRE(run_async(sim.get(), 2, &raw_job) == CS_OK);
    const std::unique_ptr<cs_job, decltype(job_destroy)> job(raw_job, job_destroy);
    REQUIRE(job_wait(job.get(), 10000) == CS_OK);
    REQUIRE(current_day(sim.get(), &day) == CS_OK);
    CHECK(day == 2);
  }
}
