// Private helpers of the C ABI implementation: handle validation, last error, guard macros.
#pragma once
#include <atomic>
#include <cstdint>
#include <memory>
#include <string>

#include "cropsim/cropsim.h"
#include "cropsim/foundation/lease.hpp"
#include "cropsim/foundation/log.hpp"
#include "cropsim/foundation/status.hpp"
#include "cropsim/foundation/thread_pool.hpp"

static_assert(CS_ABI_VERSION_MAJOR == CROPSIM_ABI_VERSION_MAJOR_FOR_CHECK, "ABI major mismatch with build");
static_assert(CS_ABI_VERSION_MINOR == CROPSIM_ABI_VERSION_MINOR_FOR_CHECK, "ABI minor mismatch with build");

struct cs_context {
  static constexpr std::uint32_t k_magic = 0x43535843u;  // CSXC
  std::uint32_t magic = k_magic;
  std::uint64_t generation = 0;
  cs_context_desc desc{};
  std::unique_ptr<cropsim::foundation::LogHub> logs;
  std::unique_ptr<cropsim::foundation::ThreadPool> pool;
  cropsim::foundation::LeaseTable leases;
};

namespace cropsim::capi {

// Thread-local last error (design 5.1).
void set_last_error(const std::string& message);
void clear_last_error() noexcept;
const std::string& last_error() noexcept;

// Records the error and returns its status code.
cs_status fail(cs_status code, const std::string& message);
cs_status fail(const foundation::Error& error);

// Handle registry: a handle is valid only if it was created by cs_context_create, not destroyed, and
// carries the right magic. Foreign pointers are never dereferenced.
cs_context* register_context(std::unique_ptr<cs_context> ctx);
cs_context* validate_context(cs_context* handle) noexcept;  // nullptr if invalid
std::unique_ptr<cs_context> unregister_context(cs_context* handle) noexcept;

}  // namespace cropsim::capi

#define CS_GUARD_BEGIN \
  try {                \
    ::cropsim::capi::clear_last_error();

#define CS_GUARD_END                                                                         \
  }                                                                                          \
  catch (...) {                                                                              \
    return ::cropsim::capi::fail(::cropsim::foundation::error_from_current_exception());     \
  }

// For functions that return void: swallow everything.
#define CS_GUARD_VOID_BEGIN \
  try {

#define CS_GUARD_VOID_END \
  }                       \
  catch (...) {           \
  }

#define CS_REQUIRE_CONTEXT(var, handle)                                                        \
  cs_context* var = ::cropsim::capi::validate_context(handle);                                 \
  if (var == nullptr) {                                                                        \
    return ::cropsim::capi::fail(CS_E_INVALID_HANDLE, "invalid or foreign cs_context handle"); \
  }

namespace cropsim::capi { void cancel_context_jobs(cs_context* ctx); void release_context_simulations(cs_context* ctx); }

namespace cropsim::capi {void retire_context(std::unique_ptr<cs_context> ctx);}
