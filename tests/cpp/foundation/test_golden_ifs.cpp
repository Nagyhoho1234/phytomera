// Determinism golden test (design 10.2): hash of the IFS point set must match the stored value of the same
// toolchain. Regenerate with scripts\test.ps1 -UpdateGolden (sets CROPSIM_UPDATE_GOLDEN=1).
#include <catch2/catch_test_macros.hpp>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <nlohmann/json.hpp>
#include <sstream>

#include "cropsim/foundation/ifs_points.hpp"
#include "cropsim/foundation/thread_pool.hpp"

using namespace cropsim::foundation;

namespace {
std::uint64_t fnv1a(const void* data, std::size_t n) {
  const auto* p = static_cast<const unsigned char*>(data);
  std::uint64_t h = 0xcbf29ce484222325ull;
  for (std::size_t i = 0; i < n; ++i) {
    h ^= p[i];
    h *= 0x100000001b3ull;
  }
  return h;
}
std::string hex(std::uint64_t v) {
  std::ostringstream o;
  o << std::hex << v;
  return o.str();
}
}  // namespace

TEST_CASE("golden: ifs_points_seed42_100k", "[golden][ifs]") {
  ThreadPool pool(6);
  const auto pts = make_ifs_points(100'000, 42, Frame::core, &pool);
  nlohmann::json now;
  now["case"] = "ifs_points_seed42_100k";
  now["count"] = pts.size();
  now["fnv1a64"] = hex(fnv1a(pts.data(), pts.size() * sizeof(IfsPoint)));

  const std::filesystem::path file =
      std::filesystem::path(CROPSIM_GOLDEN_DIR) / CROPSIM_TOOLCHAIN_ID_STR / "ifs_points_seed42_100k.json";
  const char* update = std::getenv("CROPSIM_UPDATE_GOLDEN");
  if (update != nullptr && std::string(update) == "1") {
    std::filesystem::create_directories(file.parent_path());
    std::ofstream(file) << now.dump(2) << "\n";
    SUCCEED("golden file written: " << file.string());
    return;
  }
  REQUIRE(std::filesystem::exists(file));
  std::ifstream in(file);
  const auto golden = nlohmann::json::parse(in);
  CHECK(golden["count"] == now["count"]);
  CHECK(golden["fnv1a64"] == now["fnv1a64"]);
}
