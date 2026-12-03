#include "cropsim/research/prescribed_architecture.hpp"

#include <set>
#include <stdexcept>
#include <string>
#include <vector>

#include <nlohmann/json.hpp>

namespace cropsim::research::prescribed_architecture_v1 {
namespace {

using Json = nlohmann::json;

[[noreturn]] void reject(const std::string& message) {
  throw std::invalid_argument("parse: " + message);
}

bool digit(char token) {
  return token >= '0' && token <= '9';
}

std::size_t check_integer(std::string_view text, std::size_t start) {
  constexpr unsigned max_order = 32'767;
  unsigned value = 0;
  std::size_t end = start;
  while (end < text.size() && digit(text[end])) {
    const auto next = static_cast<unsigned>(text[end] - '0');
    if (value > (max_order - next) / 10) reject("integer token exceeds 32767");
    value = value * 10 + next;
    ++end;
  }
  if ((end - start > 1 && text[start] == '0') ||
      (end < text.size() && (text[end] == '.' || text[end] == 'e' || text[end] == 'E')))
    reject("expected unsigned integer token");
  return end;
}

void check_lexical_limits(std::string_view text) {
  if (text.size() > max_input_bytes) reject("input exceeds 16777216 bytes");
  if (text.starts_with("\xef\xbb\xbf") || text.find('\0') != std::string_view::npos)
    reject("UTF-8 BOM and raw NUL are prohibited");

  std::size_t depth = 0;
  bool in_string = false;
  bool escaped = false;
  for (std::size_t i = 0; i < text.size(); ++i) {
    const char token = text[i];
    if (in_string) {
      if (escaped) {
        escaped = false;
      } else if (token == '\\') {
        escaped = true;
      } else if (token == '"') {
        in_string = false;
      }
    } else if (token == '"') {
      in_string = true;
    } else if (token == '{' || token == '[') {
      if (++depth > max_input_depth) reject("container depth exceeds eight");
    } else if (token == '}' || token == ']') {
      if (depth == 0) reject("unexpected closing delimiter");
      --depth;
    } else if (token == '-') {
      reject("expected unsigned integer token");
    } else if (digit(token)) {
      i = check_integer(text, i) - 1;
    }
  }
}

} // namespace

nlohmann::json parse_input(std::string_view text) {
  check_lexical_limits(text);

  std::vector<std::set<std::string>> keys;
  const auto unique_keys = [&](int, Json::parse_event_t event, Json& value) {
    switch (event) {
    case Json::parse_event_t::object_start:
      keys.emplace_back();
      break;
    case Json::parse_event_t::object_end:
      keys.pop_back();
      break;
    case Json::parse_event_t::key: {
      const auto& key = value.get_ref<const std::string&>();
      if (!keys.back().insert(key).second)
        reject("duplicate object key " +
               Json(key.substr(0, 80)).dump(-1, ' ', false, Json::error_handler_t::replace));
      break;
    }
    default:
      break;
    }
    return true;
  };

  // The strict lexer verifies raw UTF-8 and escaped Unicode scalar values.
  Json document;
  try {
    document = Json::parse(text.begin(), text.end(), unique_keys);
  } catch (const Json::parse_error& error) {
    // Parser diagnostics may contain the invalid bytes that caused the failure.
    const auto detail = std::string_view(error.what()).substr(0, 512);
    reject("invalid UTF-8 JSON near byte " + std::to_string(error.byte) + ": " +
           Json(detail).dump(-1, ' ', true, Json::error_handler_t::replace));
  }
  if (!document.is_object()) throw std::invalid_argument("envelope: root must be an object");
  return document;
}

} // namespace cropsim::research::prescribed_architecture_v1
