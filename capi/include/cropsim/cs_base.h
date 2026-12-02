/* cs_base.h : basic types, status codes, versioning. Pure C11. */
#ifndef CROPSIM_CS_BASE_H
#define CROPSIM_CS_BASE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#if defined(_WIN32)
#  if defined(CROPSIM_NATIVE_BUILD)
#    define CS_API __declspec(dllexport)
#  else
#    define CS_API __declspec(dllimport)
#  endif
#  define CS_CALL __cdecl
#else
#  define CS_API __attribute__((visibility("default")))
#  define CS_CALL
#endif

typedef int32_t cs_status;

#define CS_OK 0
#define CS_E_INVALID_ARGUMENT 1
#define CS_E_INVALID_HANDLE 2
#define CS_E_VALIDATION 3
#define CS_E_IO 4
#define CS_E_NOT_FOUND 5
#define CS_E_OUT_OF_RANGE 6
#define CS_E_BUSY 7
#define CS_E_CANCELLED 8
#define CS_E_VERSION_MISMATCH 9
#define CS_E_OUT_OF_MEMORY 10
#define CS_E_NOT_IMPLEMENTED 11
#define CS_E_BUFFER_TOO_SMALL 12
#define CS_E_INTERNAL 99

#define CS_ABI_VERSION_MAJOR 0
#define CS_ABI_VERSION_MINOR 1

/* Coordinate frames of buffers (design 3). */
#define CS_FRAME_CORE 0  /* right-handed, Z up, metres */
#define CS_FRAME_UNITY 1 /* left-handed, Y up: (x, y, z)_core -> (x, z, y) */

/** (major << 16) | minor. Thread safe. */
CS_API uint32_t CS_CALL cs_abi_version(void);

/** Static JSON string (core version, ABI version, schemas, git hash, compiler, build type, features).
 *  Never freed by the caller, valid for the life of the process. Thread safe. */
CS_API const char* CS_CALL cs_build_info(void);

/** Copies the calling thread's last error message (UTF-8, NUL terminated) into buf.
 *  *needed (if not NULL) receives the full length including the NUL. Returns CS_E_BUFFER_TOO_SMALL if
 *  cap is too small (buf then holds the truncated, NUL terminated text when cap > 0).
 *  Does not change the last error. Thread safe (thread-local state). */
CS_API cs_status CS_CALL cs_last_error_message(char* buf, size_t cap, size_t* needed);

#ifdef __cplusplus
}
#endif
#endif /* CROPSIM_CS_BASE_H */
