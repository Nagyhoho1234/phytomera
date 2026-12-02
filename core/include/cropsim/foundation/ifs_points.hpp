#pragma once
// 3D Barnsley-fern-style IFS point generator (debug / spike support behind cs_debug_make_points).
#include <cstdint>
#include <vector>

#include "cropsim/foundation/thread_pool.hpp"

namespace cropsim::foundation {

enum class Frame : std::int32_t { core = 0, unity = 1 };

// Same layout as cs_point_xyzc (16 bytes).
struct IfsPoint {
  float x, y, z;
  std::uint32_t rgba;  // bytes R, G, B, A in memory order (little endian: R in the low byte)
};
static_assert(sizeof(IfsPoint) == 16);

// Generates `count` points in metres (about 1 m tall, z up in the core frame; (x, z, y) in the Unity
// frame). The point set depends only on (count, seed), never on the thread count: points are produced
// in fixed chunks of 65536, each with its own stream derived from (seed, chunk index).
// pool may be nullptr (serial).
std::vector<IfsPoint> make_ifs_points(std::uint64_t count, std::uint64_t seed, Frame frame,
                                      ThreadPool* pool);

}  // namespace cropsim::foundation
