#include "cropsim/foundation/ifs_points.hpp"

#include <algorithm>
#include <cmath>

namespace cropsim::foundation {
namespace {

constexpr std::size_t k_chunk = 65536;
constexpr int k_burn_in = 24;
constexpr double k_scale = 0.1;  // fern coordinates (about 10 units tall) to metres

// splitmix64: tiny, deterministic, good enough for a debug point generator. (The production RNG,
// Philox with keyed streams, is added by WP-07.)
struct SplitMix64 {
  std::uint64_t s;
  std::uint64_t next() {
    std::uint64_t z = (s += 0x9E3779B97F4A7C15ull);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return z ^ (z >> 31);
  }
  double uniform() { return static_cast<double>(next() >> 11) * (1.0 / 9007199254740992.0); }
};

struct Affine {
  double m[3][3];
  double t[3];
  double p;  // cumulative probability
};

// Four contractive affine maps in the style of Barnsley's fern, extended to 3D (stem, main frond,
// left leaflet, right leaflet).
constexpr Affine k_maps[4] = {
    {{{0.05, 0.0, 0.0}, {0.0, 0.16, 0.0}, {0.0, 0.0, 0.05}}, {0.0, 0.0, 0.0}, 0.01},
    {{{0.85, 0.04, 0.0}, {-0.04, 0.85, 0.04}, {0.0, -0.04, 0.85}}, {0.0, 1.6, 0.0}, 0.86},
    {{{0.2, -0.26, 0.0}, {0.23, 0.22, -0.1}, {0.0, 0.1, 0.2}}, {0.0, 1.6, 0.0}, 0.93},
    {{{-0.15, 0.28, 0.0}, {0.26, 0.24, 0.1}, {0.0, -0.1, 0.2}}, {0.0, 0.44, 0.0}, 1.0},
};

std::uint32_t pack_rgba(double height01, double x01) {
  const double h = std::clamp(height01, 0.0, 1.0);
  const double r = 40.0 + 80.0 * h * x01;
  const double g = 90.0 + 150.0 * h;
  const double b = 30.0 + 40.0 * (1.0 - h);
  auto u8 = [](double v) { return static_cast<std::uint32_t>(std::clamp(v, 0.0, 255.0)); };
  return u8(r) | (u8(g) << 8) | (u8(b) << 16) | (255u << 24);
}

void fill_chunk(IfsPoint* out, std::size_t n, std::uint64_t seed, std::uint64_t chunk_index, Frame frame) {
  SplitMix64 rng{seed ^ (0xD1B54A32D192ED03ull * (chunk_index + 1))};
  rng.next();
  double p[3] = {rng.uniform() - 0.5, rng.uniform() * 5.0, rng.uniform() - 0.5};
  auto step = [&] {
    const double u = rng.uniform();
    const Affine* a = &k_maps[3];
    for (const Affine& c : k_maps) {
      if (u < c.p) {
        a = &c;
        break;
      }
    }
    double q[3];
    for (int i = 0; i < 3; ++i) q[i] = a->m[i][0] * p[0] + a->m[i][1] * p[1] + a->m[i][2] * p[2] + a->t[i];
    p[0] = q[0];
    p[1] = q[1];
    p[2] = q[2];
  };
  for (int i = 0; i < k_burn_in; ++i) step();
  for (std::size_t i = 0; i < n; ++i) {
    step();
    // fern (x, y, z) -> core frame: x right, y_fern is up (core Z), z_fern is core Y.
    const double cx = p[0] * k_scale;
    const double cy = p[2] * k_scale;
    const double cz = p[1] * k_scale;
    IfsPoint& o = out[i];
    if (frame == Frame::core) {
      o.x = static_cast<float>(cx);
      o.y = static_cast<float>(cy);
      o.z = static_cast<float>(cz);
    } else {
      o.x = static_cast<float>(cx);
      o.y = static_cast<float>(cz);
      o.z = static_cast<float>(cy);
    }
    o.rgba = pack_rgba(p[1] / 10.0, std::fabs(p[0]) / 3.0);
  }
}

}  // namespace

std::vector<IfsPoint> make_ifs_points(std::uint64_t count, std::uint64_t seed, Frame frame,
                                      ThreadPool* pool) {
  std::vector<IfsPoint> pts(static_cast<std::size_t>(count));
  auto work = [&](std::size_t chunk_index, std::size_t b, std::size_t e) {
    fill_chunk(pts.data() + b, e - b, seed, chunk_index, frame);
  };
  if (pool != nullptr) {
    pool->parallel_for(pts.size(), k_chunk, work);
  } else {
    for (std::size_t c = 0, b = 0; b < pts.size(); ++c, b += k_chunk) {
      work(c, b, std::min(pts.size(), b + k_chunk));
    }
  }
  return pts;
}

}  // namespace cropsim::foundation
