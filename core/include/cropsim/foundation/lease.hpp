#pragma once
// Reference-counted immutable buffers handed out to the host as 64-bit lease ids (design 5.4).
// The memory stays valid until the lease is released AND every other owner dropped it (deferred
// free): destroying the producer while the host still holds a lease is safe.
#include <cstddef>
#include <cstdint>
#include <memory>
#include <mutex>
#include <unordered_map>
#include <utility>
#include <vector>

namespace cropsim::foundation {

class ImmutableBuffer {
 public:
  ImmutableBuffer() = default;

  // Takes ownership of a vector's storage without copying.
  template <class T> static ImmutableBuffer from_vector(std::vector<T> v) {
    auto owner = std::make_shared<const std::vector<T>>(std::move(v));
    ImmutableBuffer b;
    b.data_ = owner->data();
    b.size_bytes_ = owner->size() * sizeof(T);
    b.element_size_ = sizeof(T);
    b.owner_ = std::move(owner);
    return b;
  }

  const void* data() const noexcept { return data_; }
  std::size_t size_bytes() const noexcept { return size_bytes_; }
  std::size_t element_size() const noexcept { return element_size_; }
  std::size_t element_count() const noexcept { return element_size_ == 0 ? 0 : size_bytes_ / element_size_; }

 private:
  std::shared_ptr<const void> owner_;
  const void* data_ = nullptr;
  std::size_t size_bytes_ = 0;
  std::size_t element_size_ = 0;
};

class LeaseTable {
 public:
  // Returns a new lease id (>= 1, never reused within this table). The table keeps the buffer alive.
  std::uint64_t acquire(ImmutableBuffer buffer);

  // Drops the table's reference. Returns false for unknown (or already released) ids.
  bool release(std::uint64_t lease);

  std::size_t live_count() const;
  std::size_t live_bytes() const;
  void clear();

 private:
  mutable std::mutex mutex_;
  std::unordered_map<std::uint64_t, ImmutableBuffer> buffers_;
  std::uint64_t next_id_ = 1;
};

} // namespace cropsim::foundation
