#include <array>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <string>
#include <string_view>

#include <CLI/CLI.hpp>
#include <nlohmann/json.hpp>

#include "cropsim/foundation/status.hpp"
#include "cropsim/research/a2_012_fruit_transport.hpp"

#include "command.hpp"

namespace cropsim::cli {
namespace {
namespace fruit = research::a2_012_fruit_transport_v1;

std::string input_path;
std::string output_path;

[[noreturn]] void io_error(std::string message) {
  throw foundation::ErrorException({foundation::ErrorCode::io, std::move(message), {}});
}

std::string read_input(const std::string& path) {
  const auto native_path = std::filesystem::path(std::u8string(path.begin(), path.end()));
  std::ifstream input(native_path, std::ios::binary);
  if (!input) io_error("cannot read " + path);
  // Read through the stream so an I/O failure cannot be confused with a short, valid document.
  std::string bytes;
  std::array<char, 8192> block{};
  while (input) {
    input.read(block.data(), static_cast<std::streamsize>(block.size()));
    bytes.append(block.data(), static_cast<std::size_t>(input.gcount()));
  }
  if (!input.eof() || input.bad()) io_error("cannot read " + path);
  return bytes;
}

// SHA-256 compression and padding as defined by FIPS 180-4. Kept local to this exact-byte ledger ID.
std::string sha256(std::string_view bytes) {
  constexpr std::array<std::uint32_t, 64> constants{
      0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
      0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
      0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
      0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
      0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
      0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
      0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
      0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
  };
  std::array<std::uint32_t, 8> hash{
      0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
  };
  const auto compress = [&](std::string_view block) {
    std::array<std::uint32_t, 64> w{};
    for (std::size_t i = 0; i < 16; ++i) {
      for (std::size_t j = 0; j < 4; ++j) w[i] = (w[i] << 8) | static_cast<unsigned char>(block[4 * i + j]);
    }
    for (std::size_t i = 16; i < w.size(); ++i) {
      const auto a = w[i - 15];
      const auto b = w[i - 2];
      const auto s0 = std::rotr(a, 7) ^ std::rotr(a, 18) ^ (a >> 3);
      const auto s1 = std::rotr(b, 17) ^ std::rotr(b, 19) ^ (b >> 10);
      w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    auto [a, b, c, d, e, f, g, h] = hash;
    for (std::size_t i = 0; i < w.size(); ++i) {
      const auto sum1 = std::rotr(e, 6) ^ std::rotr(e, 11) ^ std::rotr(e, 25);
      const auto choose = (e & f) ^ (~e & g);
      const auto t1 = h + sum1 + choose + constants[i] + w[i];
      const auto sum0 = std::rotr(a, 2) ^ std::rotr(a, 13) ^ std::rotr(a, 22);
      const auto majority = (a & b) ^ (a & c) ^ (b & c);
      const auto t2 = sum0 + majority;
      h = g;
      g = f;
      f = e;
      e = d + t1;
      d = c;
      c = b;
      b = a;
      a = t1 + t2;
    }
    const std::array words{a, b, c, d, e, f, g, h};
    for (std::size_t i = 0; i < hash.size(); ++i) hash[i] += words[i];
  };

  constexpr std::size_t block_size = 64;
  const std::uint64_t bit_count = static_cast<std::uint64_t>(bytes.size()) * 8;
  while (bytes.size() >= block_size) {
    compress(bytes.substr(0, block_size));
    bytes.remove_prefix(block_size);
  }
  std::string tail(bytes);
  tail.push_back(static_cast<char>(0x80));
  tail.resize(tail.size() <= 56 ? 56 : 120, '\0');
  for (int shift = 56; shift >= 0; shift -= 8) tail.push_back(static_cast<char>((bit_count >> shift) & 0xff));
  for (std::size_t i = 0; i < tail.size(); i += block_size)
    compress(std::string_view(tail).substr(i, block_size));

  constexpr std::string_view hex = "0123456789abcdef";
  std::string digest;
  digest.reserve(64);
  for (auto word : hash)
    for (int shift = 28; shift >= 0; shift -= 4) digest.push_back(hex[(word >> shift) & 0xf]);
  return digest;
}

void setup(CLI::App& app) {
  app.description("Conditional transport experiments");
  app.require_subcommand(1);
  auto* command =
      app.add_subcommand("fruit-transport", "Integrate prescribed single-fruit water and carbon exchange");
  command->add_option("--input", input_path, "UTF-8 JSON request file")->required();
  command->add_option("--output", output_path, "Atomic JSON ledger destination")->required();
}

int run(const GlobalOptions&) {
  try {
    const auto bytes = read_input(input_path);
    const auto request = fruit::parseRequest(bytes);
    const auto result = fruit::integrateConditionalFruit(request);
    const auto serialized = fruit::encodeResult(request, result, sha256(bytes)).dump();
    write_w4_bundle_atomically(output_path, serialized);
    return exit_code::ok;
  } catch (const std::invalid_argument& error) {
    std::fprintf(stderr, "error: fruit transport: %s\n", error.what());
    return exit_code::validation;
  } catch (const std::domain_error& error) {
    std::fprintf(stderr, "error: fruit transport: %s\n", error.what());
    return exit_code::runtime;
  } catch (const std::runtime_error& error) {
    std::fprintf(stderr, "error: fruit transport: %s\n", error.what());
    return exit_code::runtime;
  }
}

CROPSIM_CLI_COMMAND("research", setup, run);
} // namespace
} // namespace cropsim::cli
