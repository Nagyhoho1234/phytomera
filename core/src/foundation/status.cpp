#include "cropsim/foundation/status.hpp"

#include <new>
#include <stdexcept>
#include <nlohmann/json.hpp>

namespace cropsim::foundation {

const char* error_code_name(ErrorCode code) noexcept {
  switch (code) {
    case ErrorCode::ok: return "ok";
    case ErrorCode::invalid_argument: return "invalid_argument";
    case ErrorCode::invalid_handle: return "invalid_handle";
    case ErrorCode::validation: return "validation";
    case ErrorCode::io: return "io";
    case ErrorCode::not_found: return "not_found";
    case ErrorCode::out_of_range: return "out_of_range";
    case ErrorCode::busy: return "busy";
    case ErrorCode::cancelled: return "cancelled";
    case ErrorCode::version_mismatch: return "version_mismatch";
    case ErrorCode::out_of_memory: return "out_of_memory";
    case ErrorCode::not_implemented: return "not_implemented";
    case ErrorCode::buffer_too_small: return "buffer_too_small";
    case ErrorCode::internal: return "internal";
  }
  return "unknown";
}

ErrorException::ErrorException(Error e) : error_(std::move(e)), what_(error_.message) {}

Error error_from_current_exception() noexcept {
  try {
    throw;
  } catch (const ErrorException& e) {
    return e.error();
  } catch (const nlohmann::json::exception& e) {
    return Error{ErrorCode::validation,e.what(),{}};
  } catch (const std::invalid_argument& e) {
    return Error{ErrorCode::invalid_argument,e.what(),{}};
  } catch (const std::out_of_range& e) {
    return Error{ErrorCode::out_of_range,e.what(),{}};
  } catch (const std::bad_alloc&) {
    return Error{ErrorCode::out_of_memory, "out of memory", {}};
  } catch (const std::exception& e) {
    try {
      return Error{ErrorCode::internal, e.what(), {}};
    } catch (...) {
      return Error{ErrorCode::internal, "internal error", {}};
    }
  } catch (...) {
    return Error{ErrorCode::internal, "unknown exception", {}};
  }
}

}  // namespace cropsim::foundation

