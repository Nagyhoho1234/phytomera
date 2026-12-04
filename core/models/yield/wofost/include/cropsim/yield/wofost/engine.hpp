// WOFOST 7.2 crop engine (one engine for potato, grain maize and later sunflower), daily step.
// Per-day order matches PCSE Engine._run: integrate(previous rates) -> weather -> calc_rates -> output.
#pragma once

#include <deque>
#include <memory>
#include <optional>
#include <vector>

#include "cropsim/yield/wofost/params.hpp"
#include "cropsim/yield/wofost/soil.hpp"
#include "cropsim/yield/wofost/state.hpp"
#include "cropsim/yield/wofost/weather.hpp"

namespace cropsim::yield::wofost {

enum class StartType { Sowing, Emergence };
enum class EndType { Maturity, Harvest, Earliest };

struct RunConfig {
  WaterMode mode = WaterMode::PP;
  StartType start_type = StartType::Emergence;
  EndType end_type = EndType::Maturity;
  Date start_date;
  Date end_date;             // crop_end_date for harvest / earliest
  int max_duration = 365;    // days; numerical safeguard, not biological longevity (CLAUDE.md rule 9)
  Site site;
  double co2_ppm = 360.0;
  bool co2_tables = false;   // WOFOST 7.3 CO2 tables ([D], unverified)
};

class Engine {
 public:
  Engine(RunConfig cfg, WofostCropParams crop, WofostSoilParams soil);
  ~Engine();
  Engine(Engine&&) noexcept;
  Engine& operator=(Engine&&) noexcept;

  // Day 0: initialise soil and crop, calculate the day's rates, return the frame.
  DailyFrame init(const DailyWeather& w0);
  // Next day: integrate the previous rates, then calc_rates for `w`.  Throws if the run already finished.
  DailyFrame step(const DailyWeather& w);
  bool finished() const;
  RunSummary summary() const;
  const WaterBalance& water() const;

  // Component hooks for the V0 component tests (forced external states are applied by the test driver).
  struct Impl;

 private:
  std::unique_ptr<Impl> impl_;
};

struct RunResult {
  std::vector<DailyFrame> frames;
  RunSummary summary;
};

// Run until the crop finishes or the weather rows (consecutive days from cfg.start_date) are exhausted.
RunResult run(const RunConfig& cfg, const WofostCropParams& crop, const WofostSoilParams& soil,
              const std::vector<DailyWeather>& weather);

}  // namespace cropsim::yield::wofost
