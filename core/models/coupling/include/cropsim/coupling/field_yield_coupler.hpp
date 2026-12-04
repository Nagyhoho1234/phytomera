// Coupling of the WOFOST 7.2 stand model (potato, grain maize) to the v2 plant architecture (track C6b).
// Design: docs/science/YIELD_MODEL_Y_POTATO_MAIZE.md section 5, docs/YIELD_COUPLING.md section 6.
// The yield model runs FIRST, over the whole season, from weather only (one-way coupling, no feedback from the
// architecture).  Its key dates are written as overrides into the architecture template (plan_timing()), so organ timing
// agrees by construction; afterwards every Y pool (per m2, divided by n_plants) is distributed over the architecture's
// existing organs day by day.  The architecture stays the sole authority on organ identity, position and count: Y never
// creates, moves or deletes a stolon, tuber, ear, kernel or leaf (CLAUDE.md rule 4).
// Provenance flags: [M] mapped from a paper, [M-sw] pinned software dataset, [E] estimate, [D] design decision.
#pragma once

#include <cstdint>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <vector>

#include <nlohmann/json.hpp>

#include "cropsim/coupling/leaf_area.hpp"
#include "cropsim/yield/wofost/io.hpp"

namespace cropsim::coupling {

enum class FieldOrganKind { leaf, stem, root, storage };  // storage = tuber (potato) or kernel (maize)

struct FieldOrganIn {
  std::uint32_t id = 0;
  FieldOrganKind kind = FieldOrganKind::leaf;
  int birth_day = 0;
  double weight = 0;        // leaf: potential area (m2); stem/root: potential fresh mass (g); storage: unused
  double full_area_m2 = 0;  // leaf: geometric area of the template-sized blade
  double prev_dry_g = 0;    // leaf and storage: dry mass at the previous commit
};

struct FieldOrganOut {
  std::uint32_t id = 0;
  double dry_g = 0;      // per plant
  double fresh_g = 0;    // storage only
  double area_m2 = 0;    // leaf only (drawn area)
  double maturity = 0;   // storage only, 0..1
  double radius_m = 0;   // tuber only (sphere of the fresh mass); 0 = leave the architecture's value
};

struct FieldOptions {
  double n_plants = 0;                  // plants per m2; 0 = crop default (potato 4.4 [M], maize 7.9 [M])
  double leaf_area_cap_ratio = kLeafAreaCapRatio;  // largest drawn / template leaf area per leaf [D] ([E]-sized leaves only)
  std::string kernel_rule = "ceres_maize";  // or "andrade1999" (maize only)
  double kernel_g2 = 697.0;             // potential kernels per plant [E]: about the mean (699) of the 21 printed Table 3.4 values (520-834)
  double kernel_dmc = 0.86;             // grain dry-matter fraction on the standard 14 % moisture basis [D]
  double tuber_density_g_cm3 = 1.08;    // tuber fresh density for the displayed radius [E]
  double tuber_dmc_intercept = 0.11;    // Tdmc = 11 % + a * HI [M potato-031 p. 8 Eq. 4]
  double tuber_dmc_slope = 0.15;        // a = 15 % per unit HI (example value of 6-20) [M potato-031 p. 8]
  double tuber_dmc_max = 0.26;          // cap [M potato-031 p. 8]
};

// Architecture clock constants needed to translate Y key dates into the architecture's development-day clock.
struct ArchClock {
  double base_temp = 0;  // lifecycle_base_temp (potato 0, maize 10 as in the architecture's own default)
};

struct TimingPlan {
  int emergence_ref_day = 0;                // /phenology/lifecycle/emergence_day
  std::optional<double> tuber_initiation;   // /phenology/simulation/tuber_initiation_day (potato)
  std::optional<int> flowering_day;         // /phenology/simulation/flowering_day (maize silking)
  int maturity_day = 0;                     // /phenology/lifecycle/physiological_maturity_day (0: none from Y)
  std::optional<int> kernel_count;          // /phenology/simulation/kernel_count (maize)
  int last_day = 0;                         // managed termination: the last Y day
  nlohmann::json events = nlohmann::json::array();  // y_day vs predicted architecture day per aligned event
  nlohmann::json kernel_rule = nullptr;     // the kernel-number computation, maize only
};

struct FieldClosure {  // relative residuals: sum(organs) + unplaced = Y live pool
  double leaf = 0, stem = 0, root = 0, storage = 0;
};

struct FieldDayResult {
  yield::wofost::DailyFrame frame;
  std::vector<FieldOrganOut> organs;
  std::vector<std::uint32_t> remove_leaves;  // oldest first, when Y's dead leaf matter exceeds a leaf's dry mass
  // Y live pools per plant (g DM)
  double leaf_dm_y = 0, stem_dm_y = 0, root_dm_y = 0, storage_dm_y = 0;
  double leaf_dm_unplaced = 0, stem_dm_unplaced = 0, root_dm_unplaced = 0, storage_dm_unplaced = 0;
  double leaf_area_y_m2 = 0, leaf_area_placed_m2 = 0, leaf_area_unplaced_m2 = 0;
  double leaf_ratio_max = 0;     // largest drawn / template area over the live leaves
  double leaf_ratio_vs_current_max = 0;  // sourced-size crops: largest drawn / current potential area (<= 1)
  double dead_leaf_dm_g = 0;     // Y dead leaf dry matter per plant (cumulative, not on any organ)
  double storage_fresh_per_dry = 0;
  double harvest_index = 0;
  int leaf_count = 0, storage_count = 0;
  FieldClosure closure;
};

class FieldYieldCoupler {
 public:
  FieldYieldCoupler(yield::wofost::PreparedRun prepared, FieldOptions options);

  const std::string& crop() const { return crop_; }
  int last_day() const { return static_cast<int>(result_.frames.size()); }  // architecture days with a Y frame
  double n_plants() const { return n_; }
  const yield::wofost::PreparedRun& prepared() const { return prep_; }
  const yield::wofost::RunResult& result() const { return result_; }
  const FieldOptions& options() const { return opt_; }
  bool leaf_size_sourced() const { return leaf_size_sourced_; }  // maize: leaf sizes are [M], cap = 1 x current size

  double mean_temperature(int arch_day) const;  // (tmin + tmax) / 2 of the forcing row = WOFOST TEMP

  TimingPlan plan_timing(const ArchClock& clock) const;
  // Coupling constants with provenance for the manifest.
  nlohmann::json parameters_json() const;

  FieldDayResult advance(int arch_day, const std::vector<FieldOrganIn>& organs);
  void commit() { committed_ = work_; }

 private:
  struct State {
    int last_day = 0;
    double dead_debt_g = 0;      // dead leaf dry matter not yet taken off by removing leaves
    int leaves_removed = 0;
  };
  yield::wofost::PreparedRun prep_;
  FieldOptions opt_;
  bool leaf_size_sourced_ = false;  // leaf sizes are [M]: cap at 1 x the current size
  yield::wofost::RunResult result_;
  std::string crop_;
  double n_ = 0;
  double dvsend_ = 2.0;
  State committed_, work_;
  int day_of(const std::optional<yield::wofost::Date>& d) const;  // 1-based architecture day of a date, or 0
  nlohmann::json kernel_rule(int silking_day, int* count) const;
};

}  // namespace cropsim::coupling
