#pragma once

namespace cropsim::research::a2_008_internode_experiment_v1::growth_detail {

double potential_mass(double maximum, double age, double end, double gap);
double potential_increment(double start, double stop, double end, double gap, double closing_potential);

struct AmountSum {
  double sum = 0.0;
  double correction = 0.0;

  void add(double amount);
  double total() const;
};

struct AllocationPool {
  AmountSum supply;
  AmountSum withdrawal;
  double available;

  AllocationPool(double opening_reserve, double net_input);
  double take(double demand, double total_demand);
  double remaining() const;
};

} // namespace cropsim::research::a2_008_internode_experiment_v1::growth_detail
