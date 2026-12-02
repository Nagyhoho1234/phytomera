#include "cropsim/lsystem/lsystem.hpp"

#include <cmath>
#include <stdexcept>
namespace cropsim::lsystem {
namespace {
sim::Vec add(sim::Vec a, sim::Vec b) {
  return {a.x + b.x, a.y + b.y, a.z + b.z};
}
sim::Vec scale(sim::Vec a, double v) {
  return {a.x * v, a.y * v, a.z * v};
}
double dot(sim::Vec a, sim::Vec b) {
  return a.x * b.x + a.y * b.y + a.z * b.z;
}
sim::Vec cross(sim::Vec a, sim::Vec b) {
  return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
sim::Vec normal(sim::Vec a) {
  double n = std::sqrt(dot(a, a));
  if (n < 1e-14) throw std::invalid_argument("zero turtle heading");
  return scale(a, 1 / n);
}
sim::Vec rotate(sim::Vec v, sim::Vec axis, double a) {
  double c = std::cos(a), s = std::sin(a);
  return add(add(scale(v, c), scale(cross(axis, v), s)), scale(axis, dot(axis, v) * (1 - c)));
}
} // namespace
std::vector<Symbol> derive(std::vector<Symbol> symbols, const Rules& rules, int iterations, uint64_t seed,
                           size_t budget) {
  if (iterations < 0 || iterations > 24 || symbols.size() > budget)
    throw std::invalid_argument("L-system iteration/symbol budget out of range");
  for (int iter = 0; iter < iterations; ++iter) {
    std::vector<Symbol> next;
    for (const auto& symbol : symbols) {
      auto rule = rules.find(symbol.code);
      if (rule == rules.end()) {
        if (next.size() == budget) throw std::length_error("L-system symbol budget exceeded");
        next.push_back(symbol);
        continue;
      }
      double total = 0;
      for (const auto& p : rule->second) {
        if (!std::isfinite(p.weight) || p.weight <= 0)
          throw std::invalid_argument("L-system weights must be positive finite");
        total += p.weight;
      }
      if (total <= 0) throw std::invalid_argument("empty L-system production");
      double choice = sim::uniform(seed, symbol.lineage, static_cast<uint64_t>(iter)) * total;
      const Production* chosen = &rule->second.back();
      for (const auto& p : rule->second) {
        choice -= p.weight;
        if (choice < 0) {
          chosen = &p;
          break;
        }
      }
      if (chosen->symbols.size() > budget - next.size())
        throw std::length_error("L-system symbol budget exceeded");
      for (size_t i = 0; i < chosen->symbols.size(); ++i) {
        auto s = chosen->symbols[i];
        s.length *= symbol.length;
        s.radius *= symbol.radius;
        auto lineage = sim::philox(seed, symbol.lineage, (static_cast<uint64_t>(iter) << 32) | i);
        s.lineage = (uint64_t{lineage[0]} << 32) | lineage[1];
        next.push_back(s);
      }
    }
    symbols = std::move(next);
  }
  return symbols;
}
std::vector<Segment> interpret(const std::vector<Symbol>& symbols, sim::Vec origin, sim::Vec heading,
                               double angle) {
  struct State {
    sim::Vec position, forward, right, up;
    double radius = 1;
    uint32_t parent = 0;
  };
  State state;
  state.position = origin;
  state.forward = normal(heading);
  state.right =
      normal(cross(state.forward, std::abs(state.forward.z) < .99 ? sim::Vec{0, 0, 1} : sim::Vec{0, 1, 0}));
  state.up = cross(state.right, state.forward);
  std::vector<State> stack;
  std::vector<Segment> result;
  for (const auto& s : symbols) {
    if (!std::isfinite(s.length) || !std::isfinite(s.radius) || s.radius < 0)
      throw std::invalid_argument("invalid turtle parameter");
    switch (s.code) {
    case 'F':
    case 'f': {
      auto end = add(state.position, scale(state.forward, s.length));
      if (s.code == 'F') {
        result.push_back({state.position, end, s.radius * state.radius, s.lineage, state.parent});
        state.parent = static_cast<uint32_t>(result.size());
      }
      state.position = end;
      break;
    }
    case '[':
      stack.push_back(state);
      break;
    case ']':
      if (stack.empty()) throw std::invalid_argument("unbalanced L-system branch close");
      state = stack.back();
      stack.pop_back();
      break;
    case '+':
    case '-': {
      double a = (s.code == '+' ? 1 : -1) * angle;
      state.forward = rotate(state.forward, state.up, a);
      state.right = rotate(state.right, state.up, a);
      break;
    }
    case '&':
    case '^': {
      double a = (s.code == '&' ? 1 : -1) * angle;
      state.forward = rotate(state.forward, state.right, a);
      state.up = rotate(state.up, state.right, a);
      break;
    }
    case '\\':
    case '/': {
      double a = (s.code == '\\' ? 1 : -1) * angle;
      state.right = rotate(state.right, state.forward, a);
      state.up = rotate(state.up, state.forward, a);
      break;
    }
    case '!':
      state.radius *= s.radius;
      break;
    default:
      break;
    }
  }
  if (!stack.empty()) throw std::invalid_argument("unbalanced L-system branch open");
  return result;
}
} // namespace cropsim::lsystem
