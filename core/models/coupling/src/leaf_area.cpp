#include "cropsim/coupling/leaf_area.hpp"

#include <algorithm>
#include <stdexcept>

namespace cropsim::coupling {

std::vector<double> allocate_leaf_area(double total, const std::vector<double>& weights, const std::vector<double>& caps,
                                       double* unplaced) {
  if (weights.size() != caps.size()) throw std::invalid_argument("leaf area allocation: size mismatch");
  const std::size_t n = weights.size();
  std::vector<double> area(n, 0.0);
  std::vector<char> active(n, 1);
  double remaining = std::max(0.0, total);
  while (remaining > 0) {
    double sum_w = 0;
    std::size_t count = 0;
    for (std::size_t i = 0; i < n; ++i)
      if (active[i]) {
        sum_w += std::max(0.0, weights[i]);
        ++count;
      }
    if (count == 0) break;
    const auto share = [&](std::size_t i) {
      return remaining * (sum_w > 0 ? std::max(0.0, weights[i]) / sum_w : 1.0 / static_cast<double>(count));
    };
    bool capped = false;
    double taken = 0;
    for (std::size_t i = 0; i < n; ++i)
      if (active[i] && caps[i] > 0 && share(i) > caps[i]) {
        area[i] = caps[i];
        active[i] = 0;
        taken += caps[i];
        capped = true;
      }
    if (!capped) {
      for (std::size_t i = 0; i < n; ++i)
        if (active[i]) area[i] = share(i);
      remaining = 0;
      break;
    }
    remaining -= taken;
  }
  if (unplaced) *unplaced = std::max(0.0, remaining);
  return area;
}

}  // namespace cropsim::coupling
