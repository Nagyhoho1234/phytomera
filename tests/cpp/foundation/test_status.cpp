#include <catch2/catch_test_macros.hpp>
#include <new>
#include <stdexcept>
#include <string>

#include "cropsim/foundation/build_info.hpp"
#include "cropsim/foundation/status.hpp"

using namespace cropsim::foundation;

TEST_CASE("error codes match the C ABI values", "[status]") {
  CHECK(static_cast<int>(ErrorCode::ok) == 0);
  CHECK(static_cast<int>(ErrorCode::invalid_argument) == 1);
  CHECK(static_cast<int>(ErrorCode::invalid_handle) == 2);
  CHECK(static_cast<int>(ErrorCode::validation) == 3);
  CHECK(static_cast<int>(ErrorCode::buffer_too_small) == 12);
  CHECK(static_cast<int>(ErrorCode::internal) == 99);
  CHECK(std::string(error_code_name(ErrorCode::io)) == "io");
}

TEST_CASE("Expected carries a value or an Error", "[status]") {
  Expected<int> ok = 5;
  REQUIRE(ok.has_value());
  CHECK(*ok == 5);

  Expected<int> bad = make_error(ErrorCode::not_found, "missing");
  REQUIRE_FALSE(bad.has_value());
  CHECK(bad.error().code == ErrorCode::not_found);
  CHECK(bad.error().message == "missing");

  Status s;
  CHECK(s.has_value());
}

TEST_CASE("exceptions map to errors", "[status]") {
  auto convert = [](auto thrower) {
    try {
      thrower();
    } catch (...) {
      return error_from_current_exception();
    }
    return Error{};
  };
  CHECK(convert([] { throw ErrorException(Error{ErrorCode::io, "disk", {}}); }).code == ErrorCode::io);
  CHECK(convert([] { throw std::bad_alloc(); }).code == ErrorCode::out_of_memory);
  const Error e = convert([] { throw std::runtime_error("boom"); });
  CHECK(e.code == ErrorCode::internal);
  CHECK(e.message == "boom");
  CHECK(convert([] { throw 42; }).code == ErrorCode::internal);
}

TEST_CASE("build info is JSON with the required keys", "[status]") {
  const std::string& j = build_info_json();
  CHECK(j.find("\"core_version\":\"0.1.0\"") != std::string::npos);
  CHECK(j.find("\"abi\":\"0.1\"") != std::string::npos);
  CHECK(abi_version_string() == "0.1");
}
