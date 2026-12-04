// Adapter between the architecture (Simulation) and the WOFOST field-crop coupler (core/models/coupling), track C6b.
// Active only for the profiles "yield-wofost-potato-architecture" and "yield-wofost-maize-architecture" (variant B);
// every other run is untouched (golden hashes of F/B/S and of the other yield profiles stay byte-identical).
// Y runs first, over the whole season; its key dates become overrides of the architecture template (prepare_field_yield),
// so organ timing agrees by construction.  Afterwards its pools are shared out over the existing organs every day
// (couple_field_yield).  The architecture owns organ identity, position and count.
#include <algorithm>
#include <cmath>
#include <stdexcept>

#include "cropsim/coupling/field_yield_coupler.hpp"
#include "cropsim/yield/wofost/io.hpp"

#include "simulation_detail.hpp"

namespace cropsim::sim {
using detail::invalid;
using detail::number;
namespace C = cropsim::coupling;
namespace W = cropsim::yield::wofost;

namespace {
bool is_leaf(const Organ& o) { return o.type == "leaf" || o.type == "cotyledon"; }
bool alive(const Organ& o) { return !o.harvested && !o.removed; }
double full_leaf_area(const Organ& o) { return std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65; }

Json provenance_record(double v, const char* unit, const char* note) {
  return Json{{"v", v}, {"unit", unit}, {"conf", "D"}, {"note", note}};
}

std::string field_profile_id(const Json& spec) {
  if (!spec.contains("model_profile")) return {};
  return spec.at("model_profile").value("id", std::string{});
}
}  // namespace

void Simulation::prepare_field_yield() {
  const auto id = field_profile_id(spec_);
  if (!W::is_wofost_architecture_profile(id)) return;
  if (!versioned_management_) invalid("yield coupling requires run_spec_version 2");
  const auto want = W::wofost_profile_crop(id);
  const auto template_crop = template_.at("crop").at("id").get<std::string>();
  if (template_crop != want) invalid("profile " + id + " needs the " + want + " template, got " + template_crop);
  if (spec_.contains("variants") || spec_.value("variant", std::string("B")) != "B")
    invalid("profile " + id + " is variant B only (S would compete with Y's carbohydrate budget)");
  namespace Y = cropsim::yield;
  try {
    auto prepared = W::prepare_run(spec_, std::string{}, std::nullopt, true);
    C::FieldOptions opt;
    const auto& y = spec_.at("yield");
    opt.n_plants = y.value("n_plants_m2", 0.0);
    opt.kernel_rule = y.value("kernel_rule", std::string("ceres_maize"));
    opt.kernel_g2 = y.value("kernel_g2", opt.kernel_g2);
    opt.leaf_area_cap_ratio = y.value("leaf_area_cap_ratio", opt.leaf_area_cap_ratio);  // [E]-sized leaves only
    field_coupler_ = std::make_shared<C::FieldYieldCoupler>(std::move(prepared), std::move(opt));
  } catch (const foundation::ErrorException&) {
    throw;
  } catch (const std::exception& error) {
    invalid(std::string("yield coupling: ") + error.what());
  }

  const auto& sim_block = template_.at("phenology").at("simulation");
  C::ArchClock clock;
  clock.base_temp = sim_block.contains("lifecycle_base_temp") ? number(sim_block, "lifecycle_base_temp", 0)
                                                              : (want == "maize" ? 10. : 0.);
  C::TimingPlan plan;
  try {
    plan = field_coupler_->plan_timing(clock);
  } catch (const std::exception& error) {
    invalid(std::string("yield coupling: ") + error.what());
  }
  auto& life = template_["phenology"]["lifecycle"];
  auto& sim = template_["phenology"]["simulation"];
  const auto keep = [&](Json& block, const char* key, Json record) { block[key] = std::move(record); };
  keep(life, "emergence_day",
       provenance_record(plan.emergence_ref_day, "d",
                         "Set from the WOFOST emergence date (coupling plan): the architecture's germination clock "
                         "reaches this reference on the Y emergence day; replaces the template prior"));
  keep(life, "physiological_maturity_day",
       provenance_record(plan.maturity_day, "d",
                         plan.maturity_day > 0
                             ? "Set from WOFOST DVS = 2 (coupling plan, development-day clock); replaces the template prior"
                             : "WOFOST ended before DVS 2: the architecture's own maturity reference is disabled"));
  keep(life, "management_termination_day",
       provenance_record(plan.last_day, "d",
                         "Managed season termination on the last Y day (crop end per yield.crop_end); not a lifespan"));
  const int safety = static_cast<int>(number(life, "safety_max_days", 0));
  if (safety < plan.last_day + 1)
    keep(life, "safety_max_days",
         provenance_record(plan.last_day + 1, "d",
                           "Numerical guard raised above the Y run length; not biological longevity"));
  if (plan.tuber_initiation)
    keep(sim, "tuber_initiation_day",
         provenance_record(*plan.tuber_initiation, "d",
                           "Set from the first WOFOST day with DVS >= 1 (BBCH 40 tuber induction), development-day clock"));
  if (plan.flowering_day)
    keep(sim, "flowering_day",
         provenance_record(*plan.flowering_day, "d",
                           "Set from the first WOFOST day with DVS >= 1 (silking), development-day clock"));
  if (plan.kernel_count)
    keep(sim, "kernel_count",
         provenance_record(*plan.kernel_count, "count",
                           "Kernel number per ear from the Y growth rate around silking (coupling plan, kernel rule); "
                           "replaces the template prior"));
  field_timing_ = {{"emergence_reference_day", plan.emergence_ref_day},
                   {"physiological_maturity_reference_day", plan.maturity_day},
                   {"management_termination_day", plan.last_day},
                   {"events", plan.events},
                   {"kernel_rule", plan.kernel_rule}};
  if (plan.tuber_initiation) field_timing_["tuber_initiation_reference_day"] = *plan.tuber_initiation;
  if (plan.flowering_day) field_timing_["flowering_reference_day"] = *plan.flowering_day;
  if (plan.kernel_count) field_timing_["kernel_count"] = *plan.kernel_count;
}

void Simulation::setup_field_manifest(bool embedded) {
  coupled_ = true;
  if (embedded) {  // a bundle carries the committed frames; the coupler state is not part of a bundle
    coupled_frozen_ = true;
    return;
  }
  if (!field_coupler_) invalid("yield coupling: the WOFOST run was not prepared");
  const auto& prep = field_coupler_->prepared();
  const auto& sum = field_coupler_->result().summary;
  Json counts = Json::object();
  for (const auto& pr : prep.loaded.provenance) counts[pr.conf] = counts.value(pr.conf, 0) + 1;
  coupled_start_day_ = 1;
  yield_manifest_ = {
      {"model", "WOFOST 7.2 (" + field_coupler_->crop() + ")"},
      {"coupling", "architecture"},
      {"params_id", prep.loaded.id},
      {"parameter_provenance_counts", counts},
      {"start_day", 1},
      {"last_day", field_coupler_->last_day()},
      {"n_plants_m2", field_coupler_->n_plants()},
      {"forcing_meta", prep.forcing.meta},
      {"crop_start_date", prep.cfg.start_date.iso()},
      {"mode", prep.mode},
      {"finish_type", sum.finish_type},
      {"timing", field_timing_},
      {"coupling_parameters", field_coupler_->parameters_json()},
      {"rules",
       {{"order", "Y runs first, from weather only; its key dates are overrides of the architecture template and the "
                  "architecture stays the only authority on organ identity, position and count [D]"},
        {"per_plant", "every stand pool (kg ha-1) x 0.1 / n_plants = g per plant [D]"},
        {"leaf", "live leaf dry matter WLV shared by potential leaf area; E5 [D]: the drawn leaf area IS Y's LAI / n, "
                 "water-filled over the leaves and drawn by enlarging each leaf beyond its template size up to the "
                 "leaf_area_cap_ratio [D, default 4] x the template leaf area where the template size is [E] (potato); "
                 "where it is mapped [M] (maize) a leaf is never drawn beyond its sourced size at its current age; any remainder is reported as unplaced; dead leaf matter removes the oldest leaves "
                 "whole, never the last one"},
        {"stem_root", "WST shared over stem and stolon organs, WRT over root organs, by potential structural mass [D]"},
        {"storage", field_coupler_->crop() == "potato"
                        ? "WSO per plant shared over the live tubers (equal at initiation, then existing mass^(2/3)) [D]; "
                          "fresh mass from Tdmc = 11 % + a HI, a = 15 %, capped at 26 % [M potato-031 p. 8 Eq. 4]; the "
                          "tuber count stays the template value because Y cannot predict it"
                        : "WSO per plant shared equally over the kernels; the kernel number is set once at silking from "
                          "the rule in timing.kernel_rule [D]; kernel fresh mass on the 14 % moisture basis [D]"},
        {"harvest", "one managed harvest on the last Y day takes every tuber/kernel [D]; reported yield is Y's WSO"}}}};
  const int last = field_coupler_->last_day();
  management_ = management_ > 0 ? std::min(management_, last) : last;
  if (safety_ < last) safety_ = last;
}

void Simulation::couple_field_yield(StepDraft& draft) {
  if (!field_coupler_ || draft.day.day > field_coupler_->last_day()) return;
  auto& d = draft.day;
  const auto& opening = days_.back();
  const bool potato = field_coupler_->crop() == "potato";
  const std::string storage_type = potato ? "tuber" : "kernel";

  std::vector<C::FieldOrganIn> in;
  for (const auto& o : d.organs) {
    if (!alive(o)) continue;
    C::FieldOrganIn x;
    x.id = o.id;
    x.birth_day = o.birth;
    x.prev_dry_g = o.id <= opening.organs.size() ? opening.organs[o.id - 1].dry_mass : 0.;
    if (is_leaf(o)) {
      x.kind = C::FieldOrganKind::leaf;
      x.weight = o.area;
      x.full_area_m2 = full_leaf_area(o);
    } else if (o.type == "stem" || o.type == "stolon") {
      x.kind = C::FieldOrganKind::stem;
      x.weight = o.potential_mass;
    } else if (o.type == "root") {
      x.kind = C::FieldOrganKind::root;
      x.weight = o.potential_mass;
    } else if (o.type == storage_type) {
      x.kind = C::FieldOrganKind::storage;
    } else
      continue;
    in.push_back(x);
  }

  C::FieldDayResult r;
  try {
    r = field_coupler_->advance(d.day, in);
  } catch (const std::invalid_argument& error) {
    invalid(error.what());
  } catch (const std::runtime_error& error) {
    throw foundation::ErrorException({foundation::ErrorCode::validation, std::string("yield model: ") + error.what(), {}});
  }

  for (const auto id : r.remove_leaves) {  // dead leaf matter of Y -> oldest-first leaf removal
    auto& o = d.organs[id - 1];
    const double prev = id <= opening.organs.size() ? opening.organs[id - 1].dry_mass : 0.;
    o.dry_mass = prev;
    o.mass = prev / dry_fraction(o, draft.parameters);
    o.removed = true;
    d.events.push_back({{"kind", "yield_leaf_senescence"}, {"organ_id", id}, {"dry_mass_g", prev}, {"day", d.day}});
  }
  for (const auto& out : r.organs) {
    auto& o = d.organs[out.id - 1];
    if (is_leaf(o)) {
      o.dry_mass = out.dry_g;
      o.mass = out.dry_g / dry_fraction(o, draft.parameters);
      o.area = out.area_m2;
      const double full = full_leaf_area(o);
      o.growth = std::sqrt(std::clamp(o.area / std::max(1e-12, full), 0., std::max(1.0, field_coupler_->options().leaf_area_cap_ratio)));  // E5
    } else if (o.type == storage_type) {
      o.dry_mass = out.dry_g;
      o.mass = out.fresh_g;
      o.maturity = std::clamp(out.maturity, 0., 1.);
      if (out.radius_m > 0) o.radius = out.radius_m;
    } else {  // stem, stolon, root
      o.dry_mass = out.dry_g;
      o.mass = out.dry_g / dry_fraction(o, draft.parameters);
    }
  }

  // Closure over the committed organs (independent of the coupler's own bookkeeping).
  double leaf_dm = 0, stem_dm = 0, root_dm = 0, store_dm = 0, store_fw = 0, leaf_area = 0, other_dm = 0;
  int leaves = 0, stores = 0, ripe = 0;
  for (const auto& o : d.organs) {
    if (!alive(o)) continue;
    if (is_leaf(o)) {
      leaf_dm += o.dry_mass;
      leaf_area += o.area;
      ++leaves;
    } else if (o.type == "stem" || o.type == "stolon")
      stem_dm += o.dry_mass;
    else if (o.type == "root")
      root_dm += o.dry_mass;
    else if (o.type == storage_type) {
      store_dm += o.dry_mass;
      store_fw += o.mass;
      ++stores;
      if (o.maturity >= 1. - 1e-9) ++ripe;
    } else
      other_dm += o.dry_mass;
  }
  const auto rel = [](double a, double b) { return std::abs(a - b) / std::max(1e-300, std::abs(b)); };
  const double leaf_res = rel(leaf_dm + r.leaf_dm_unplaced, r.leaf_dm_y), stem_res = rel(stem_dm + r.stem_dm_unplaced, r.stem_dm_y),
               root_res = rel(root_dm + r.root_dm_unplaced, r.root_dm_y),
               store_res = rel(store_dm + r.storage_dm_unplaced, r.storage_dm_y);
  if (leaf_res > 1e-9) invalid("yield coupling: leaf dry-matter closure violated");
  if (stem_res > 1e-9) invalid("yield coupling: stem dry-matter closure violated");
  if (root_res > 1e-9) invalid("yield coupling: root dry-matter closure violated");
  if (store_res > 1e-9) invalid("yield coupling: storage-organ dry-matter closure violated");

  const double n = field_coupler_->n_plants();
  const auto& f = r.frame;
  const double fresh_pp = store_fw + r.storage_dm_unplaced * r.storage_fresh_per_dry;
  d.yield = {
      {"active", true},
      {"model", "wofost72"},
      {"coupling", "architecture"},
      {"crop", field_coupler_->crop()},
      {"y_day", d.day},
      {"date", f.date.iso()},
      {"DVS", f.dvs},
      {"TSum_degC_d", f.tsum},
      {"LAI", f.lai},
      {"n_plants_m2", n},
      {"harvest_index", r.harvest_index},
      {"storage_dmc", 1. / r.storage_fresh_per_dry},
      {"per_m2_kg_ha",
       {{"wlv", f.wlv}, {"wst", f.wst}, {"wrt", f.wrt}, {"wso", f.wso}, {"twlv", f.twlv}, {"tagp", f.tagp}}},
      {"per_plant",
       {{"dm_har_g", r.storage_dm_y},  // Y's storage-organ dry matter: the yield, harvested on the last Y day
        {"fw_har_g", fresh_pp},
        {"standing_storage_dm_g", r.storage_dm_y},
        {"leaf_dm_g", r.leaf_dm_y},
        {"stem_dm_g", r.stem_dm_y},
        {"root_dm_g", r.root_dm_y},
        {"dead_leaf_dm_g", r.dead_leaf_dm_g},
        {"leaf_area_m2", r.leaf_area_y_m2}}},
      {"display",
       {{"storage_count", stores},
        {"fruit_count", stores},
        {"ripe_count", ripe},
        {"storage_dm_g", store_dm},
        {"storage_fw_g", store_fw},
        {"storage_dm_unplaced_g", r.storage_dm_unplaced},
        {"leaf_count", leaves},
        {"leaf_dm_g", leaf_dm},
        {"leaf_area_m2", leaf_area},
        {"stem_dm_g", stem_dm},
        {"root_dm_g", root_dm},
        {"other_organ_dm_g", other_dm},
        {"harvested_dm_g_cum", nullptr},
        {"harvested_fw_g_cum", nullptr},
        {"harvest_minus_y_dm_g", nullptr}}},
      {"leaf_area",  // E5: the one leaf area of a coupled run, labelled
       {{"label", "Leaf area per plant (yield model LAI / n plants, drawn to scale on the architecture's leaves)"},
        {"value_m2_plant", leaf_area},
        {"y_m2_plant", r.leaf_area_y_m2},
        {"pre_emergence", f.stage == W::Stage::Emerging},  // seed-reserve leaf pool of WOFOST, no organ yet
        {"unplaced_m2_plant", r.leaf_area_unplaced_m2},  // before emergence: all of Y's seed-reserve leaf area (no organ yet)
        {"max_enlargement_area_ratio", r.leaf_ratio_max},
        {"cap_enlargement_area_ratio", field_coupler_->leaf_size_sourced() ? 1.0 : field_coupler_->options().leaf_area_cap_ratio},
        {"cap_basis", field_coupler_->leaf_size_sourced() ? "1 x the sourced [M] leaf size at its current age"
                                                          : "leaf_area_cap_ratio x the template leaf area ([E] size, [D] ratio)"}}},
      {"closure", {{"leaf", leaf_res}, {"stem", stem_res}, {"root", root_res}, {"storage", store_res}}}};
  d.yield["metrics"] = {{"yield_dm_har_g_plant", r.storage_dm_y},
                        {"yield_fw_har_g_plant", fresh_pp},
                        {"yield_dm_har_g_m2", f.wso * 0.1},
                        {"yield_fw_har_kg_m2", fresh_pp * n * 1e-3},
                        {"yield_standing_fruit_dm_g_plant", r.storage_dm_y},
                        {"yield_lai", f.lai},
                        {"yield_leaf_area_unplaced_m2_plant", r.leaf_area_unplaced_m2}};
}

}  // namespace cropsim::sim
