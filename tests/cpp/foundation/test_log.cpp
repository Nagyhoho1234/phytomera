#include <atomic>
#include <catch2/catch_test_macros.hpp>
#include <string>
#include <thread>
#include <vector>

#include "cropsim/foundation/log.hpp"

using namespace cropsim::foundation;

namespace {
struct Capture {
  std::atomic<int> count{0};
  std::vector<std::string> lines;
  std::atomic<std::thread::id> last_thread;
};
void on_log(void* user, std::int32_t level, const char* logger, const char* message) {
  auto* c = static_cast<Capture*>(user);
  c->count.fetch_add(1);
  c->lines.push_back(std::to_string(level) + "|" + logger + "|" + message);
}
}  // namespace

TEST_CASE("callback receives level, logger name and message", "[log]") {
  LogHub::Options o;
  o.level = LogLevel::debug;
  LogHub hub(o);
  Capture cap;
  hub.set_callback(&on_log, &cap);
  hub.get("sim")->info("hello {}", 42);
  hub.get("sim")->trace("filtered out");
  hub.get("geometry")->error("bad");
  REQUIRE(cap.lines.size() == 2);
  CHECK(cap.lines[0] == "2|sim|hello 42");
  CHECK(cap.lines[1] == "4|geometry|bad");
}

TEST_CASE("clearing the callback stops delivery", "[log]") {
  LogHub hub(LogHub::Options{});
  Capture cap;
  hub.set_callback(&on_log, &cap);
  hub.get("a")->warn("one");
  hub.set_callback(nullptr, nullptr);
  hub.get("a")->warn("two");
  CHECK(cap.count.load() == 1);
}

TEST_CASE("level change applies to existing loggers", "[log]") {
  LogHub hub(LogHub::Options{});
  Capture cap;
  hub.set_callback(&on_log, &cap);
  auto l = hub.get("x");
  l->debug("hidden");
  hub.set_level(LogLevel::trace);
  l->debug("shown");
  CHECK(cap.count.load() == 1);
  CHECK(hub.level() == LogLevel::trace);
}

TEST_CASE("logging from several threads is safe", "[log]") {
  LogHub::Options o;
  LogHub hub(o);
  Capture cap;
  hub.set_callback(&on_log, &cap);  // callback serialised by the sink mutex
  std::vector<std::thread> ts;
  for (int t = 0; t < 8; ++t) {
    ts.emplace_back([&hub] {
      auto l = hub.get("mt");
      for (int i = 0; i < 100; ++i) l->info("m{}", i);
    });
  }
  for (auto& t : ts) t.join();
  CHECK(cap.count.load() == 800);
}
