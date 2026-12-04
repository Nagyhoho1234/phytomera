// Process-scoped suppression of native error/crash dialogs (CLAUDE.md rule 8) for executables of the WOFOST module.
// Same policy as cropsim::foundation::suppress_error_dialogs; header-only so test and tool executables stay light.
// Diagnostics go to stderr; failure exit codes are preserved.
#pragma once

#if defined(_WIN32)
#include <windows.h>
#if defined(_MSC_VER)
#include <crtdbg.h>
#include <cstdio>
#include <cstdlib>
#endif
#endif

namespace cropsim::yield::wofost {

#if defined(_WIN32) && defined(_MSC_VER)
inline void invalid_parameter_to_stderr(const wchar_t* expr, const wchar_t* func, const wchar_t*, unsigned, uintptr_t) {
  std::fprintf(stderr, "fatal: invalid CRT parameter in %ls (%ls)\n", func ? func : L"?", expr ? expr : L"?");
  std::fflush(stderr);
  std::_Exit(70);
}
#endif

inline void suppress_error_dialogs() noexcept {
#if defined(_WIN32)
  SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX);
#if defined(_MSC_VER)
  _set_error_mode(_OUT_TO_STDERR);
  _set_abort_behavior(0, _WRITE_ABORT_MSG | _CALL_REPORTFAULT);
  _set_invalid_parameter_handler(invalid_parameter_to_stderr);
  _CrtSetReportMode(_CRT_WARN, _CRTDBG_MODE_FILE);
  _CrtSetReportFile(_CRT_WARN, _CRTDBG_FILE_STDERR);
  _CrtSetReportMode(_CRT_ERROR, _CRTDBG_MODE_FILE);
  _CrtSetReportFile(_CRT_ERROR, _CRTDBG_FILE_STDERR);
  _CrtSetReportMode(_CRT_ASSERT, _CRTDBG_MODE_FILE);
  _CrtSetReportFile(_CRT_ASSERT, _CRTDBG_FILE_STDERR);
#endif
#endif
}

}  // namespace cropsim::yield::wofost
