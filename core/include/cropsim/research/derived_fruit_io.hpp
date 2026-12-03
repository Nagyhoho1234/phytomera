#pragma once

#include <filesystem>
#include <string>
#include <string_view>

#include "cropsim/research/derived_fruit.hpp"

namespace cropsim::research::derived_fruit {

// Parse canonical UTF-8 JSON and validate the entire typed request.
Request parse_request(std::string_view source);
Request load_request(const std::filesystem::path& path);

// Produce deterministic, finite UTF-8 JSON terminated by a newline.
std::string encode_result(const Result& result);
std::string encode_failure(const NumericalFailure& failure);

// Stage flushed bytes beside a new pathname, then publish atomically without
// replacing existing entries. Every output ancestor must be a physical directory.
void publish_result(const std::filesystem::path& path, std::string_view payload);

} // namespace cropsim::research::derived_fruit
