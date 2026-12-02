#include <cstring>
#include <chrono>
#include <filesystem>
#include <string>
#include <thread>

#include <catch2/catch_test_macros.hpp>
#include <nlohmann/json.hpp>
#include <windows.h>

#include "cropsim/cropsim.h"
namespace {
struct Api {
  HMODULE module = nullptr;
#define DECLARE(name) decltype(&name) name = nullptr;
  DECLARE(cs_context_create)
  DECLARE(cs_context_destroy)
  DECLARE(cs_sim_create)
  DECLARE(cs_job_status)
  DECLARE(cs_sim_destroy) DECLARE(cs_sim_run_to) DECLARE(cs_sim_current_day) DECLARE(cs_sim_snapshot_json)
      DECLARE(cs_sim_get_mesh) DECLARE(cs_lease_release) DECLARE(cs_sim_run_to_async) DECLARE(cs_job_wait)
          DECLARE(cs_job_progress) DECLARE(cs_job_cancel) DECLARE(cs_job_destroy) DECLARE(cs_scan_create)
              DECLARE(cs_scan_destroy) DECLARE(cs_scan_run) DECLARE(cs_scan_points) DECLARE(cs_scan_stats)
                  DECLARE(cs_sim_metrics_table) DECLARE(cs_sim_parameter_table) DECLARE(cs_last_error_message)
                      DECLARE(cs_export_rsml)
#undef DECLARE
                          Api() {
    wchar_t exe[4096]{};
    GetModuleFileNameW(nullptr, exe, 4096);
    auto path = std::filesystem::path(exe).parent_path() / "cropsim_native.dll";
    module = LoadLibraryW(path.c_str());
    REQUIRE(module);
#define BIND(name)                                                                                           \
  name = reinterpret_cast<decltype(name)>(GetProcAddress(module, #name));                                    \
  REQUIRE(name);
    BIND(cs_context_create)
    BIND(cs_context_destroy)
    BIND(cs_sim_create)
    BIND(cs_job_status)
    BIND(cs_sim_destroy) BIND(cs_sim_run_to) BIND(cs_sim_current_day) BIND(cs_sim_snapshot_json)
        BIND(cs_sim_get_mesh) BIND(cs_lease_release) BIND(cs_sim_run_to_async) BIND(cs_job_wait)
            BIND(cs_job_progress) BIND(cs_job_cancel) BIND(cs_job_destroy) BIND(cs_scan_create)
                BIND(cs_scan_destroy) BIND(cs_scan_run) BIND(cs_scan_points) BIND(cs_scan_stats)
                    BIND(cs_sim_metrics_table) BIND(cs_sim_parameter_table) BIND(cs_last_error_message)
                        BIND(cs_export_rsml)
#undef BIND
  }
};
Api& api() {
  static Api a;
  return a;
}
struct Fixture {
  cs_context* ctx = nullptr;
  cs_sim* sim = nullptr;
  Fixture() {
    cs_context_desc desc{};
    desc.struct_size = sizeof(desc);
    desc.worker_threads = 2;
    REQUIRE(api().cs_context_create(&desc, &ctx) == CS_OK);
    auto root = std::filesystem::path(__FILE__).parent_path().parent_path().parent_path();
    auto spec = nlohmann::json{{"template", (root / "data/crops/tomato/tomato.yaml").string()},
                               {"seed", 42},
                               {"variant", "B"}}
                    .dump();
    REQUIRE(api().cs_sim_create(ctx, spec.c_str(), &sim) == CS_OK);
  }
  ~Fixture() {
    api().cs_sim_destroy(sim);
    api().cs_context_destroy(ctx);
  }
};
} // namespace
TEST_CASE("Simulation ABI validates handles arguments and copied JSON protocol", "[capi][sim]") {
  Fixture f;
  int32_t day = -1;
  REQUIRE(api().cs_sim_current_day(reinterpret_cast<cs_sim*>(1), &day) == CS_E_INVALID_HANDLE);
  REQUIRE(api().cs_sim_current_day(f.sim, nullptr) == CS_E_INVALID_ARGUMENT);
  REQUIRE(api().cs_sim_run_to(f.sim, 30) == CS_OK);
  REQUIRE(api().cs_sim_current_day(f.sim, &day) == CS_OK);
  REQUIRE(day == 30);
  size_t n = 0;
  REQUIRE(api().cs_sim_snapshot_json(f.sim, 30, nullptr, 0, &n) == CS_E_BUFFER_TOO_SMALL);
  REQUIRE(n > 100);
  std::string value(n, '\0');
  REQUIRE(api().cs_sim_snapshot_json(f.sim, 30, value.data(), value.size(), &n) == CS_OK);
  auto j = nlohmann::json::parse(value.c_str());
  REQUIRE(j["day"] == 30);
  REQUIRE(j["metrics"]["height_m"].get<double>() > 0);
  REQUIRE(api().cs_sim_snapshot_json(f.sim, 31, nullptr, 0, &n) == CS_E_OUT_OF_RANGE);
  char tiny[2] = {'X', 'X'};
  REQUIRE(api().cs_sim_snapshot_json(f.sim, 30, tiny, 2, &n) == CS_E_BUFFER_TOO_SMALL);
  REQUIRE(tiny[1] == '\0');
}
TEST_CASE("Mesh leases retain immutable geometry after simulation destruction", "[capi][lease]") {
  Fixture f;
  REQUIRE(api().cs_sim_run_to(f.sim, 60) == CS_OK);
  cs_mesh_request req{};
  req.struct_size = sizeof(req);
  req.day = 60;
  req.frame = CS_FRAME_UNITY;
  cs_mesh_view view{};
  view.struct_size = sizeof(view);
  REQUIRE(api().cs_sim_get_mesh(f.sim, &req, &view) == CS_OK);
  REQUIRE(view.vertex_count > 100);
  REQUIRE(view.indices[0] < view.vertex_count);
  auto first = view.vertices[0];
  auto old = f.sim;
  api().cs_sim_destroy(f.sim);
  f.sim = nullptr;
  REQUIRE(std::memcmp(&first, &view.vertices[0], sizeof(first)) == 0);
  int32_t day = 0;
  REQUIRE(api().cs_sim_current_day(old, &day) == CS_E_INVALID_HANDLE);
  api().cs_lease_release(f.ctx, view.lease);
  api().cs_lease_release(f.ctx, view.lease);
}
TEST_CASE("Asynchronous simulation finishes and jobs reject stale handles", "[capi][job]") {
  Fixture f;
  cs_job* job = nullptr;
  REQUIRE(api().cs_sim_run_to_async(f.sim, -1, &job) == CS_OK);
  REQUIRE(job);
  auto status = api().cs_job_wait(job, 30000);
  REQUIRE(status == CS_OK);
  float p = 0;
  REQUIRE(api().cs_job_progress(job, &p) == CS_OK);
  REQUIRE(p == 1);
  int32_t day = 0;
  REQUIRE(api().cs_sim_current_day(f.sim, &day) == CS_OK);
  REQUIRE(day > 100);
  REQUIRE(day < 500);
  api().cs_job_destroy(job);
  REQUIRE(api().cs_job_progress(job, &p) == CS_E_INVALID_HANDLE);
}
TEST_CASE("Context destruction cancels work joins workers and invalidates simulations", "[capi][job]") {
  Fixture f;
  cs_job* job = nullptr;
  REQUIRE(api().cs_sim_run_to_async(f.sim, -1, &job) == CS_OK);
  api().cs_context_destroy(f.ctx);
  f.ctx = nullptr;
  int32_t day = 0;
  REQUIRE(api().cs_sim_current_day(f.sim, &day) == CS_E_INVALID_HANDLE);
  REQUIRE(api().cs_job_wait(job, 0) == CS_E_INVALID_HANDLE);
}
TEST_CASE("Scanner ABI returns leased labelled points and explicit fiction status", "[capi][lidar]") {
  Fixture f;
  REQUIRE(api().cs_sim_run_to(f.sim, 60) == CS_OK);
  cs_scan* scanner = nullptr;
  REQUIRE(api().cs_scan_create(
              f.ctx, "{\"positions\":[[2,0,1]],\"target\":[0,0,0.7],\"angular_step_deg\":2,\"fov_deg\":20}",
              &scanner) == CS_OK);
  cs_job* job = nullptr;
  REQUIRE(api().cs_scan_run(scanner, f.sim, 60, 1, &job) == CS_OK);
  REQUIRE(api().cs_job_wait(job, 30000) == CS_OK);
  cs_buffer_view view{};
  view.struct_size = sizeof(view);
  REQUIRE(api().cs_scan_points(scanner, &view) == CS_OK);
  REQUIRE(view.element_size == sizeof(cs_scan_point));
  REQUIRE(view.element_count > 0);
  size_t n = 0;
  api().cs_scan_stats(scanner, nullptr, 0, &n);
  std::string json(n, '\0');
  REQUIRE(api().cs_scan_stats(scanner, json.data(), n, &n) == CS_OK);
  REQUIRE(nlohmann::json::parse(json.c_str())["fiction"] == true);
  auto first = *static_cast<const cs_scan_point*>(view.data);
  api().cs_scan_destroy(scanner);
  REQUIRE(first.x == static_cast<const cs_scan_point*>(view.data)->x);
  api().cs_lease_release(f.ctx, view.lease);
  api().cs_job_destroy(job);
}

TEST_CASE("Terminal asynchronous jobs release their target before readers", "[capi][job]") {
  Fixture f;
  REQUIRE(api().cs_sim_run_to(f.sim, 60) == CS_OK);
  const auto observe_completion = [](cs_job* job, int iteration) {
    if (iteration % 2 == 0) {
      REQUIRE(api().cs_job_wait(job, 30000) == CS_OK);
    } else {
      const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(30);
      cs_status status = CS_E_BUSY;
      do {
        REQUIRE(api().cs_job_status(job, &status) == CS_OK);
        if (status == CS_E_BUSY) std::this_thread::yield();
      } while (status == CS_E_BUSY && std::chrono::steady_clock::now() < deadline);
      REQUIRE(status == CS_OK);
    }
  };
  constexpr int repeats = 64;

  SECTION("Scanner data is immediately readable") {
    cs_scan* scanner = nullptr;
    REQUIRE(api().cs_scan_create(
                f.ctx, R"({"positions":[[2,0,1]],"target":[0,0,0.7],"angular_step_deg":2,"fov_deg":20})",
                &scanner) == CS_OK);
    for (int iteration = 0; iteration < repeats; ++iteration) {
      CAPTURE(iteration);
      cs_job* job = nullptr;
      REQUIRE(api().cs_scan_run(scanner, f.sim, 60, 1, &job) == CS_OK);
      observe_completion(job, iteration);
      cs_buffer_view view{};
      view.struct_size = sizeof(view);
      REQUIRE(api().cs_scan_points(scanner, &view) == CS_OK);
      REQUIRE(view.element_count > 0);
      api().cs_lease_release(f.ctx, view.lease);
      api().cs_job_destroy(job);
    }
    api().cs_scan_destroy(scanner);
  }
  SECTION("Simulation state and final progress are immediately readable") {
    for (int iteration = 0; iteration < repeats; ++iteration) {
      CAPTURE(iteration);
      cs_job* job = nullptr;
      REQUIRE(api().cs_sim_run_to_async(f.sim, 61, &job) == CS_OK);
      observe_completion(job, iteration);
      int32_t day = -1;
      REQUIRE(api().cs_sim_current_day(f.sim, &day) == CS_OK);
      CHECK(day == 61);
      float progress = 0;
      REQUIRE(api().cs_job_progress(job, &progress) == CS_OK);
      CHECK(progress == 1);
      api().cs_job_destroy(job);
    }
  }
}

TEST_CASE("Column tables retain typed columns and provenance after producer destruction", "[capi][table]") {
  Fixture f;
  REQUIRE(api().cs_sim_run_to(f.sim, 30) == CS_OK);
  cs_table_view metrics{};
  metrics.struct_size = sizeof(metrics);
  REQUIRE(api().cs_sim_metrics_table(f.sim, &metrics) == CS_OK);
  REQUIRE(metrics.row_count == 31);
  REQUIRE(metrics.column_count >= 6);
  REQUIRE(std::string(metrics.columns[0].name) == "day");
  REQUIRE(metrics.columns[0].type == CS_COLUMN_F64);
  REQUIRE(static_cast<const double*>(metrics.columns[0].data)[30] == 30);
  cs_table_view parameters{};
  parameters.struct_size = sizeof(parameters);
  REQUIRE(api().cs_sim_parameter_table(f.sim, &parameters) == CS_OK);
  REQUIRE(parameters.row_count > 100);
  api().cs_sim_destroy(f.sim);
  f.sim = nullptr;
  REQUIRE(static_cast<const double*>(metrics.columns[0].data)[30] == 30);
  REQUIRE(std::string(parameters.columns[0].name) == "path");
  api().cs_lease_release(f.ctx, metrics.lease);
  api().cs_lease_release(f.ctx, parameters.lease);
}
TEST_CASE("Async job errors restore useful diagnostics on the calling thread", "[capi][job]") {
  Fixture f;
  REQUIRE(api().cs_sim_run_to(f.sim, 30) == CS_OK);
  cs_scan* scanner = nullptr;
  REQUIRE(api().cs_scan_create(f.ctx, "{\"angular_step_deg\":0}", &scanner) == CS_OK);
  cs_job* job = nullptr;
  REQUIRE(api().cs_scan_run(scanner, f.sim, 30, 0, &job) == CS_OK);
  REQUIRE(api().cs_job_wait(job, 30000) == CS_E_INVALID_ARGUMENT);
  size_t n = 0;
  api().cs_last_error_message(nullptr, 0, &n);
  std::string error(n, '\0');
  api().cs_last_error_message(error.data(), n, &n);
  REQUIRE(error.find("scanner") != std::string::npos);
  api().cs_job_destroy(job);
  api().cs_scan_destroy(scanner);
}

TEST_CASE("Destroyed context handles never alias newly created contexts", "[capi][handle]") {
  cs_context* stale = nullptr;
  REQUIRE(api().cs_context_create(nullptr, &stale) == CS_OK);
  api().cs_context_destroy(stale);
  for (int i = 0; i < 20; ++i) {
    cs_context* fresh = nullptr;
    REQUIRE(api().cs_context_create(nullptr, &fresh) == CS_OK);
    cs_sim* sim = nullptr;
    REQUIRE(api().cs_sim_create(stale, "{}", &sim) == CS_E_INVALID_HANDLE);
    api().cs_context_destroy(fresh);
  }
}
