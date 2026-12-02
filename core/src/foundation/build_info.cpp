#include "cropsim/foundation/build_info.hpp"

#include <nlohmann/json.hpp>

#include "cropsim/version.hpp"

#ifndef CROPSIM_BUILD_CONFIG
#define CROPSIM_BUILD_CONFIG "unknown"
#endif

namespace cropsim::foundation {

const std::string& abi_version_string() {
  static const std::string s =
      std::to_string(CROPSIM_ABI_VERSION_MAJOR) + "." + std::to_string(CROPSIM_ABI_VERSION_MINOR);
  return s;
}

const std::string& build_info_json() {
  static const std::string s = [] {
    nlohmann::json j;
    j["core_version"] = version::k_core_version;
    j["abi"] = abi_version_string();
    j["schemas"] = {{"crop_template", version::k_template_schema_version}};
    j["git_hash"] = version::k_git_hash;
    j["git_dirty"] = version::k_git_dirty;
    j["compiler"] = std::string(version::k_compiler_name) + " " + version::k_compiler_version;
    j["toolchain"] = version::k_toolchain_id;
    j["build_type"] = CROPSIM_BUILD_CONFIG;
    j["cxx_standard"] = static_cast<long>(__cplusplus);
    j["features"] = {{"embree", version::k_with_embree},
                     {"laszip", version::k_with_laszip},
                     {"tracy", version::k_with_tracy},
                     {"asan", version::k_asan}};
    return j.dump();
  }();
  return s;
}

}  // namespace cropsim::foundation
