#pragma once

#include <functional>

#include "cropsim/sim/w4_controlled.hpp"

namespace cropsim::sim::w4_plant_v1::detail {

// Used by both profiles after the shared leaf observation, before maintenance and allocation.
using SelectGross = std::function<double(const State&, const DayDiagnostics&)>;
DayResult advance_with_operators(const ProfileConfig&, const State&, const DayInput&,
                                 bool absolute_headroom, const SelectGross&);

using DayStep = std::function<DayResult(const ProfileConfig&, const State&, const DayInput&)>;
using PrefixObserver = std::function<void(const State&, const DayDiagnostics*)>;
RunResult run_prefix(const Scenario&, unsigned target_day, const DayStep&, const PrefixObserver& = {});

Json state_json(const State&);
Json diagnostics_json(const DayDiagnostics&);
Json resolved_parameters_json(const Scenario&);

} // namespace cropsim::sim::w4_plant_v1::detail

namespace cropsim::sim::w4_controlled_v1::detail {

// The diagnostic pointers are null at day zero.
using ReplayCheck = std::function<void(const plant::State&, const plant::DayDiagnostics*, const SourceDiagnostics*)>;
RunResult run_checked(const Scenario&, unsigned target_day, const ReplayCheck&);

Json resolved_source_parameters();
const char* demand_rule_name(DemandRule);
const char* source_rule_name(SourceRule);

} // namespace cropsim::sim::w4_controlled_v1::detail
