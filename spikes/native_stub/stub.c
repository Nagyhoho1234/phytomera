/* Spike S1 native stub: implements the wave-1 C ABI subset (design 5.3) with minimal logic. */
#define CS_BUILDING_DLL
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "cs_stub_api.h"

#ifndef STUB_TAG
#define STUB_TAG A
#endif
#define STR2(x) #x
#define STR(x) STR2(x)

#define CTX_MAGIC 0x43535458u
struct cs_context {
  uint32_t magic;
  cs_log_fn log_fn;
  void* log_user;
  volatile LONG live_threads;
  CRITICAL_SECTION lock;
};

static __declspec(thread) char g_last_error[256];
static void set_err(const char* m) { strncpy_s(g_last_error, sizeof g_last_error, m, _TRUNCATE); }
static struct cs_context* check(cs_context* c) {
  if (!c || c->magic != CTX_MAGIC) { set_err("invalid context handle"); return NULL; }
  return c;
}

CS_API uint32_t CS_CALL cs_abi_version(void) {
#ifdef STUB_FAKE_MINOR
  return (CS_ABI_VERSION_MAJOR << 16) | STUB_FAKE_MINOR;
#else
  return (CS_ABI_VERSION_MAJOR << 16) | CS_ABI_VERSION_MINOR;
#endif
}

CS_API const char* CS_CALL cs_build_info(void) {
  return "{\"core_version\":\"0.0.0-stub\",\"abi\":\"0.1\",\"build\":\"stub-" STR(STUB_TAG) "\",\"compiler\":\"msvc\",\"build_type\":\"Release\"}";
}

CS_API cs_status CS_CALL cs_last_error_message(char* buf, size_t cap, size_t* needed) {
  size_t n = strlen(g_last_error) + 1;
  if (needed) *needed = n;
  if (!buf || cap < n) return CS_E_BUFFER_TOO_SMALL;
  memcpy(buf, g_last_error, n);
  return CS_OK;
}

CS_API cs_status CS_CALL cs_context_create(const cs_context_desc* desc, cs_context** out) {
  (void)desc;
  if (!out) { set_err("out is null"); return CS_E_INVALID_ARGUMENT; }
  struct cs_context* c = (struct cs_context*)calloc(1, sizeof *c);
  if (!c) return CS_E_OUT_OF_MEMORY;
  c->magic = CTX_MAGIC;
  InitializeCriticalSection(&c->lock);
  *out = c;
  return CS_OK;
}

CS_API void CS_CALL cs_context_destroy(cs_context* ctx) {
  struct cs_context* c = check(ctx);
  if (!c) return;
  while (c->live_threads > 0) Sleep(1);   /* join worker threads */
  EnterCriticalSection(&c->lock);
  c->magic = 0;
  LeaveCriticalSection(&c->lock);
  DeleteCriticalSection(&c->lock);
  free(c);
}

CS_API cs_status CS_CALL cs_set_log_callback(cs_context* ctx, cs_log_fn fn, void* user) {
  struct cs_context* c = check(ctx);
  if (!c) return CS_E_INVALID_HANDLE;
  EnterCriticalSection(&c->lock);
  c->log_fn = fn; c->log_user = user;
  LeaveCriticalSection(&c->lock);
  return CS_OK;
}

static void emit(struct cs_context* c, int32_t level, const char* msg) {
  cs_log_fn fn; void* user;
  EnterCriticalSection(&c->lock);
  fn = c->log_fn; user = c->log_user;
  LeaveCriticalSection(&c->lock);
  if (fn) fn(user, level, "stub", msg);
}

typedef struct { struct cs_context* c; int32_t level; char* msg; } log_job;
static DWORD WINAPI log_thread(LPVOID p) {
  log_job* j = (log_job*)p;
  emit(j->c, j->level, j->msg);
  InterlockedDecrement(&j->c->live_threads);
  free(j->msg); free(j);
  return 0;
}

CS_API cs_status CS_CALL cs_debug_log(cs_context* ctx, int32_t level, const char* message, int32_t from_worker_thread) {
  struct cs_context* c = check(ctx);
  if (!c) return CS_E_INVALID_HANDLE;
  if (!message) { set_err("message is null"); return CS_E_INVALID_ARGUMENT; }
  if (!from_worker_thread) { emit(c, level, message); return CS_OK; }
  log_job* j = (log_job*)malloc(sizeof *j);
  if (!j) return CS_E_OUT_OF_MEMORY;
  j->c = c; j->level = level; j->msg = _strdup(message);
  InterlockedIncrement(&c->live_threads);
  HANDLE h = CreateThread(NULL, 0, log_thread, j, 0, NULL);
  if (!h) { InterlockedDecrement(&c->live_threads); free(j->msg); free(j); return 99; }
  CloseHandle(h);
  return CS_OK;
}

static uint64_t splitmix(uint64_t* s) {
  uint64_t z = (*s += 0x9E3779B97F4A7C15ull);
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
  z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
  return z ^ (z >> 31);
}

CS_API cs_status CS_CALL cs_debug_make_points(cs_context* ctx, uint64_t count, uint64_t seed,
                                              int32_t frame, cs_buffer_view* out) {
  struct cs_context* c = check(ctx);
  if (!c) return CS_E_INVALID_HANDLE;
  if (!out || count == 0 || count > (1ull << 31)) { set_err("bad arguments"); return CS_E_INVALID_ARGUMENT; }
  cs_point_xyzc* p = (cs_point_xyzc*)malloc((size_t)count * sizeof *p);
  if (!p) { set_err("out of memory"); return CS_E_OUT_OF_MEMORY; }
  uint64_t s = seed;
  const float k = (frame == 0) ? 1.0f : 1.0f; /* frame conversion not needed for the stub */
  for (uint64_t i = 0; i < count; ++i) {
    double u = (double)(splitmix(&s) >> 11) * (1.0 / 9007199254740992.0);
    double v = (double)(splitmix(&s) >> 11) * (1.0 / 9007199254740992.0);
    double z = 2.0 * u - 1.0, ph = 6.283185307179586 * v, r = sqrt(1.0 - z * z);
    p[i].x = (float)(r * cos(ph)) * k; p[i].y = (float)z * k; p[i].z = (float)(r * sin(ph)) * k;
    uint32_t g = (uint32_t)(128 + 127 * z);
    p[i].rgba = 0xFF000000u | (g << 16) | (255u - g) << 8 | 0x40u;
  }
  out->struct_size = (uint32_t)sizeof *out;
  out->element_size = (uint32_t)sizeof *p;
  out->element_count = count;
  out->data = p;
  out->lease = (uint64_t)(uintptr_t)p;
  return CS_OK;
}

CS_API void CS_CALL cs_lease_release(cs_context* ctx, uint64_t lease) {
  (void)ctx;
  free((void*)(uintptr_t)lease);
}

