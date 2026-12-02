#pragma once
#include <string>

namespace cropsim::foundation {

// Static JSON: core_version, abi, schema versions, git hash, compiler, build type, features.
// The returned reference is valid for the whole program run.
const std::string& build_info_json();

// "major.minor" of the C ABI as a string (for example "0.1").
const std::string& abi_version_string();

}  // namespace cropsim::foundation
