// Coupling of the Vanthoor (2011) stand yield model Y to the plant architecture (track C3).
// Design: docs/science/YIELD_MODEL_Y_CHOICE.md section 5, docs/YIELD_COUPLING.md.  Y works per m2 of ground; every Y
// pool is divided by n_Plants and distributed over the architecture's existing organs.  The architecture stays the sole
// authority on organ identity, position and timing: Y never creates, moves or deletes a truss or a fruit.
// Provenance flags: [M] mapped from a paper, [E] estimate, [D] design decision, [?] unknown.
#pragma once

#include <cstdint>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <vector>

#include "cropsim/coupling/leaf_area.hpp"
#include "cropsim/yield/io.hpp"

namespace cropsim::coupling {

enum class OrganKind { leaf, stem_root, fruit };

// One live organ of the architecture on the current day (harvested/removed organs are not passed).
struct OrganIn {
  std::uint32_t id = 0;
  OrganKind kind = OrganKind::leaf;
  int birth_day = 0;
  double weight = 0;         // leaf: current potential area (m2); stem_root: potential fresh mass (g); fruit: unused
  double full_area_m2 = 0;   // leaf: geometric area limit applied by the architecture
  double prev_dry_g = 0;     // leaf: dry mass at the previous commit (used to size pruning)
};

struct OrganOut {
  std::uint32_t id = 0;
  double dry_g = 0;       // per plant
  double fresh_g = 0;     // fruit only (fresh mass from the fruit dry-matter content); other kinds converted by the caller
  double area_m2 = 0;     // leaf only: min(SLA * leaf carbohydrate, full area)
  double stage = 0;       // fruit only: development stage s_i in [0, inf); ripe when >= 1
  bool ripe = false;
};

struct Options {
  int start_day = 1;                // architecture day on which the first Y day is computed (transplant day) [D]
  int days = 0;                     // 0: whole forcing (non-cycling)
  double n_plants = 0, lai_max = 0, dt_s = 0;
  double leaf_area_cap_ratio = kLeafAreaCapRatio;  // E5 [D]: largest drawn / template leaf area per leaf
  std::optional<bool> smooth;
  std::map<std::string, double> overrides;
  std::optional<double> c_leaf_mg_m2, c_stem_mg_m2, c_buf_mg_m2, t_can_sum, t_can24, n_fruit1_m2;
};

// Architecture state used to initialise Y on the first day when no explicit pool is configured [D].
struct InitHint {
  double leaf_area_m2_plant = 0, stem_root_dry_g_plant = 0;
};

struct Closure {  // relative residuals; the sum of organ dry matter (+ unplaced) equals the Y pool
  double fruit = 0, leaf = 0, stem = 0, carbon = 0;
};

struct DayResult {
  yield::DailyYieldFrame frame;
  std::vector<OrganOut> organs;
  std::vector<std::uint32_t> prune_leaves;   // leaves to remove (Y pruning flux, oldest first)
  double y_fruit_dm_g_plant = 0, y_leaf_dm_g_plant = 0, y_stem_dm_g_plant = 0;  // Y pools per plant (DM)
  double fruit_dm_placed_g = 0;              // sum over fruit organs
  double fruit_dm_unplaced_g = 0;            // Y fruit DM with no architecture fruit to carry it
  double leaf_area_placed_m2 = 0, leaf_area_y_m2 = 0;
  double leaf_area_unplaced_m2 = 0;          // Y leaf area that no leaf could carry (every leaf at the cap), E5
  double leaf_ratio_max = 0;                 // largest drawn / template area over the live leaves
  double dev_today = 0;                      // integral of r_Dev(T24) over the day (fruit stage increment)
  double fresh_per_dry = 0;                  // g fresh per g dry fruit (1 / DMC)
  double harvest_dm_g_plant_today = 0, dm_har_g_plant = 0, fw_har_g_plant = 0;
  Closure closure;
  int fruit_count = 0, leaf_count = 0, ripe_count = 0;
};

class YieldArchitectureCoupler {
 public:
  YieldArchitectureCoupler(yield::LoadedParams params, yield::ForcingSeries forcing, Options options);

  int start_day() const { return opt_.start_day; }
  double leaf_cap_ratio() const { return opt_.leaf_area_cap_ratio; }
  int last_day() const { return last_day_; }       // last architecture day with forcing
  bool active(int arch_day) const { return arch_day >= opt_.start_day && arch_day <= last_day_; }
  double n_plants() const { return p_.n_plants; }
  const yield::LoadedParams& params() const { return loaded_; }
  const yield::ForcingSeries& forcing() const { return forcing_; }

  // 24 h mean canopy temperature of the forcing for architecture day arch_day (drives the architecture clocks).
  double mean_temperature(int arch_day) const;

  // Computes Y for arch_day and the allocation to the given live organs.  Not committed until commit(); a new call
  // without commit() discards the previous uncommitted work (transactional day).
  DayResult advance(int arch_day, const std::vector<OrganIn>& organs, const InitHint& hint);
  void commit() { committed_ = work_; }

 private:
  struct State {
    yield::VanthoorState y;
    bool initialised = false;
    int last_arch_day = 0;
    double pruned_seen_mg = 0;
    double prune_debt_g = 0;
    std::map<std::uint32_t, double> fruit_stage;
    std::set<std::uint32_t> leaf_seen;
    int leaves_born = 0, leaves_removed = 0;
  };
  yield::LoadedParams loaded_;
  yield::VanthoorParams p_;
  yield::ForcingSeries forcing_;
  Options opt_;
  int last_day_ = 0;
  State committed_, work_;
  void initialise(State& s, const InitHint& hint) const;
  double run_one_day(State& s, int k, double* t_mean) const;
};

}  // namespace cropsim::coupling
