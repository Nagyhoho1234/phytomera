// C ABI conformance tests (design 10.1): the DLL is loaded dynamically with LoadLibraryW, never linked.
#include <windows.h>

#include <atomic>
#include <catch2/catch_test_macros.hpp>
#include <chrono>
#include <cmath>
#include <cstring>
#include <nlohmann/json.hpp>
#include <string>
#include <thread>

#include "cropsim/cropsim.h"

namespace {

struct Api {
  HMODULE module = nullptr;
  decltype(&cs_abi_version) abi_version = nullptr;
  decltype(&cs_build_info) build_info = nullptr;
  decltype(&cs_last_error_message) last_error_message = nullptr;
  decltype(&cs_context_create) context_create = nullptr;
  decltype(&cs_context_destroy) context_destroy = nullptr;
  decltype(&cs_set_log_callback) set_log_callback = nullptr;
  decltype(&cs_debug_make_points) debug_make_points = nullptr;
  decltype(&cs_debug_log) debug_log = nullptr;
  decltype(&cs_lease_release) lease_release = nullptr;
};

std::wstring dll_path() {
  wchar_t env[MAX_PATH * 2] = {};
  if (GetEnvironmentVariableW(L"CROPSIM_NATIVE_DLL", env, MAX_PATH * 2) > 0) return env;
  wchar_t exe[MAX_PATH * 2] = {};
  GetModuleFileNameW(nullptr, exe, MAX_PATH * 2);
  std::wstring p(exe);
  p.erase(p.find_last_of(L"\\/") + 1);
  return p + L"cropsim_native.dll";
}

template <class F>
void bind(HMODULE m, F& f, const char* name) {
  f = reinterpret_cast<F>(GetProcAddress(m, name));
  REQUIRE(f != nullptr);
}

const Api& api() {
  static Api a = [] {
    Api r;
    r.module = LoadLibraryW(dll_path().c_str());
    INFO("loading " << "dll" << " error " << GetLastError());
    REQUIRE(r.module != nullptr);
    bind(r.module, r.abi_version, "cs_abi_version");
    bind(r.module, r.build_info, "cs_build_info");
    bind(r.module, r.last_error_message, "cs_last_error_message");
    bind(r.module, r.context_create, "cs_context_create");
    bind(r.module, r.context_destroy, "cs_context_destroy");
    bind(r.module, r.set_log_callback, "cs_set_log_callback");
    bind(r.module, r.debug_make_points, "cs_debug_make_points");
    bind(r.module, r.debug_log, "cs_debug_log");
    bind(r.module, r.lease_release, "cs_lease_release");
    return r;
  }();
  return a;
}

struct Ctx {
  cs_context* ptr = nullptr;
  explicit Ctx(uint32_t threads = 2, int32_t level = 2) {
    cs_context_desc d{};
    d.struct_size = sizeof(d);
    d.worker_threads = threads;
    d.log_level = level;
    REQUIRE(api().context_create(&d, &ptr) == CS_OK);
    REQUIRE(ptr != nullptr);
  }
  ~Ctx() { api().context_destroy(ptr); }
  Ctx(const Ctx&) = delete;
  Ctx& operator=(const Ctx&) = delete;
};

std::string last_error() {
  size_t needed = 0;
  api().last_error_message(nullptr, 0, &needed);
  std::string s(needed, '\0');
  api().last_error_message(s.data(), s.size(), &needed);
  s.resize(needed > 0 ? needed - 1 : 0);
  return s;
}

}  // namespace

TEST_CASE("abi version and build info", "[capi]") {
  CHECK(api().abi_version() == ((0u << 16) | 1u));
  CHECK(api().abi_version() == ((uint32_t(CS_ABI_VERSION_MAJOR) << 16) | uint32_t(CS_ABI_VERSION_MINOR)));
  const char* info = api().build_info();
  REQUIRE(info != nullptr);
  const auto j = nlohmann::json::parse(info, nullptr, false);
  REQUIRE_FALSE(j.is_discarded());
  CHECK(j["core_version"] == "0.1.0");
  CHECK(j["abi"] == "0.1");
  CHECK(j.contains("git_hash"));
  CHECK(j.contains("compiler"));
  CHECK(api().build_info() == info);  // static string, same pointer
}

