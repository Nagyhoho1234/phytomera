#include <atomic>
#include <cstring>
#include <catch2/catch_test_macros.hpp>
#include <cstdint>
#include <numeric>
#include <stdexcept>
#include <vector>

#include "cropsim/foundation/ifs_points.hpp"
#include "cropsim/foundation/thread_pool.hpp"

using namespace cropsim::foundation;

namespace {
// Per-chunk partial sums of a non-associative float computation, combined in chunk order.
double chunked_sum(ThreadPool& pool, std::size_t n, std::size_t chunk) {
  std::vector<double> partial((n + chunk - 1) / chunk, 0.0);
  pool.parallel_for(n, chunk, [&](std::size_t c, std::size_t b, std::size_t e) {
    double s = 0.0;
    for (std::size_t i = b; i < e; ++i) s += 1.0 / (1.0 + static_cast<double>(i) * 0.37);
    partial[c] = s;
  });
  double total = 0.0;
  for (double p : partial) total += p;
  return total;
}
}  // namespace

TEST_CASE("parallel_for result does not depend on the thread count", "[thread_pool]") {
  ThreadPool one(1);
  ThreadPool many(46);
  REQUIRE(one.size() == 1);
  REQUIRE(many.size() == 46);
  const double a = chunked_sum(one, 5'000'017, 1024);
  const double b = chunked_sum(many, 5'000'017, 1024);
  CHECK(a == b);  // bit-identical, not just close
}

TEST_CASE("parallel_for covers every index exactly once", "[thread_pool]") {
  ThreadPool pool(8);
  std::vector<std::atomic<int>> hits(100'001);
  for (auto& h : hits) h = 0;
  const std::size_t chunks = pool.parallel_for(hits.size(), 777, [&](std::size_t, std::size_t b, std::size_t e) {
    for (std::size_t i = b; i < e; ++i) hits[i].fetch_add(1);
  });
  CHECK(chunks == (100'001 + 776) / 777);
  for (auto& h : hits) REQUIRE(h.load() == 1);
}

TEST_CASE("parallel_for handles empty and tiny ranges", "[thread_pool]") {
  ThreadPool pool(4);
  CHECK(pool.parallel_for(0, 10, [](std::size_t, std::size_t, std::size_t) { FAIL("must not run"); }) == 0);
  int calls = 0;
  CHECK(pool.parallel_for(1, 10, [&](std::size_t c, std::size_t b, std::size_t e) {
          CHECK(c == 0);
          CHECK(b == 0);
          CHECK(e == 1);
          ++calls;
        }) == 1);
  CHECK(calls == 1);
}

TEST_CASE("parallel_for rethrows the first exception", "[thread_pool]") {
  ThreadPool pool(4);
  CHECK_THROWS_AS(pool.parallel_for(1000, 10,
                                    [](std::size_t c, std::size_t, std::size_t) {
                                      if (c == 3) throw std::runtime_error("chunk failed");
                                    }),
                  std::runtime_error);
  // The pool stays usable.
  std::atomic<int> n{0};
  pool.parallel_for(100, 10, [&](std::size_t, std::size_t, std::size_t) { n.fetch_add(1); });
  CHECK(n.load() == 10);
}

TEST_CASE("cancellation stops new chunks", "[thread_pool]") {
  ThreadPool pool(2);
  CancellationToken token;
  std::atomic<int> ran{0};
  const std::size_t chunks = pool.parallel_for(
      1000, 1,
      [&](std::size_t c, std::size_t, std::size_t) {
        ran.fetch_add(1);
        if (c == 5) token.request_cancel();
      },
      &token);
  CHECK(chunks == static_cast<std::size_t>(ran.load()));
  CHECK(chunks < 1000);
}

TEST_CASE("nested parallel_for from a pool task does not deadlock", "[thread_pool]") {
  ThreadPool pool(2);
  std::atomic<int> total{0};
  pool.parallel_for(8, 1, [&](std::size_t, std::size_t, std::size_t) {
    pool.parallel_for(8, 1, [&](std::size_t, std::size_t, std::size_t) { total.fetch_add(1); });
  });
  CHECK(total.load() == 64);
}

TEST_CASE("destructor runs queued tasks and joins", "[thread_pool]") {
  std::atomic<int> done{0};
  {
    ThreadPool pool(3);
    for (int i = 0; i < 100; ++i) pool.submit([&] { done.fetch_add(1); });
  }
  CHECK(done.load() == 100);
}

TEST_CASE("IFS points are identical for 1 and 46 threads", "[thread_pool][ifs]") {
  ThreadPool one(1);
  ThreadPool many(46);
  const auto a = make_ifs_points(300'000, 7, Frame::core, &one);
  const auto b = make_ifs_points(300'000, 7, Frame::core, &many);
  const auto c = make_ifs_points(300'000, 7, Frame::core, nullptr);
  REQUIRE(a.size() == 300'000);
  CHECK(std::memcmp(a.data(), b.data(), a.size() * sizeof(IfsPoint)) == 0);
  CHECK(std::memcmp(a.data(), c.data(), a.size() * sizeof(IfsPoint)) == 0);
  const auto d = make_ifs_points(300'000, 8, Frame::core, &one);
  CHECK(std::memcmp(a.data(), d.data(), a.size() * sizeof(IfsPoint)) != 0);
}

TEST_CASE("IFS Unity frame swaps y and z", "[ifs]") {
  const auto core = make_ifs_points(1000, 3, Frame::core, nullptr);
  const auto unity = make_ifs_points(1000, 3, Frame::unity, nullptr);
  for (std::size_t i = 0; i < core.size(); ++i) {
    REQUIRE(core[i].x == unity[i].x);
    REQUIRE(core[i].y == unity[i].z);
    REQUIRE(core[i].z == unity[i].y);
    REQUIRE(core[i].rgba == unity[i].rgba);
  }
}
