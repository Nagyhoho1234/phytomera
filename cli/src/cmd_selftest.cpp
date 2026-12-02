#include <CLI/CLI.hpp>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <nlohmann/json.hpp>
#include <numeric>
#include <vector>

#include "command.hpp"
#include "cropsim/foundation/build_info.hpp"
#include "cropsim/foundation/ifs_points.hpp"
#include "cropsim/foundation/thread_pool.hpp"

namespace {

using cropsim::cli::GlobalOptions;

bool check(const char* name, bool ok) {
  std::fprintf(stderr, "[%s] %s\n", ok ? "ok" : "FAIL", name);
  return ok;
}

bool thread_pool_smoke(unsigned threads) {
  cropsim::foundation::ThreadPool pool(threads);
  constexpr std::size_t n = 1000003;
  std::vector<std::uint64_t> partial((n + 4095) / 4096, 0);
  pool.parallel_for(n, 4096, [&](std::size_t chunk, std::size_t b, std::size_t e) {
    std::uint64_t s = 0;
    for (std::size_t i = b; i < e; ++i) s += i;
    partial[chunk] = s;
  });
  const std::uint64_t total = std::accumulate(partial.begin(), partial.end(), std::uint64_t{0});
  return total == static_cast<std::uint64_t>(n) * (n - 1) / 2;
}

bool ifs_points_check() {
  cropsim::foundation::ThreadPool pool(4);
  const auto pts = cropsim::foundation::make_ifs_points(100000, 42, cropsim::foundation::Frame::core, &pool);
  if (pts.size() != 100000) return false;
  float max_z = 0;
  for (const auto& p : pts) {
    if (!std::isfinite(p.x) || !std::isfinite(p.y) || !std::isfinite(p.z)) return false;
    max_z = std::fmax(max_z, p.z);
  }
  return max_z > 0.5f && max_z < 1.5f;
}

bool build_info_check() {
  const auto j = nlohmann::json::parse(cropsim::foundation::build_info_json(), nullptr, false);
  return !j.is_discarded() && j.contains("core_version") && j.contains("abi") && j.contains("compiler");
}

void setup(CLI::App& sub) { sub.description("built-in quick checks"); }

int run(const GlobalOptions&) {
  bool ok = true;
  ok &= check("thread pool smoke (1 thread)", thread_pool_smoke(1));
  ok &= check("thread pool smoke (8 threads)", thread_pool_smoke(8));
  ok &= check("ifs points count and bounds", ifs_points_check());
  ok &= check("build info parses", build_info_check());
  std::fprintf(stderr, "selftest %s\n", ok ? "passed" : "FAILED");
  return ok ? cropsim::cli::exit_code::ok : cropsim::cli::exit_code::runtime;
}

}  // namespace

CROPSIM_CLI_COMMAND("selftest", setup, run);