TEST_CASE("1000 create/destroy cycles", "[capi]") {
  for (int i = 0; i < 1000; ++i) {
    cs_context* c = nullptr;
    cs_context_desc d{};
    d.struct_size = sizeof(d);
    d.worker_threads = 2;
    d.log_level = 3;
    REQUIRE(api().context_create(&d, &c) == CS_OK);
    REQUIRE(c != nullptr);
    api().context_destroy(c);
  }
}

TEST_CASE("context_create accepts a NULL descriptor and rejects bad arguments", "[capi]") {
  cs_context* c = nullptr;
  REQUIRE(api().context_create(nullptr, &c) == CS_OK);
  api().context_destroy(c);
  CHECK(api().context_create(nullptr, nullptr) == CS_E_INVALID_ARGUMENT);
  cs_context_desc d{};
  d.struct_size = sizeof(d);
  d.log_level = 9;
  CHECK(api().context_create(&d, &c) == CS_E_INVALID_ARGUMENT);
  CHECK(c == nullptr);
  CHECK_FALSE(last_error().empty());
}

TEST_CASE("make_points: 1 M points with lease release", "[capi]") {
  Ctx ctx(4);
  cs_buffer_view v{};
  v.struct_size = sizeof(v);
  REQUIRE(api().debug_make_points(ctx.ptr, 1'000'000, 42, CS_FRAME_CORE, &v) == CS_OK);
  CHECK(v.element_count == 1'000'000);
  CHECK(v.element_size == sizeof(cs_point_xyzc));
  CHECK(v.struct_size == sizeof(cs_buffer_view));
  REQUIRE(v.data != nullptr);
  CHECK(v.lease != 0);
  const auto* p = static_cast<const cs_point_xyzc*>(v.data);
  float max_z = 0;
  for (uint64_t i = 0; i < v.element_count; ++i) {
    REQUIRE(std::isfinite(p[i].x));
    REQUIRE(std::isfinite(p[i].y));
    REQUIRE(std::isfinite(p[i].z));
    REQUIRE((p[i].rgba >> 24) == 255u);
    max_z = std::fmax(max_z, p[i].z);
  }
  CHECK(max_z > 0.5f);
  api().lease_release(ctx.ptr, v.lease);
  api().lease_release(ctx.ptr, v.lease);  // double release is harmless
  api().lease_release(ctx.ptr, 987654321);
}

