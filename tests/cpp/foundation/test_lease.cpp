#include <catch2/catch_test_macros.hpp>
#include <memory>
#include <vector>

#include "cropsim/foundation/lease.hpp"

using namespace cropsim::foundation;

namespace {
struct Tracked {
  explicit Tracked(int* counter) : counter_(counter) { ++*counter_; }
  Tracked(const Tracked& o) : counter_(o.counter_) { ++*counter_; }
  Tracked(Tracked&& o) noexcept : counter_(o.counter_) { ++*counter_; }
  ~Tracked() { --*counter_; }
  int* counter_;
  int value = 0;
};
}  // namespace

TEST_CASE("lease ids are unique and never reused", "[lease]") {
  LeaseTable t;
  const auto a = t.acquire(ImmutableBuffer::from_vector(std::vector<int>{1, 2, 3}));
  const auto b = t.acquire(ImmutableBuffer::from_vector(std::vector<int>{4}));
  CHECK(a >= 1);
  CHECK(b > a);
  CHECK(t.live_count() == 2);
  CHECK(t.release(a));
  const auto c = t.acquire(ImmutableBuffer::from_vector(std::vector<int>{5}));
  CHECK(c > b);
  CHECK(t.live_count() == 2);
}

TEST_CASE("release of unknown or already released leases is reported", "[lease]") {
  LeaseTable t;
  const auto a = t.acquire(ImmutableBuffer::from_vector(std::vector<float>{1.f}));
  CHECK(t.release(a));
  CHECK_FALSE(t.release(a));
  CHECK_FALSE(t.release(12345));
  CHECK_FALSE(t.release(0));
}

TEST_CASE("buffer exposes its data and stays valid until release", "[lease]") {
  LeaseTable t;
  ImmutableBuffer b = ImmutableBuffer::from_vector(std::vector<int>{10, 20, 30});
  const int* p = static_cast<const int*>(b.data());
  CHECK(b.element_count() == 3);
  CHECK(b.element_size() == sizeof(int));
  const auto id = t.acquire(std::move(b));
  CHECK(p[0] == 10);
  CHECK(p[2] == 30);
  t.release(id);
}

TEST_CASE("free is deferred while another owner holds the buffer", "[lease]") {
  int alive = 0;
  ImmutableBuffer producer_copy;
  {
    LeaseTable t;
    std::vector<Tracked> v;
    v.emplace_back(&alive);
    v.emplace_back(&alive);
    ImmutableBuffer b = ImmutableBuffer::from_vector(std::move(v));
    producer_copy = b;  // the "simulation" keeps its own reference
    const auto id = t.acquire(std::move(b));
    CHECK(alive == 2);
    t.release(id);
    CHECK(alive == 2);  // producer still holds it
  }
  CHECK(alive == 2);
  producer_copy = ImmutableBuffer();
  CHECK(alive == 0);
}

TEST_CASE("destroying the table releases outstanding buffers", "[lease]") {
  int alive = 0;
  {
    LeaseTable t;
    std::vector<Tracked> v;
    v.emplace_back(&alive);
    t.acquire(ImmutableBuffer::from_vector(std::move(v)));
    CHECK(alive == 1);
  }
  CHECK(alive == 0);
}
