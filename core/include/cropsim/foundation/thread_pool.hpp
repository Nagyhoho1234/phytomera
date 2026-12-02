#pragma once
// Fixed-size thread pool. parallel_for uses fixed chunking, so the chunk boundaries (and therefore any
// per-chunk results combined in chunk order) never depend on the number of threads (design 4.15).
#include <atomic>
#include <condition_variable>
#include <cstddef>
#include <deque>
#include <functional>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>

namespace cropsim::foundation {

class CancellationToken {
 public:
  CancellationToken() : flag_(std::make_shared<std::atomic<bool>>(false)) {}
  void request_cancel() noexcept { flag_->store(true, std::memory_order_relaxed); }
  bool cancelled() const noexcept { return flag_->load(std::memory_order_relaxed); }

 private:
  std::shared_ptr<std::atomic<bool>> flag_;
};

class ThreadPool {
 public:
  // fn(chunk_index, begin, end) is called once per chunk [begin, end) of [0, n).
  using ChunkFn = std::function<void(std::size_t chunk_index, std::size_t begin, std::size_t end)>;

  explicit ThreadPool(unsigned threads);  // threads >= 1 (0 is treated as default_threads())
  ~ThreadPool();                          // runs queued tasks, then joins all workers
  ThreadPool(const ThreadPool&) = delete;
  ThreadPool& operator=(const ThreadPool&) = delete;

  unsigned size() const noexcept { return static_cast<unsigned>(workers_.size()); }

  // hardware_concurrency() - 2, at least 1.
  static unsigned default_threads() noexcept;

  // Queues a task on a worker thread. Exceptions escaping the task are swallowed (tasks should handle
  // their own errors).
  void submit(std::function<void()> task);

  // Splits [0, n) into chunks of `chunk` elements (the last may be shorter) and runs them on the
  // workers and the calling thread. Blocks until all started chunks are done. If a chunk throws, the
  // first exception is rethrown here after the remaining chunks were skipped. If `cancel` is set and
  // becomes cancelled, no further chunks start. Returns the number of chunks that ran.
  std::size_t parallel_for(std::size_t n, std::size_t chunk, const ChunkFn& fn,
                           const CancellationToken* cancel = nullptr);

 private:
  void worker_main();

  std::vector<std::thread> workers_;
  std::deque<std::function<void()>> queue_;
  std::mutex mutex_;
  std::condition_variable cv_;
  bool stop_ = false;
};

}  // namespace cropsim::foundation