TEST_CASE("make_points is independent of the thread count and frame swaps y/z", "[capi]") {
  Ctx a(1), b(23);
  cs_buffer_view va{}, vb{}, vu{};
  va.struct_size = vb.struct_size = vu.struct_size = sizeof(cs_buffer_view);
  REQUIRE(api().debug_make_points(a.ptr, 200'000, 5, CS_FRAME_CORE, &va) == CS_OK);
  REQUIRE(api().debug_make_points(b.ptr, 200'000, 5, CS_FRAME_CORE, &vb) == CS_OK);
  REQUIRE(api().debug_make_points(b.ptr, 200'000, 5, CS_FRAME_UNITY, &vu) == CS_OK);
  CHECK(std::memcmp(va.data, vb.data, 200'000 * sizeof(cs_point_xyzc)) == 0);
  const auto* c = static_cast<const cs_point_xyzc*>(vb.data);
  const auto* u = static_cast<const cs_point_xyzc*>(vu.data);
  for (int i = 0; i < 1000; ++i) {
    REQUIRE(c[i].y == u[i].z);
    REQUIRE(c[i].z == u[i].y);
  }
  api().lease_release(a.ptr, va.lease);
  api().lease_release(b.ptr, vb.lease);
  api().lease_release(b.ptr, vu.lease);
}

TEST_CASE("make_points argument checks", "[capi]") {
  Ctx ctx;
  cs_buffer_view v{};
  v.struct_size = sizeof(v);
  CHECK(api().debug_make_points(ctx.ptr, 10, 1, 7, &v) == CS_E_INVALID_ARGUMENT);
  CHECK(api().debug_make_points(ctx.ptr, 10, 1, 0, nullptr) == CS_E_INVALID_ARGUMENT);
  cs_buffer_view small{};
  small.struct_size = 8;
  CHECK(api().debug_make_points(ctx.ptr, 10, 1, 0, &small) == CS_E_INVALID_ARGUMENT);
  CHECK(api().debug_make_points(ctx.ptr, ~0ull, 1, 0, &v) == CS_E_OUT_OF_RANGE);
  REQUIRE(api().debug_make_points(ctx.ptr, 0, 1, 0, &v) == CS_OK);
  CHECK(v.element_count == 0);
  CHECK(v.lease == 0);
}

TEST_CASE("log callback arrives from a worker thread", "[capi]") {
  struct State {
    std::atomic<int> count{0};
    std::atomic<int> level{-1};
    std::atomic<bool> other_thread{false};
    std::thread::id main_id = std::this_thread::get_id();
    char text[64] = {};
  } state;
  Ctx ctx(2, 0);
  auto cb = [](void* user, int32_t level, const char* logger, const char* message) {
    auto* s = static_cast<State*>(user);
    if (std::string(logger) != "debug") return;
    s->level = level;
    s->other_thread = std::this_thread::get_id() != s->main_id;
    std::strncpy(s->text, message, sizeof(s->text) - 1);
    s->count.fetch_add(1);
  };
  REQUIRE(api().set_log_callback(ctx.ptr, cb, &state) == CS_OK);
  REQUIRE(api().debug_log(ctx.ptr, 3, "from the pool", 1) == CS_OK);
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(10);
  while (state.count.load() == 0 && std::chrono::steady_clock::now() < deadline) {
    std::this_thread::sleep_for(std::chrono::milliseconds(5));
  }
  REQUIRE(state.count.load() == 1);
  CHECK(state.level.load() == 3);
  CHECK(state.other_thread.load());
  CHECK(std::string(state.text) == "from the pool");

  // Synchronous variant runs on the calling thread.
  REQUIRE(api().debug_log(ctx.ptr, 4, "sync", 0) == CS_OK);
  CHECK(state.count.load() == 2);
  CHECK_FALSE(state.other_thread.load());

  // Clearing the callback stops delivery.
  REQUIRE(api().set_log_callback(ctx.ptr, nullptr, nullptr) == CS_OK);
  REQUIRE(api().debug_log(ctx.ptr, 4, "ignored", 0) == CS_OK);
  CHECK(state.count.load() == 2);
}

TEST_CASE("debug_log argument checks", "[capi]") {
  Ctx ctx;
  CHECK(api().debug_log(ctx.ptr, 2, nullptr, 0) == CS_E_INVALID_ARGUMENT);
  CHECK(api().debug_log(ctx.ptr, 6, "x", 0) == CS_E_INVALID_ARGUMENT);
  CHECK(api().debug_log(ctx.ptr, -1, "x", 0) == CS_E_INVALID_ARGUMENT);
}

TEST_CASE("null, foreign and stale handles return error codes", "[capi]") {
  cs_buffer_view v{};
  v.struct_size = sizeof(v);
  CHECK(api().debug_make_points(nullptr, 10, 1, 0, &v) == CS_E_INVALID_HANDLE);
  CHECK(api().debug_log(nullptr, 2, "x", 0) == CS_E_INVALID_HANDLE);
  CHECK(api().set_log_callback(nullptr, nullptr, nullptr) == CS_E_INVALID_HANDLE);
  api().context_destroy(nullptr);
  api().lease_release(nullptr, 1);

  alignas(16) unsigned char foreign[256];
  std::memset(foreign, 0x5a, sizeof(foreign));
  auto* fake = reinterpret_cast<cs_context*>(foreign);
  CHECK(api().debug_make_points(fake, 10, 1, 0, &v) == CS_E_INVALID_HANDLE);
  CHECK(api().debug_log(fake, 2, "x", 0) == CS_E_INVALID_HANDLE);
  CHECK(api().set_log_callback(fake, nullptr, nullptr) == CS_E_INVALID_HANDLE);
  api().context_destroy(fake);
  api().lease_release(fake, 1);
  CHECK(last_error().find("handle") != std::string::npos);

  cs_context* c = nullptr;
  REQUIRE(api().context_create(nullptr, &c) == CS_OK);
  api().context_destroy(c);
  api().context_destroy(c);  // double destroy is ignored
  CHECK(api().debug_log(c, 2, "x", 0) == CS_E_INVALID_HANDLE);
  CHECK(api().debug_make_points(c, 10, 1, 0, &v) == CS_E_INVALID_HANDLE);
}

TEST_CASE("last error message buffer protocol", "[capi]") {
  cs_buffer_view v{};
  v.struct_size = sizeof(v);
  REQUIRE(api().debug_make_points(nullptr, 1, 1, 0, &v) == CS_E_INVALID_HANDLE);

  size_t needed = 0;
  CHECK(api().last_error_message(nullptr, 0, &needed) == CS_E_BUFFER_TOO_SMALL);
  REQUIRE(needed > 1);
  const std::string full = last_error();
  CHECK(full.size() + 1 == needed);

  char small[4] = {'x', 'x', 'x', 'x'};
  size_t n2 = 0;
  CHECK(api().last_error_message(small, sizeof(small), &n2) == CS_E_BUFFER_TOO_SMALL);
  CHECK(n2 == needed);
  CHECK(small[3] == '\0');
  CHECK(std::string(small) == full.substr(0, 3));

  std::string exact(needed, 'x');
  CHECK(api().last_error_message(exact.data(), exact.size(), &n2) == CS_OK);
  CHECK(std::string(exact.c_str()) == full);

  // needed may be NULL.
  CHECK(api().last_error_message(exact.data(), exact.size(), nullptr) == CS_OK);

  // A successful call clears the error.
  Ctx ctx;
  REQUIRE(api().debug_log(ctx.ptr, 2, "ok", 0) == CS_OK);
  CHECK(last_error().empty());
}

TEST_CASE("last error is thread local", "[capi]") {
  cs_buffer_view v{};
  v.struct_size = sizeof(v);
  REQUIRE(api().debug_make_points(nullptr, 1, 1, 0, &v) == CS_E_INVALID_HANDLE);
  REQUIRE_FALSE(last_error().empty());
  std::string other;
  std::thread t([&] { other = last_error(); });
  t.join();
  CHECK(other.empty());
  CHECK_FALSE(last_error().empty());
}

TEST_CASE("log_dir creates a log file", "[capi]") {
  wchar_t tmp[MAX_PATH] = {};
  GetTempPathW(MAX_PATH, tmp);
  const std::wstring dir = std::wstring(tmp) + L"cropsim_abi_test_" + std::to_wstring(GetCurrentProcessId());
  std::string dir_utf8;
  for (wchar_t ch : dir) dir_utf8.push_back(static_cast<char>(ch));  // temp path is ASCII
  cs_context_desc d{};
  d.struct_size = sizeof(d);
  d.worker_threads = 1;
  d.log_dir = dir_utf8.c_str();
  d.log_level = 2;
  cs_context* c = nullptr;
  REQUIRE(api().context_create(&d, &c) == CS_OK);
  REQUIRE(api().debug_log(c, 2, "to file", 0) == CS_OK);
  api().context_destroy(c);
  CHECK(GetFileAttributesW((dir + L"\\cropsim_core.log").c_str()) != INVALID_FILE_ATTRIBUTES);
  DeleteFileW((dir + L"\\cropsim_core.log").c_str());
  RemoveDirectoryW(dir.c_str());
}
