#include "cropsim/foundation/thread_pool.hpp"

#include <algorithm>
#include <exception>

namespace cropsim::foundation {

unsigned ThreadPool::default_threads() noexcept {
  const unsigned hc = std::thread::hardware_concurrency();
  return hc > 3 ? hc - 2 : 1;
}

ThreadPool::ThreadPool(unsigned threads) {
  if (threads == 0) threads = default_threads();
  workers_.reserve(threads);
  for (unsigned i = 0; i < threads; ++i) workers_.emplace_back([this] { worker_main(); });
}

ThreadPool::~ThreadPool() {
  {
    std::lock_guard<std::mutex> lock(mutex_);
    stop_ = true;
  }
  cv_.notify_all();
  for (auto& t : workers_) t.join();
}

void ThreadPool::worker_main() {
  for (;;) {
    std::function<void()> task;
    {
      std::unique_lock<std::mutex> lock(mutex_);
      cv_.wait(lock, [this] { return stop_ || !queue_.empty(); });
      if (queue_.empty()) return;  // stop_ and drained
      task = std::move(queue_.front());
      queue_.pop_front();
    }
    try {
      task();
    } catch (...) {
    }
  }
}

void ThreadPool::submit(std::function<void()> task) {
  {
    std::lock_guard<std::mutex> lock(mutex_);
    queue_.push_back(std::move(task));
  }
  cv_.notify_one();
}

namespace {
struct ForState {
  std::size_t n = 0;
  std::size_t chunk = 0;
  std::size_t chunk_count = 0;
  const ThreadPool::ChunkFn* fn = nullptr;
  bool has_cancel = false;
  CancellationToken cancel;  // copy: shares the flag, outlives the caller's token for late helpers
  std::atomic<std::size_t> next{0};
  std::atomic<std::size_t> ran{0};
  std::atomic<bool> failed{false};
  std::mutex m;
  std::condition_variable cv;
  std::size_t done = 0;  // chunks claimed and finished (guarded by m)
  std::size_t claimed = 0;  // chunks claimed (guarded by m)
  std::exception_ptr error;

  // Claims and runs chunks until none are left. Returns when this thread can find no more work.
  void run() {
    for (;;) {
      std::size_t c;
      {
        std::lock_guard<std::mutex> lock(m);
        if (failed.load() || (has_cancel && cancel.cancelled())) return;
        c = next.load();
        if (c >= chunk_count) return;
        next.store(c + 1);
        ++claimed;
      }
      const std::size_t b = c * chunk;
      const std::size_t e = std::min(n, b + chunk);
      try {
        (*fn)(c, b, e);
        ran.fetch_add(1);
      } catch (...) {
        std::lock_guard<std::mutex> lock(m);
        if (!error) error = std::current_exception();
        failed.store(true);
      }
      {
        std::lock_guard<std::mutex> lock(m);
        ++done;
      }
      cv.notify_all();
    }
  }
};
}  // namespace

std::size_t ThreadPool::parallel_for(std::size_t n, std::size_t chunk, const ChunkFn& fn,
                                     const CancellationToken* cancel) {
  if (n == 0) return 0;
  if (chunk == 0) chunk = 1;
  auto state = std::make_shared<ForState>();
  state->n = n;
  state->chunk = chunk;
  state->chunk_count = (n + chunk - 1) / chunk;
  state->fn = &fn;
  if (cancel != nullptr) {
    state->has_cancel = true;
    state->cancel = *cancel;
  }

  // Helpers only claim chunks; the caller also claims, so progress never depends on free workers.
  const std::size_t helpers = std::min<std::size_t>(workers_.size(), state->chunk_count - 1);
  for (std::size_t i = 0; i < helpers; ++i) submit([state] { state->run(); });

  state->run();

  // Wait until every claimed chunk has finished. A late helper that starts after this point finds
  // nothing to claim (next >= chunk_count, failed or cancelled) and never touches fn.
  std::unique_lock<std::mutex> lock(state->m);
  state->cv.wait(lock, [&] { return state->done == state->claimed; });
  if (state->error) std::rethrow_exception(state->error);
  return state->ran.load();
}

}  // namespace cropsim::foundation
