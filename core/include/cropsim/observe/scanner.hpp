// Observation layer: realistic virtual scanners over committed plant geometry (Track A, scanner realism).
// Every parameter of a scanner profile carries a provenance flag ([M] mapped from a paper with map id and page,
// [E] estimate, [D] design decision, [?] unknown). The legacy sim::scan stays the ideal first-hit reference.
#pragma once
#include <array>
#include <cstdint>
#include <filesystem>
#include <string>
#include <vector>

#include "cropsim/sim/simulation.hpp"

namespace cropsim::observe {
using Json = sim::Json;

struct ScanResult {
  std::vector<sim::Point> points;
  Json report;  // effective parameters, provenance, per-stage counts, registration residuals
};

// Names: tls_reference (ideal), tls_field_registered (3 TLS positions, noise, dropout, ICP),
// triangulation_pheno4d (close-range laser-line sweeps approximating the Pheno4D sensor).
std::vector<std::string> profile_names();
// Merges profile defaults with user keys (user keys win and are flagged [D] user-supplied).
Json resolve_scanner(const Json& scanner);
// Scans the mesh at `day` with the resolved scanner. Deterministic for fixed (mesh, scanner, seed).
ScanResult scan(const sim::Mesh& mesh, const Json& scanner, int day, uint64_t seed);

// SHA-256 (FIPS 180-4) for manifests.
std::array<uint8_t, 32> sha256(const void* data, size_t size);
std::string sha256_hex(const void* data, size_t size);
std::string sha256_file(const std::filesystem::path& path);
// Compact little-endian binary PLY: float32 x y z, float32 intensity, uint32 organ_id, uint16 organ_class,
// uint16 day. Z-up metres, local coordinates.
void write_ply_binary(const std::vector<sim::Point>& points, const std::filesystem::path& path,
                      const std::string& comment);
}  // namespace cropsim::observe
