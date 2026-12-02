/* cs_debug.h : spike support, kept as a permanent test hook. */
#ifndef CROPSIM_CS_DEBUG_H
#define CROPSIM_CS_DEBUG_H

#include "cs_base.h"
#include "cs_context.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct cs_buffer_view {
  uint32_t struct_size;
  uint32_t element_size; /* bytes per element */
  uint64_t element_count;
  const void* data;      /* valid until cs_lease_release(lease) */
  uint64_t lease;
} cs_buffer_view;

typedef struct cs_point_xyzc {
  float x, y, z;
  uint32_t rgba;
} cs_point_xyzc; /* 16 bytes */

/** Points on a fractal fern-like IFS. out->struct_size must be set by the caller (sizeof(cs_buffer_view)).
 *  The result depends only on (count, seed, frame), never on the thread count. Thread safe. */
CS_API cs_status CS_CALL cs_debug_make_points(cs_context* ctx, uint64_t count, uint64_t seed, int32_t frame,
                                              cs_buffer_view* out);

/** Raises the log callback (level, logger "debug"). With from_worker_thread != 0 the message is logged
 *  asynchronously from a pool thread. Thread safe. */
CS_API cs_status CS_CALL cs_debug_log(cs_context* ctx, int32_t level, const char* message,
                                      int32_t from_worker_thread);

/** Releases a lease. Unknown ids and invalid contexts are ignored. Thread safe. */
CS_API void CS_CALL cs_lease_release(cs_context* ctx, uint64_t lease);

#ifdef __cplusplus
}
#endif
#endif /* CROPSIM_CS_DEBUG_H */
