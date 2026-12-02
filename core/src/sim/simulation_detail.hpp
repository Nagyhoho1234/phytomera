#pragma once

#include "cropsim/foundation/status.hpp"
#include "cropsim/sim/simulation.hpp"

namespace cropsim::sim::detail {
inline constexpr double pi = 3.14159265358979323846;

[[noreturn]] inline void invalid(const std::string& text) {
  throw foundation::ErrorException({foundation::ErrorCode::validation, text, {}});
}

inline double number(const Json& j, const std::string& key, double fallback) {
  if (!j.contains(key)) return fallback;
  auto v = j[key];
  if (v.is_object()) v = v.value("v", Json());
  return v.is_number() ? v.get<double>() : fallback;
}

inline std::string text(const Json& j, const std::string& key, std::string fallback) {
  if (!j.contains(key)) return fallback;
  auto v = j[key];
  if (v.is_object()) v = v.value("v", Json());
  return v.is_string() ? v.get<std::string>() : fallback;
}

uint32_t append_organ(Day& day, std::string type, uint32_t parent, Vec start, Vec end, double radius,
                      double width = 0);
} // namespace cropsim::sim::detail
