#include "cs_internal.hpp"

#include <mutex>
#include <unordered_map>

namespace cropsim::capi {
namespace {
thread_local std::string t_last_error;

std::mutex g_registry_mutex;
using Registry = std::unordered_map<cs_context*, std::unique_ptr<cs_context>>;
Registry& registry() {
  static Registry* r = new Registry(); // intentionally never destroyed (safe during DLL unload)
  return *r;
}
std::uint64_t g_generation = 0;
} // namespace

void set_last_error(const std::string& message) {
  t_last_error = message;
}
void clear_last_error() noexcept {
  t_last_error.clear();
}
const std::string& last_error() noexcept {
  return t_last_error;
}

cs_status fail(cs_status code, const std::string& message) {
  try {
    t_last_error = message;
  } catch (...) {
  }
  return code;
}

cs_status fail(const foundation::Error& error) {
  return fail(static_cast<cs_status>(error.code), error.message);
}

cs_context* register_context(std::unique_ptr<cs_context> ctx) {
  std::lock_guard<std::mutex> lock(g_registry_mutex);
  ctx->generation = ++g_generation;
  cs_context* raw = ctx.get();
  registry().emplace(raw, std::move(ctx));
  return raw;
}

cs_context* validate_context(cs_context* handle) noexcept {
  if (handle == nullptr) return nullptr;
  std::lock_guard<std::mutex> lock(g_registry_mutex);
  auto it = registry().find(handle);
  if (it == registry().end()) return nullptr;
  if (it->second->magic != cs_context::k_magic) return nullptr;
  return handle;
}

std::unique_ptr<cs_context> unregister_context(cs_context* handle) noexcept {
  std::lock_guard<std::mutex> lock(g_registry_mutex);
  auto it = registry().find(handle);
  if (it == registry().end()) return nullptr;
  std::unique_ptr<cs_context> ctx = std::move(it->second);
  registry().erase(it);
  ctx->magic = 0;
  return ctx;
}

void retire_context(std::unique_ptr<cs_context> ctx) {
  static std::vector<std::unique_ptr<cs_context>> retired;
  std::lock_guard lock(g_registry_mutex);
  retired.push_back(std::move(ctx));
}
} // namespace cropsim::capi
