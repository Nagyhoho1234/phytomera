/* cs_context.h : context lifetime and logging. */
#ifndef CROPSIM_CS_CONTEXT_H
#define CROPSIM_CS_CONTEXT_H

#include "cs_base.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct cs_context cs_context;

/** level: 0 trace, 1 debug, 2 info, 3 warn, 4 error, 5 critical. May be called from any thread,
 *  including pool threads. Must not call back into the core. */
typedef void(CS_CALL* cs_log_fn)(void* user, int32_t level, const char* logger, const char* message);

typedef struct cs_context_desc {
  uint32_t struct_size;
  uint32_t worker_threads;      /* 0 = default */
  const char* log_dir;          /* UTF-8, may be NULL */
  int32_t log_level;            /* 0 trace .. 5 critical */
  uint64_t memory_budget_bytes; /* 0 = default */
} cs_context_desc;

/** desc may be NULL (defaults). Thread safe. */
CS_API cs_status CS_CALL cs_context_create(const cs_context_desc* desc, cs_context** out);

/** Joins all threads before returning. NULL, stale and foreign handles are ignored. Leases still held by
 *  the host stay valid in memory until released (the free is deferred), but cs_lease_release needs the
 *  context, so release leases before destroying it. Must not race with other calls on the same context. */
CS_API void CS_CALL cs_context_destroy(cs_context* ctx);

/** fn == NULL clears the callback. When this returns, the previous callback is no longer running. */
CS_API cs_status CS_CALL cs_set_log_callback(cs_context* ctx, cs_log_fn fn, void* user);

#ifdef __cplusplus
}
#endif
#endif /* CROPSIM_CS_CONTEXT_H */
