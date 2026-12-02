#include <cstring>

#include "cropsim/foundation/ifs_points.hpp"
#include "cs_internal.hpp"

static_assert(sizeof(cs_point_xyzc) == sizeof(cropsim::foundation::IfsPoint));
static_assert(sizeof(cs_point_xyzc) == 16);

namespace {
constexpr uint64_t k_max_debug_points = 1ull << 28;  // 268 M points = 4 GiB
}

extern "C" {

CS_API cs_status CS_CALL cs_debug_make_points(cs_context* handle, uint64_t count, uint64_t seed, int32_t frame,
                                              cs_buffer_view* out) {
  CS_GUARD_BEGIN
  CS_REQUIRE_CONTEXT(ctx, handle)
  if (out == nullptr) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "out is NULL");
  if (out->struct_size < sizeof(cs_buffer_view)) {
    return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "cs_buffer_view.struct_size too small");
  }
  if (frame != CS_FRAME_CORE && frame != CS_FRAME_UNITY) {
    return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "unknown frame");
  }
  if (count > k_max_debug_points) return cropsim::capi::fail(CS_E_OUT_OF_RANGE, "point count too large");
  auto pts = cropsim::foundation::make_ifs_points(count, seed,
                                                  frame == CS_FRAME_UNITY ? cropsim::foundation::Frame::unity
                                                                          : cropsim::foundation::Frame::core,
                                                  ctx->pool.get());
  cs_buffer_view v{};
  v.struct_size = out->struct_size;
  v.element_size = sizeof(cs_point_xyzc);
  v.element_count = count;
  if (count > 0) {
    auto buf = cropsim::foundation::ImmutableBuffer::from_vector(std::move(pts));
    v.data = buf.data();
    v.lease = ctx->leases.acquire(std::move(buf));
  }
  *out = v;
  return CS_OK;
  CS_GUARD_END
}

CS_API cs_status CS_CALL cs_debug_log(cs_context* handle, int32_t level, const char* message,
                                      int32_t from_worker_thread) {
  CS_GUARD_BEGIN
  CS_REQUIRE_CONTEXT(ctx, handle)
  if (message == nullptr) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "message is NULL");
  if (level < 0 || level > 5) return cropsim::capi::fail(CS_E_INVALID_ARGUMENT, "level must be in 0..5");
  auto logger = ctx->logs->get("debug");
  const auto lvl = static_cast<spdlog::level::level_enum>(level);
  if (from_worker_thread != 0) {
    ctx->pool->submit([logger, lvl, text = std::string(message)] { logger->log(lvl, "{}", text); });
  } else {
    logger->log(lvl, "{}", message);
  }
  return CS_OK;
  CS_GUARD_END
}

CS_API void CS_CALL cs_lease_release(cs_context* handle, uint64_t lease) {
  CS_GUARD_VOID_BEGIN
  cs_context* ctx = cropsim::capi::validate_context(handle);
  if (ctx == nullptr) return;
  ctx->leases.release(lease);
  CS_GUARD_VOID_END
}

}  // extern "C"
