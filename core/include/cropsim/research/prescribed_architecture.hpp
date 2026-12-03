#pragma once

#include <cstddef>
#include <string_view>

#include <nlohmann/json_fwd.hpp>

namespace cropsim::research::prescribed_architecture_v1 {

inline constexpr std::size_t max_input_bytes = 16'777'216;
inline constexpr std::size_t max_input_depth = 8;

// Checks the JSON text boundary, including token spelling and duplicate decoded keys.
[[nodiscard]] nlohmann::json parse_input(std::string_view text);

// Validates and replays an already parsed scenario without mutating it.
// Use parse_input before evaluate at a text ingress. A JSON value does not retain
// original token spelling, duplicate keys, or the input byte count.
[[nodiscard]] nlohmann::json evaluate(const nlohmann::json& scenario);

}  // namespace cropsim::research::prescribed_architecture_v1
