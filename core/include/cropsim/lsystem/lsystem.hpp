#pragma once
#include <map>

#include "cropsim/sim/simulation.hpp"
namespace cropsim::lsystem {
// Relative length/radius factors in a production are multiplied by the predecessor.
struct Symbol {
  char code = 'F';
  double length = 1, radius = 1;
  uint64_t lineage = 1;
};
struct Production {
  double weight = 1;
  std::vector<Symbol> symbols;
};
using Rules = std::map<char, std::vector<Production>>;
std::vector<Symbol> derive(std::vector<Symbol> axiom, const Rules& rules, int iterations, uint64_t seed,
                           size_t symbol_budget = 1000000);
struct Segment {
  sim::Vec start, end;
  double radius;
  uint64_t lineage;
  uint32_t parent;
};
// Turtle commands F(draw), f(move), +/-yaw, &/^pitch, \\/ roll, !radius, [/]branch.
std::vector<Segment> interpret(const std::vector<Symbol>& symbols, sim::Vec origin, sim::Vec heading,
                               double angle_radians);
} // namespace cropsim::lsystem
