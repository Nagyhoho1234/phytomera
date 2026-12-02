#include "cropsim/foundation/lease.hpp"

namespace cropsim::foundation {

std::uint64_t LeaseTable::acquire(ImmutableBuffer buffer) {
  std::lock_guard<std::mutex> lock(mutex_);
  const std::uint64_t id = next_id_++;
  buffers_.emplace(id, std::move(buffer));
  return id;
}

bool LeaseTable::release(std::uint64_t lease) {
  ImmutableBuffer dropped;  // destroyed outside the lock
  {
    std::lock_guard<std::mutex> lock(mutex_);
    auto it = buffers_.find(lease);
    if (it == buffers_.end()) return false;
    dropped = std::move(it->second);
    buffers_.erase(it);
  }
  return true;
}

std::size_t LeaseTable::live_count() const {
  std::lock_guard<std::mutex> lock(mutex_);
  return buffers_.size();
}

}  // namespace cropsim::foundation
