#include <cstring>

#include "cropsim/foundation/build_info.hpp"
#include "cs_internal.hpp"

extern "C" {

CS_API uint32_t CS_CALL cs_abi_version(void) {
  return (static_cast<uint32_t>(CS_ABI_VERSION_MAJOR) << 16) | static_cast<uint32_t>(CS_ABI_VERSION_MINOR);
}

CS_API const char* CS_CALL cs_build_info(void) {
  try {
    return cropsim::foundation::build_info_json().c_str();
  } catch (...) {
    return "{}";
  }
}

CS_API cs_status CS_CALL cs_last_error_message(char* buf, size_t cap, size_t* needed) {
  try {
    const std::string& msg = cropsim::capi::last_error();
    const size_t need = msg.size() + 1;
    if (needed != nullptr) *needed = need;
    if (buf == nullptr || cap < need) {
      if (buf != nullptr && cap > 0) {
        const size_t n = cap - 1;
        std::memcpy(buf, msg.data(), n);
        buf[n] = '\0';
      }
      return CS_E_BUFFER_TOO_SMALL;
    }
    std::memcpy(buf, msg.c_str(), need);
    return CS_OK;
  } catch (...) {
    return CS_E_INTERNAL;
  }
}

}  // extern "C"
