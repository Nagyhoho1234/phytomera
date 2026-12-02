#pragma once
// Error handling for the core (design 4.2). Recoverable failures return Expected<T>; ErrorCode maps 1:1
// to cs_status of the C ABI.
#include <cstdint>
#include <exception>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include <tl/expected.hpp>

namespace cropsim::foundation {

enum class ErrorCode : std::int32_t {
  ok = 0,
  invalid_argument = 1,
  invalid_handle = 2,
  validation = 3,
  io = 4,
  not_found = 5,
  out_of_range = 6,
  busy = 7,
  cancelled = 8,
  version_mismatch = 9,
  out_of_memory = 10,
  not_implemented = 11,
  buffer_too_small = 12,
  internal = 99,
};

enum class Severity : std::int32_t { info = 0, warning = 1, error = 2 };

struct Diagnostic {
  Severity severity = Severity::error;
  std::string path;     // JSON pointer or template path
  std::string key;      // message key (for localisation)
  std::string message;  // English message
  std::vector<std::string> args;
};

struct Error {
  ErrorCode code = ErrorCode::internal;
  std::string message;
  std::vector<Diagnostic> details;
};

template <class T>
using Expected = tl::expected<T, Error>;
using Status = Expected<void>;

const char* error_code_name(ErrorCode code) noexcept;

inline tl::unexpected<Error> make_error(ErrorCode code, std::string message) {
  return tl::unexpected<Error>(Error{code, std::move(message), {}});
}

// Exception carrying an Error; caught at the C ABI and CLI boundaries.
class ErrorException : public std::exception {
 public:
  explicit ErrorException(Error e);
  const char* what() const noexcept override { return what_.c_str(); }
  const Error& error() const noexcept { return error_; }

 private:
  Error error_;
  std::string what_;
};

// Converts the exception currently being handled (call from inside a catch block) into an Error.
Error error_from_current_exception() noexcept;

}  // namespace cropsim::foundation
