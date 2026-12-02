/* cs_stub_api.h : copy of the frozen wave-1 C ABI subset (SOFTWARE_DESIGN.md section 5.3). Keep in sync with capi/. */
#ifndef CS_STUB_API_H
#define CS_STUB_API_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#if defined(_WIN32)
#  ifdef CS_BUILDING_DLL
#    define CS_API __declspec(dllexport)
#  else
#    define CS_API __declspec(dllimport)
#  endif
#  define CS_CALL __cdecl
#else
#  define CS_API
#  define CS_CALL
#endif

/* cs_base.h */
typedef int32_t cs_status;
#define CS_ABI_VERSION_MAJOR 0
#define CS_ABI_VERSION_MINOR 1
#define CS_OK 0
#define CS_E_INVALID_ARGUMENT 1
#define CS_E_INVALID_HANDLE 2
#define CS_E_OUT_OF_MEMORY 10
#define CS_E_BUFFER_TOO_SMALL 12
CS_API uint32_t    CS_CALL cs_abi_version(void);
CS_API const char* CS_CALL cs_build_info(void);                       /* static JSON, never freed */
CS_API cs_status   CS_CALL cs_last_error_message(char* buf, size_t cap, size_t* needed);

/* cs_context.h */
typedef struct cs_context cs_context;
typedef void (CS_CALL *cs_log_fn)(void* user, int32_t level, const char* logger, const char* message);
typedef struct cs_context_desc {
  uint32_t struct_size;
  uint32_t worker_threads;       /* 0 = default */
  const char* log_dir;           /* UTF-8, may be NULL */
  int32_t log_level;             /* 0 trace .. 5 critical */
  uint64_t memory_budget_bytes;  /* 0 = default */
} cs_context_desc;
CS_API cs_status CS_CALL cs_context_create(const cs_context_desc* desc, cs_context** out);
CS_API void      CS_CALL cs_context_destroy(cs_context* ctx);          /* joins all threads */
CS_API cs_status CS_CALL cs_set_log_callback(cs_context* ctx, cs_log_fn fn, void* user);

/* cs_debug.h */
typedef struct cs_buffer_view {
  uint32_t struct_size;
  uint32_t element_size;         /* bytes per element */
  uint64_t element_count;
  const void* data;              /* valid until cs_lease_release(lease) */
  uint64_t lease;
} cs_buffer_view;
typedef struct cs_point_xyzc { float x, y, z; uint32_t rgba; } cs_point_xyzc;     /* 16 bytes */
CS_API cs_status CS_CALL cs_debug_make_points(cs_context* ctx, uint64_t count, uint64_t seed,
                                              int32_t frame, cs_buffer_view* out);
CS_API cs_status CS_CALL cs_debug_log(cs_context* ctx, int32_t level, const char* message, int32_t from_worker_thread);
CS_API void      CS_CALL cs_lease_release(cs_context* ctx, uint64_t lease);

#ifdef __cplusplus
}
#endif
#endif
