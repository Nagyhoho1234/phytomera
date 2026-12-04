// Adapter between the architecture (Simulation) and the yield coupler (core/models/coupling), track C3.
// Active only for the profiles "yield-vanthoor-botanical" (variant B) and "yield-vanthoor-fractal" (variant F);
// every other run is untouched (golden hashes of F/B/S stay byte-identical).
#include <algorithm>
#include <cmath>
#include <stdexcept>

#include "cropsim/coupling/field_yield_coupler.hpp"
#include "cropsim/coupling/yield_coupler.hpp"
#include "cropsim/yield/wofost/io.hpp"

#include "simulation_detail.hpp"

namespace cropsim::sim {
using detail::invalid;
using detail::number;
namespace C = cropsim::coupling;

namespace {
bool is_leaf(const Organ& o) { return o.type == "leaf" || o.type == "cotyledon"; }
bool is_stem_root(const Organ& o) { return o.type == "stem" || o.type == "root" || o.type == "stolon"; }
double full_leaf_area(const Organ& o) { return std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65; }
bool alive(const Organ& o) { return !o.harvested && !o.removed; }
}  // namespace

void Simulation::setup_yield_coupling(bool embedded) {
  if (!spec_.contains("model_profile")) return;
  const auto id = spec_.at("model_profile").at("id").get<std::string>();
  if (cropsim::yield::wofost::is_wofost_architecture_profile(id)) {
    setup_field_manifest(embedded);
    return;
  }
  if (id != "yield-vanthoor-botanical" && id != "yield-vanthoor-fractal") return;
  if (!versioned_management_) invalid("yield coupling requires run_spec_version 2");
  if (crop_ != "tomato") invalid("yield coupling supports tomato only");
  coupled_ = true;
  if (embedded) {  // a bundle carries the committed frames; the coupler state is not part of a bundle
    coupled_frozen_ = true;
    return;
  }
  namespace Y = cropsim::yield;
  if (!spec_.contains("yield") || !spec_.at("yield").is_object()) invalid("yield coupling requires a 'yield' object");
  const auto& y = spec_.at("yield");
  if (y.value("coupling", std::string("architecture")) != "architecture")
    invalid("yield.coupling must be 'architecture' for profile " + id);
  if (!y.contains("params")) invalid("yield.params (parameter YAML path) is required");
  if (!spec_.contains("hourly_weather_file")) invalid("hourly_weather_file is required for yield coupling");
  try {
    auto loaded = Y::load_params(y.at("params").get<std::string>());
    auto forcing = Y::read_forcing_csv(spec_.at("hourly_weather_file").get<std::string>());
    if (y.contains("cycle_forcing")) forcing.cycle = y.at("cycle_forcing").get<bool>();
    C::Options opt;
    opt.start_day = y.value("start_day", 1);
    opt.days = y.value("days", 0);
    opt.n_plants = y.value("n_plants_m2", 0.0);
    opt.lai_max = y.value("lai_max", 0.0);
    opt.dt_s = y.value("dt_s", 0.0);
    opt.leaf_area_cap_ratio = y.value("leaf_area_cap_ratio", opt.leaf_area_cap_ratio);
    if (y.contains("smooth_switches")) opt.smooth = y.at("smooth_switches").get<bool>();
    if (y.contains("overrides"))
      for (const auto& [k, v] : y.at("overrides").items()) opt.overrides[k] = v.get<double>();
    if (y.contains("initial")) {
      const auto& i = y.at("initial");
      if (i.contains("c_leaf_mg_m2")) opt.c_leaf_mg_m2 = i.at("c_leaf_mg_m2").get<double>();
      if (i.contains("c_stem_mg_m2")) opt.c_stem_mg_m2 = i.at("c_stem_mg_m2").get<double>();
      if (i.contains("c_buf_mg_m2")) opt.c_buf_mg_m2 = i.at("c_buf_mg_m2").get<double>();
      if (i.contains("t_can_sum_degC_d")) opt.t_can_sum = i.at("t_can_sum_degC_d").get<double>();
      if (i.contains("t_can24_degC")) opt.t_can24 = i.at("t_can24_degC").get<double>();
      if (i.contains("n_fruit1_m2")) opt.n_fruit1_m2 = i.at("n_fruit1_m2").get<double>();
    }
    coupler_ = std::make_shared<C::YieldArchitectureCoupler>(std::move(loaded), std::move(forcing), std::move(opt));
  } catch (const foundation::ErrorException&) {
    throw;
  } catch (const std::exception& error) {
    invalid(std::string("yield coupling: ") + error.what());
  }
  coupled_start_day_ = coupler_->start_day();
  // The run ends with the forcing: the last forcing day is a managed termination.
  management_ = management_ > 0 ? std::min(management_, coupler_->last_day()) : coupler_->last_day();

  Json counts = Json::object();
  for (const auto& pr : coupler_->params().provenance) counts[pr.conf] = counts.value(pr.conf, 0) + 1;
  yield_manifest_ = {
      {"model", "Vanthoor 2011 tomato yield model (M02 Ch. 9)"},
      {"coupling", "architecture"},
      {"params_id", coupler_->params().id},
      {"parameter_provenance_counts", counts},
      {"start_day", coupled_start_day_},
      {"last_day", coupler_->last_day()},
      {"n_plants_m2", coupler_->n_plants()},
      {"forcing_meta", coupler_->forcing().meta},
      {"rules",
       {{"fruit_dm", "Y standing fruit DM per plant shared over live attached fruits by Gompertz potential mass at "
                     "each fruit's own development stage [D]"},
        {"fruit_fresh_mass", "dry mass / fruit dry-matter content, eta_DMFM 15.95e-6 kg mg-1 [M M02 p.126 T5.1]"},
        {"fruit_ripeness", "stage s_i = integral of r_Dev(T24) from the fruit's birth day; ripe at s_i >= 1 [D]"},
        {"harvest", "daily pick of ripe fruit; reported yield is Y's DM_Har [D]"},
        {"leaf", "Y leaf DM shared by potential leaf area; E5 [D]: the drawn leaf area IS Y's leaf area "
                 "(SLA * carbohydrate = LAI / n), water-filled over the leaves and drawn by enlarging each leaf beyond its "
                 "template size up to leaf_area_cap_ratio (default 4 [D]) x the template leaf area; any remainder is reported as unplaced; Y pruning removes "
                 "oldest leaves"},
        {"stem_root", "Y C_Stem shared by potential structural mass [D]"},
        {"fruits_per_truss", "9 [M M02 p.257], set as the architecture default unless overridden"}}}};
}

void Simulation::couple_yield(StepDraft& draft) {
  if (field_coupler_) {  // yield-wofost-*-architecture profiles (C6b)
    couple_field_yield(draft);
    return;
  }
  if (!coupler_ || !coupler_->active(draft.day.day)) return;
  namespace K = cropsim::coupling;
  auto& d = draft.day;
  const auto& opening = days_.back();
  const auto param = [&](std::string_view key, double fallback) {
    return resolve_parameter(key, fallback, draft.parameters);
  };

  std::vector<K::OrganIn> in;
  K::InitHint hint;
  for (const auto& o : d.organs) {
    if (!alive(o)) continue;
    K::OrganIn x;
    x.id = o.id;
    x.birth_day = o.birth;
    if (is_leaf(o)) {
      x.kind = K::OrganKind::leaf;
      x.weight = o.area;
      x.full_area_m2 = full_leaf_area(o);
      x.prev_dry_g = o.id <= opening.organs.size() ? opening.organs[o.id - 1].dry_mass : 0.;
      hint.leaf_area_m2_plant += o.area;
    } else if (is_stem_root(o)) {
      x.kind = K::OrganKind::stem_root;
      x.weight = o.potential_mass;
      hint.stem_root_dry_g_plant += o.potential_mass * dry_fraction(o, draft.parameters);
    } else if (o.type == "fruit") {
      x.kind = K::OrganKind::fruit;
    } else
      continue;
    in.push_back(x);
  }

  C::DayResult r;
  try {
    r = coupler_->advance(d.day, in, hint);
  } catch (const std::invalid_argument& error) {
    invalid(error.what());
  } catch (const std::runtime_error& error) {  // Y's own carbon-closure / non-negativity checks
    throw foundation::ErrorException({foundation::ErrorCode::validation, std::string("yield model: ") + error.what(), {}});
  }

  for (const auto id : r.prune_leaves) {  // Y pruning flux -> existing bottom-up leaf removal
    auto& o = d.organs[id - 1];
    const double prev = id <= opening.organs.size() ? opening.organs[id - 1].dry_mass : 0.;
    o.dry_mass = prev;
    o.mass = prev / dry_fraction(o, draft.parameters);
    o.removed = true;
    d.events.push_back({{"kind", "yield_leaf_prune"}, {"organ_id", id}, {"dry_mass_g", prev}, {"day", d.day}});
  }
  const double radius0 = param("fruit_radius_m", .035), mass0 = param("fruit_mass_g", 100);
  for (const auto& out : r.organs) {
    auto& o = d.organs[out.id - 1];
    if (is_leaf(o)) {
      o.dry_mass = out.dry_g;
      o.mass = out.dry_g / dry_fraction(o, draft.parameters);
      o.area = out.area_m2;
      const double full = full_leaf_area(o);
      o.growth = std::sqrt(std::clamp(o.area / std::max(1e-12, full), 0., std::max(1.0, coupler_->leaf_cap_ratio())));  // E5: may exceed the template leaf
    } else if (is_stem_root(o)) {
      o.dry_mass = out.dry_g;
      o.mass = out.dry_g / dry_fraction(o, draft.parameters);
    } else {  // fruit
      o.dry_mass = out.dry_g;
      o.mass = out.fresh_g;
      o.maturity = std::clamp(out.stage, 0., 1.);
      o.radius = radius0 * std::cbrt(std::max(0., o.mass / mass0));
    }
  }

  // Closure over the committed organs (independent of the coupler's own bookkeeping).
  double fruit_dm = 0, leaf_dm = 0, stem_dm = 0, leaf_area = 0, fruit_fw = 0;
  int fruits = 0, leaves = 0;
  for (const auto& o : d.organs) {
    if (!alive(o)) continue;
    if (is_leaf(o)) {
      leaf_dm += o.dry_mass;
      leaf_area += o.area;
      ++leaves;
    } else if (is_stem_root(o))
      stem_dm += o.dry_mass;
    else if (o.type == "fruit") {
      fruit_dm += o.dry_mass;
      fruit_fw += o.mass;
      ++fruits;
    }
  }
  const auto rel = [](double a, double b) { return std::abs(a - b) / std::max(1e-300, std::abs(b)); };
  const double fruit_res = rel(fruit_dm + r.fruit_dm_unplaced_g, r.y_fruit_dm_g_plant),
               leaf_res = rel(leaf_dm, r.y_leaf_dm_g_plant), stem_res = rel(stem_dm, r.y_stem_dm_g_plant);
  if (r.y_fruit_dm_g_plant > 0 && fruit_res > 1e-9) invalid("yield coupling: fruit dry-matter closure violated");
  if (leaf_res > 1e-9) invalid("yield coupling: leaf dry-matter closure violated");
  if (stem_res > 1e-9) invalid("yield coupling: stem dry-matter closure violated");
  if (r.closure.carbon > 1e-8) invalid("yield coupling: Y carbon identity violated");

  const double n = coupler_->n_plants();
  const auto& f = r.frame;
  d.yield = {
      {"active", true},
      {"model", "vanthoor2011"},
      {"coupling", "architecture"},
      {"y_day", f.day},
      {"T_mean_degC", f.t_mean},
      {"T24_degC", f.t24},
      {"TSum_degC_d", f.t_sum},
      {"LAI", f.lai},
      {"n_plants_m2", n},
      {"fruit_dmc", 1. / r.fresh_per_dry},
      {"per_m2",
       {{"dm_har_g", f.dm_har_g_m2},
        {"fw_har_kg", f.fresh_yield_kg_m2},
        {"harvest_dm_g_today", f.harvest_g_m2_d},
        {"standing_fruit_dm_g", r.y_fruit_dm_g_plant * n},
        {"fruit_n", f.sum_n_fruit},
        {"leaf_dm_g", r.y_leaf_dm_g_plant * n},
        {"stem_dm_g", r.y_stem_dm_g_plant * n},
        {"pruned_dm_g", f.pruned_g_m2}}},
      {"per_plant",
       {{"dm_har_g", r.dm_har_g_plant},
        {"fw_har_g", r.fw_har_g_plant},
        {"harvest_dm_g_today", r.harvest_dm_g_plant_today},
        {"standing_fruit_dm_g", r.y_fruit_dm_g_plant},
        {"standing_fruit_fw_g", r.y_fruit_dm_g_plant * r.fresh_per_dry},
        {"leaf_dm_g", r.y_leaf_dm_g_plant},
        {"stem_dm_g", r.y_stem_dm_g_plant},
        {"leaf_area_m2", r.leaf_area_y_m2},
        {"fruit_n", f.per_plant_fruit_n}}},
      {"display",
       {{"fruit_count", fruits},
        {"ripe_count", r.ripe_count},
        {"fruit_dm_g", fruit_dm},
        {"fruit_fw_g", fruit_fw},
        {"fruit_dm_unplaced_g", r.fruit_dm_unplaced_g},
        {"leaf_count", leaves},
        {"leaf_dm_g", leaf_dm},
        {"leaf_area_m2", leaf_area},
        {"stem_dm_g", stem_dm},
        {"harvested_dm_g_cum", nullptr},
        {"harvested_fw_g_cum", nullptr},
        {"harvest_minus_y_dm_g", nullptr}}},
      {"leaf_area",  // E5: the one leaf area of a coupled run, labelled
       {{"label", "Leaf area per plant (yield model LAI / n plants, drawn to scale on the architecture's leaves)"},
        {"value_m2_plant", leaf_area},
        {"y_m2_plant", r.leaf_area_y_m2},
        {"unplaced_m2_plant", r.leaf_area_unplaced_m2},
        {"max_enlargement_area_ratio", r.leaf_ratio_max},
        {"cap_enlargement_area_ratio", coupler_->leaf_cap_ratio()}}},
      {"closure", {{"fruit", fruit_res}, {"leaf", leaf_res}, {"stem", stem_res}, {"carbon", r.closure.carbon}}}};
  d.yield["metrics"] = {{"yield_dm_har_g_plant", r.dm_har_g_plant},
                        {"yield_fw_har_g_plant", r.fw_har_g_plant},
                        {"yield_dm_har_g_m2", f.dm_har_g_m2},
                        {"yield_fw_har_kg_m2", f.fresh_yield_kg_m2},
                        {"yield_standing_fruit_dm_g_plant", r.y_fruit_dm_g_plant},
                        {"yield_lai", f.lai},
                        {"yield_leaf_area_unplaced_m2_plant", r.leaf_area_unplaced_m2}};
}

void Simulation::finish_yield_day(Day& d) const {
  if (d.yield.is_null() || !d.yield.value("active", false)) return;
  auto& display = d.yield["display"];
  display["harvested_dm_g_cum"] = d.harvest_dry_g;
  display["harvested_fw_g_cum"] = d.harvest_g;
  display["harvest_minus_y_dm_g"] = d.harvest_dry_g - d.yield["per_plant"]["dm_har_g"].get<double>();
}

}  // namespace cropsim::sim
