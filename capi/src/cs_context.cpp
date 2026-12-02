#include <algorithm>
#include <cstddef>
#include <cstring>

#include "cs_internal.hpp"

extern "C" {

CS_API cs_status CS_CALL cs_context_create(const cs_context_desc* desc, cs_context** out) {
  CS_GUARD_BEGIN
  if (out == nullptr) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "out is NULL");
  *out = nullptr;
  cs_context_desc d{};
  d.struct_size = sizeof(cs_context_desc);
  d.log_level = 2;
  if (desc != nullptr) {
    if (desc->struct_size < sizeof(uint32_t) * 2) {
      return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "cs_context_desc.struct_size too small");
    }
    // Older (smaller) callers: copy only what they provided; fields they do not know keep defaults.
    const size_t n = std::min<size_t>(desc->struct_size, sizeof(cs_context_desc));
    std::memcpy(&d, desc, n);
    d.struct_size = sizeof(cs_context_desc);
    if (n <= offsetof(cs_context_desc, log_level)) d.log_level = 2;
  }
  if (d.worker_threads > 1024)
    return cropsim::capi::fail(CS_E_OUT_OF_RANGE, "worker thread count exceeds1024");
  if (d.log_level < 0 || d.log_level > 5) {
    return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "log_level must be in 0..5");
  }
  auto ctx = std::make_unique<cs_context>();
  ctx->desc = d;
  ctx->desc.log_dir = nullptr; // borrowed for the duration of this call only
  cropsim::foundation::LogHub::Options lo;
  lo.level = static_cast<cropsim::foundation::LogLevel>(d.log_level);
  if (d.log_dir != nullptr) lo.log_dir = d.log_dir;
  ctx->logs = std::make_unique<cropsim::foundation::LogHub>(lo);
  ctx->pool = std::make_unique<cropsim::foundation::ThreadPool>(d.worker_threads);
  ctx->logs->get("capi")->debug("context created ({} worker threads)", ctx->pool->size());
  *out = cropsim::capi::register_context(std::move(ctx));
  return CS_OK;
  CS_GUARD_END
}

CS_API void CS_CALL cs_context_destroy(cs_context* ctx) {
  CS_GUARD_VOID_BEGIN
  std::unique_ptr<cs_context> owned = cropsim::capi::unregister_context(ctx);
  if (!owned) return;
  owned->logs->get("capi")->debug("context destroyed");
  cropsim::capi::cancel_context_jobs(ctx);
  owned->pool.reset(); // runs queued tasks and joins all workers
  cropsim::capi::release_context_simulations(ctx);
  owned->logs.reset();
  owned->leases.clear();
  cropsim::capi::retire_context(std::move(owned));
  CS_GUARD_VOID_END
}

CS_API cs_status CS_CALL cs_set_log_callback(cs_context* handle, cs_log_fn fn, void* user) {
  CS_GUARD_BEGIN
  CS_REQUIRE_CONTEXT(ctx, handle)
  ctx->logs->set_callback(fn, user);
  return CS_OK;
  CS_GUARD_END
}

} // extern "C"
