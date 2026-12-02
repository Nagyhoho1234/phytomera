#include "cropsim/sim/simulation.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <set>

#include "cropsim/foundation/status.hpp"
namespace cropsim::sim {
namespace {
constexpr double pi = 3.14159265358979323846;
[[noreturn]] void invalid(const std::string& text) {
  throw foundation::ErrorException({foundation::ErrorCode::validation, text, {}});
}
double number(const Json& j, const std::string& key, double fallback) {
  if (!j.contains(key)) return fallback;
  auto v = j[key];
  if (v.is_object()) v = v.value("v", Json());
  return v.is_number() ? v.get<double>() : fallback;
}
std::string text(const Json& j, const std::string& key, std::string fallback) {
  if (!j.contains(key)) return fallback;
  auto v = j[key];
  if (v.is_object()) v = v.value("v", Json());
  return v.is_string() ? v.get<std::string>() : fallback;
}
Json vec(Vec v) {
  return Json::array({v.x, v.y, v.z});
}
} // namespace
double Simulation::param(const std::string& key, double fallback) {
  const auto& block = template_["phenology"]["simulation"];
  double v = number(block, key, fallback);
  used_[key] =
      block.contains(key)
          ? block[key]
          : Json{{"v", v},
                 {"conf", "E"},
                 {"note", "backend geometric/physiological approximation; not a calibrated prediction"}};
  return v;
}
Simulation::Simulation(Json spec) : spec_(std::move(spec)) {
  if (!spec_.is_object()) invalid("run spec must be an object");
  const std::set<std::string> allowed{"template", "template_path", "seed",      "variant",     "variants",
                                      "scenario", "paramset",      "overrides", "environment", "management",
                                      "max_days", "days",          "clock",     "fractal_mode"};
  for (auto it = spec_.begin(); it != spec_.end(); ++it)
    if (!allowed.count(it.key())) invalid("unknown run option: " + it.key());
  std::string path = spec_.value("template", spec_.value("template_path", std::string{}));
  if (path.empty()) invalid("run spec requires template path");
  template_ = read_document(path);
  if (spec_.contains("paramset") && !spec_["paramset"].get<std::string>().empty()) {
    auto p =
        std::filesystem::path(std::u8string(reinterpret_cast<const char8_t*>(path.c_str()))).parent_path() /
        "paramsets" / (spec_["paramset"].get<std::string>() + ".yaml");
    auto ps = read_document(p.string());
    if (ps.contains("paramset") &&
        ps["paramset"].value("crop", std::string{}) != template_["crop"]["id"].get<std::string>())
      invalid("paramset crop mismatch");
    if (ps.contains("overrides"))
      for (auto it = ps["overrides"].begin(); it != ps["overrides"].end(); ++it)
        apply_override(template_, it.key(), it.value());
  }
  if (spec_.contains("scenario")) {
    if (!spec_["scenario"].is_object()) invalid("scenario must map option ids to values");
    for (auto it = spec_["scenario"].begin(); it != spec_["scenario"].end(); ++it) {
      bool found = false;
      for (const auto& option : template_.value("scenario_options", Json::array()))
        if (option.value("id", std::string{}) == it.key()) {
          found = true;
          auto kind = option.value("kind", std::string{});
          if (kind == "choice") {
            bool choice = false;
            for (const auto& v : option.at("values"))
              if (v.at("id") == it.value()) {
                choice = true;
                for (auto ov = v.at("overrides").begin(); ov != v.at("overrides").end(); ++ov)
                  apply_override(template_, ov.key(), ov.value());
              }
            if (!choice) invalid("unknown scenario choice: " + it.key());
          } else {
            if (kind == "boolean" && !it.value().is_boolean())
              invalid("scenario option requires boolean: " + it.key());
            if (kind == "integer" && !it.value().is_number_integer())
              invalid("scenario option requires integer: " + it.key());
            if (option.contains("range")) {
              double val = it.value().get<double>();
              if (val < option["range"]["min"].get<double>() || val > option["range"]["max"].get<double>())
                invalid("scenario option out of range: " + it.key());
            }
            apply_override(
                template_, option.at("overrides_path").get<std::string>(),
                Json{{"v", it.value()}, {"conf", "D"}, {"note", "explicit run scenario selection"}});
          }
        }
      if (!found) invalid("unknown scenario option: " + it.key());
    }
  }
  if (spec_.contains("overrides"))
    for (auto it = spec_["overrides"].begin(); it != spec_["overrides"].end(); ++it) {
      if (it.key().empty() || it.key()[0] != '/') invalid("overrides use JSON pointer keys");
      auto p = Json::json_pointer(it.key());
      if (!template_.contains(p)) invalid("override path not found: " + it.key());
      if (!it.value().is_object() || !it.value().contains("v") || !it.value().contains("conf"))
        invalid("override must retain evidence record");
      template_[p] = it.value();
    }
  auto validation = validate_template(template_);
  if (!validation["valid"].get<bool>()) invalid(validation.dump());
  crop_ = template_["crop"]["id"].get<std::string>();
  if (crop_ != "tomato" && crop_ != "maize" && crop_ != "potato")
    invalid("unsupported crop architecture: " + crop_);
  variant_ = spec_.value("variant", std::string("B"));
  if (variant_ != "B" && variant_ != "F" && variant_ != "S") invalid("variant must be F, B or S");
  if (spec_.contains("seed") && (!spec_["seed"].is_number_unsigned() && !spec_["seed"].is_number_integer()))
    invalid("seed must be integer");
  if (spec_.contains("seed") && spec_["seed"].get<int64_t>() < 0) invalid("seed must be nonnegative");
  seed_ = spec_.value("seed", uint64_t{42});
  auto life = template_["phenology"].value("lifecycle", Json::object());
  if (life.empty()) invalid("template missing phenology.lifecycle; supply reviewed crop-specific lifecycle");
  safety_ = static_cast<int>(number(life, "safety_max_days", 0));
  management_ = static_cast<int>(number(life, "management_termination_day", 0));
  maturity_ = static_cast<int>(number(life, "physiological_maturity_day", 0));
  first_harvest_ = static_cast<int>(number(life, "first_harvest_day", 0));
  harvest_interval_ = static_cast<int>(number(life, "harvest_interval_day", 0));
  if (spec_.contains("max_days")) safety_ = spec_["max_days"].get<int>();
  if (safety_ < 1 || safety_ > 5000)
    invalid("max_days must be 1..5000 (safety limit, not biological lifetime)");
  if (spec_.contains("management")) {
    auto m = spec_["management"];
    if (m.contains("termination_day")) management_ = m["termination_day"].get<int>();
    if (m.contains("first_harvest_day")) first_harvest_ = m["first_harvest_day"].get<int>();
  }
  if (management_ < 0 || maturity_ < 0 || first_harvest_ < 0) invalid("lifecycle days must be nonnegative");
  auto env = spec_.value("environment", Json::object());
  if (env.is_string()) env = read_document(env.get<std::string>());
  if (!env.is_object()) invalid("environment must be an object or path");
  spec_["environment"] = env;
  double temp = number(env, "temperature", 20);
  if (temp < -30 || temp > 60) invalid("environment temperature out of range");
  for (const char* k : {"water_stress", "nitrogen_stress"}) {
    double v = number(env, k, 1);
    if (v < 0 || v > 1) invalid(std::string(k) + " must be 0..1");
  }
  Day initial;
  initial.stage = "germination";
  initial.temperature = temp;
  days_.push_back(initial);
}
void Simulation::run_to(int target) {
  if (target < 0 || target > safety_)
    throw foundation::ErrorException(
        {foundation::ErrorCode::out_of_range, "requested day outside safety interval", {}});
  while (current_day() < target && !days_.back().terminal) step();
}
const Day& Simulation::at(int d) const {
  if (d < 0 || d > current_day())
    throw foundation::ErrorException({foundation::ErrorCode::out_of_range, "day not simulated", {}});
  return days_[static_cast<size_t>(d)];
}
void Simulation::step() {
  Day d = days_.back();
  d.day++;
  d.events = Json::array();
  auto env = spec_["environment"];
  double t = number(env, "temperature", 20);
  if (env.value("mode", std::string{}) == "synthetic_season")
    t += number(env, "amplitude", 8) * std::sin(2 * pi * (d.day - number(env, "peak_day", 90)) / 365.);
  if (env.contains("daily_temperature")) {
    auto a = env["daily_temperature"];
    if (!a.is_array() || a.empty()) invalid("daily_temperature must be a nonempty array");
    t = a[static_cast<size_t>(d.day - 1) % a.size()].get<double>();
  }
  d.temperature = t;
  double stress = std::min(number(env, "water_stress", 1), number(env, "nitrogen_stress", 1));
  auto life = template_["phenology"]["lifecycle"];
  int emerge = static_cast<int>(number(life, "emergence_day", 7));
  double base = param("leaf_base_temp", crop_ == "maize" ? 8 : crop_ == "potato" ? 0 : 4);
  double thermal = std::max(0., t - base);
  d.thermal_time += thermal;
  double rate = param("leaf_appearance_per_day", crop_ == "maize" ? .34 : crop_ == "potato" ? .6 : .42);
  std::string clock = text(template_["phenology"].value("simulation", Json::object()), "leaf_clock",
                           crop_ == "tomato"  ? "tomato_log_rate"
                           : crop_ == "maize" ? "maize_apsim_bilinear"
                                              : "potato_linear_base0");
  if (clock == "tomato_log_rate") {
    for (const auto& c : template_.value("clocks", Json::array()))
      if (c.value("id", std::string{}) == "truss_appearance")
        rate = 3 * clock_rate(c, t, std::max(0., (leaf_progress_ - 9) / 3));
  } else if (clock == "maize_apsim_bilinear") {
    double tt = t <= 0 || t >= 44 ? 0 : t <= 18 ? t : t <= 34 ? 18 : 18 * (44 - t) / 10;
    double ph = leaf_progress_ < 6 ? 57.9 : 30.9;
    rate = tt / ph;
  } else if (clock != "fixed_daily_rate")
    rate = thermal / param("leaf_phyllochron", crop_ == "potato" ? 28 : 32.5);
  auto enabled = [&](const std::string& id, bool fallback) {
    for (const auto& event : template_.value("management_events", Json::array()))
      if (event.value("id", std::string{}) == id) {
        auto v = event.value("enabled", Json{{"v", fallback}});
        return v.is_object() ? v.value("v", fallback) : v.get<bool>();
      }
    return fallback;
  };
  double capped = 0;
  if (enabled("topping", false)) {
    int trusses = 0;
    for (const auto& organ : d.organs)
      if (organ.type == "inflorescence") ++trusses;
    double limit = number(template_["phenology"].value("stop_rule", Json::object()), "truss_limit", 7);
    if (trusses >= limit) capped = days_.back().leaf_count;
  }
  if (d.day >= emerge && capped == 0 && (!maturity_ || d.day <= maturity_))
    leaf_progress_ += rate * std::sqrt(stress);
  int maxleaf = static_cast<int>(param("max_leaf_count", crop_ == "maize"    ? 20
                                                         : crop_ == "potato" ? 35
                                                                             : 120));
  double cessation = number(life, "shoot_cessation_day", 0);
  if (cessation > 0 && d.day > cessation) leaf_progress_ = days_.back().leaf_count;
  int count = std::min(maxleaf, static_cast<int>(leaf_progress_));
  d.leaf_count = count;
  double internode = param("internode_length_m", crop_ == "maize"    ? .12
                                                 : crop_ == "potato" ? .035
                                                                     : .065),
         stemradius = param("stem_radius_m", .005);
  int firstnode = static_cast<int>(param("first_reproductive_node", crop_ == "tomato"  ? 9
                                                                    : crop_ == "maize" ? 15
                                                                                       : 12));
  int perunit = std::max(1, static_cast<int>(param("leaves_per_reproductive_unit", 3)));
  double divergence = crop_ == "maize" ? pi : 140 * pi / 180;
  auto add = [&](std::string type, uint32_t parent, Vec a, Vec b, double r, double width = 0) {
    Organ o;
    o.id = static_cast<uint32_t>(d.organs.size() + 1);
    o.parent = parent;
    o.type = std::move(type);
    o.birth = d.day;
    o.a = a;
    o.b = b;
    o.radius = r;
    o.width = width;
    d.organs.push_back(o);
    return o.id;
  };
  if (d.day == emerge) {
    add("root", 0, {0, 0, 0}, {0, 0, -.01}, .002);
    add("cotyledon", 0, {0, 0, .01}, {.025, 0, .01}, .001, .012);
    add("cotyledon", 0, {0, 0, .01}, {-.025, 0, .01}, .001, .012);
    d.events.push_back({{"kind", "emergence"}, {"day", d.day}});
  }
  for (int n = static_cast<int>(days_.back().leaf_count) + 1; n <= count; ++n) {
    double angle = divergence * n + (uniform(seed_, 1, static_cast<uint64_t>(n)) - .5) * .15;
    Vec a{0, 0, (n - 1) * internode}, b{0, 0, n * internode};
    auto stem = add("stem", 0, a, b, stemradius);
    double len = param("leaf_length_m", crop_ == "maize"    ? .65
                                        : crop_ == "potato" ? .18
                                                            : .4),
           w = param("leaf_width_m", crop_ == "maize" ? .06 : .14);
    if (variant_ == "F") {
      len *= .88 + .24 * uniform(seed_, 2, static_cast<uint64_t>(n));
    }
    add("leaf", stem, b, {std::cos(angle) * len, std::sin(angle) * len, b.z + len * .22}, .001, w);
    if (crop_ == "tomato" && n >= firstnode && (n - firstnode) % perunit == 0) {
      auto truss = add("inflorescence", stem, b,
                       {.15 * std::cos(angle + .8), .15 * std::sin(angle + .8), b.z + .025}, .003);
      d.events.push_back({{"kind", "truss_initiation"}, {"organ_id", truss}, {"node", n}});
    }
    if (crop_ == "maize" && n == maxleaf - static_cast<int>(param("ear_node_offset_from_top", 5))) {
      add("ear", stem, b, {.07, 0, b.z + param("ear_length_m", .18)}, param("ear_radius_m", .025), .055);
      d.events.push_back({{"kind", "ear_initiation"}, {"node", n}});
    }
    if (crop_ == "maize" && n == maxleaf) add("tassel", stem, b, {0, 0, b.z + .22}, .003, .14);
    if (crop_ == "tomato" && !enabled("side_shoot_removal", true) && n % 4 == 0) {
      Vec tip{.25 * std::cos(angle), .25 * std::sin(angle), b.z + .15};
      auto branch = add("stem", stem, b, tip, stemradius * .6);
      add("leaf", branch, tip,
          {tip.x + .15 * std::cos(angle + .6), tip.y + .15 * std::sin(angle + .6), tip.z + .05}, .001,
          w * .7);
    }
    if (crop_ == "potato" && n == firstnode) add("inflorescence", stem, b, {.06, 0, b.z + .06}, .003);
  }
  int flowerday = static_cast<int>(param("flowering_day", crop_ == "tomato"  ? 55
                                                          : crop_ == "maize" ? 65
                                                                             : 45));
  if (crop_ == "maize" && d.day == flowerday) {
    const auto prior_organs = d.organs;
    for (const auto& ear : prior_organs)
      if (ear.type == "ear") {
        int kernels = static_cast<int>(param("kernel_count", 400));
        double radius = param("ear_radius_m", .025), length = param("ear_length_m", .18);
        for (int k = 0; k < kernels; ++k) {
          double angle = 2 * pi * (k % 16) / 16;
          double along = (static_cast<double>(k / 16) + .5) / std::ceil(static_cast<double>(kernels) / 16);
          Vec p{ear.b.x + radius * std::cos(angle), ear.b.y + radius * std::sin(angle),
                ear.a.z + length * along};
          add("kernel", ear.id, p, p, .001);
        }
        d.events.push_back({{"kind", "silking_and_kernel_set"}, {"organ_id", ear.id}});
      }
  }
  const auto prior = d.organs;
  for (const auto& o : prior)
    if (o.type == "inflorescence" && d.day >= flowerday &&
        d.day == std::max(flowerday, o.birth + static_cast<int>(param("anthesis_delay_days", 25)))) {
      auto flower = add("flower", o.id, o.b, {o.b.x + .012, o.b.y, o.b.z}, .012);
      d.events.push_back({{"kind", "anthesis"}, {"organ_id", flower}});
      if (crop_ == "tomato") {
        int fruits = static_cast<int>(param("fruit_per_truss", 5));
        for (int f = 0; f < fruits; ++f) {
          double a = f * 2 * pi / std::max(1, fruits);
          Vec p{o.b.x + .035 * std::cos(a), o.b.y + .035 * std::sin(a), o.b.z - .04};
          add("fruit", o.id, p, p, .003);
        }
      }
    }
  if (crop_ == "potato" && d.day == flowerday) {
    int n = static_cast<int>(param("tuber_count", 8));
    double depth = param("tuber_depth_m", .15);
    for (int i = 0; i < n; ++i) {
      double a = 2 * pi * i / std::max(1, n), r = .12 + .08 * uniform(seed_, 3, static_cast<uint64_t>(i));
      Vec p{r * std::cos(a), r * std::sin(a), -depth};
      auto stolon = add("stolon", 1, {0, 0, -.04}, p, .002);
      add("tuber", stolon, p, p, .006);
    }
    d.events.push_back({{"kind", "tuber_initiation"}});
  }
  if (d.day > emerge && (d.day - emerge) % 7 == 0 && d.day < emerge + 90) {
    double angle = 2 * pi * uniform(seed_, 4, static_cast<uint64_t>(d.day)),
           depth = param("root_depth_m", .8) * std::min(1., static_cast<double>(d.day - emerge) / 90) * .7,
           spread = param("root_spread_m", .35);
    uint32_t root = 0;
    for (const auto& o : d.organs)
      if (o.type == "root" && o.parent == 0) {
        root = o.id;
        break;
      }
    add("root", root, {0, 0, -depth}, {spread * std::cos(angle), spread * std::sin(angle), -depth - .08},
        .0015);
  }
  double leafarea = 0;
  for (auto& o : d.organs) {
    double age = d.day - o.birth;
    if (o.type == "root" && o.parent == 0) {
      double f =
          std::min(1., static_cast<double>(std::max(0, d.day - emerge)) / param("root_growth_days", 90));
      o.b.z = -param("root_depth_m", crop_ == "maize" ? 1.5 : .8) * f;
    }
    if (o.type == "leaf") {
      if (enabled("leaf_removal", false) && age > param("leaf_senescence_days", 80) + 30) o.removed = true;
      double f = std::clamp(age / param("leaf_expansion_days", 12), .03, 1.);
      double senescence = param("leaf_senescence_days", 80);
      if (age > senescence) f *= std::max(.05, 1 - (age - senescence) / 30);
      leafarea += std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65 * f;
      o.mass = std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65 * f * 80;
    }
    if (o.type == "fruit" || o.type == "tuber" || o.type == "kernel") {
      double duration = param("fruit_growth_days", crop_ == "tomato" ? 59 : crop_ == "potato" ? 70 : 65);
      if (crop_ == "tomato")
        for (const auto& c : template_.value("clocks", Json::array()))
          if (c.value("id", std::string{}) == "fruit_period_de_koning") duration = clock_rate(c, t);
      o.maturity = std::min(1., o.maturity + (stress > 0 ? stress : 0) / std::max(1., duration));
      double growth = o.maturity * o.maturity * (3 - 2 * o.maturity);
      o.radius = param("fruit_radius_m", crop_ == "tomato"   ? .035
                                         : crop_ == "potato" ? .035
                                                             : .03) *
                 std::cbrt(std::max(.0001, growth));
      o.mass = param("fruit_mass_g", crop_ == "maize" ? 180 : 100) * growth;
    }
  }
  // S: explicit reduced radiation-use-efficiency source/sink budget, not calibrated TOMGRO.
  if (variant_ == "S") {
    double rad = number(env, "radiation_mj_m2_day", 15), rue = param("assimilation_rue_g_mj", 2.5),
           area = number(env, "ground_area_m2", .4);
    double absorbed = rad * area * (1 - std::exp(-.65 * leafarea / std::max(.001, area)));
    double supply = std::max(0., absorbed * rue * stress - .015 * days_.back().biomass_g);
    carbon_ += supply;
    double demand = 0;
    for (const auto& o : d.organs) demand += o.mass;
    double scale = demand > 0 ? std::min(1., carbon_ / demand) : 1;
    for (auto& o : d.organs) o.mass *= scale;
  }
  bool harvest =
      enabled("harvest", true) && d.day >= first_harvest_ && first_harvest_ > 0 &&
      (harvest_interval_ == 0 ? d.day == first_harvest_ : (d.day - first_harvest_) % harvest_interval_ == 0);
  if (harvest) {
    double amount = 0;
    for (auto& o : d.organs)
      if ((o.type == "fruit" || o.type == "tuber" || o.type == "kernel") && !o.harvested &&
          o.maturity >= .95) {
        o.harvested = true;
        amount += o.mass;
      }
    if (amount > 0) {
      cumulative_harvest_ += amount;
      d.events.push_back({{"kind", "harvest"}, {"mass_g", amount}, {"plant_terminated", false}});
    }
  }
  d.harvest_g = cumulative_harvest_;
  d.carbon_g = carbon_;
  d.biomass_g = 0;
  for (const auto& o : d.organs)
    if (!o.harvested && !o.removed) d.biomass_g += o.mass;
  d.stage = d.day < emerge                    ? "germination"
            : count < firstnode               ? "leaf_development"
            : d.day < flowerday               ? "inflorescence_visible"
            : d.harvest_g > 0                 ? "harvest"
            : maturity_ && d.day >= maturity_ ? "physiological_maturity"
                                              : "flowering_and_filling";
  if (management_ > 0 && d.day >= management_) {
    d.terminal = true;
    d.stop_reason = "management_termination";
  } else if (d.day >= safety_) {
    d.terminal = true;
    d.stop_reason = "safety_limit";
  }
  if (maturity_ && d.day == maturity_)
    d.events.push_back({{"kind", "physiological_maturity"}, {"plant_terminated", false}});
  if (d.terminal) d.events.push_back({{"kind", d.stop_reason}, {"day", d.day}});
  days_.push_back(std::move(d));
}
Json Simulation::snapshot(int day) const {
  const auto& d = at(day);
  Json organs = Json::array();
  double height = 0, area = 0;
  Json counts = Json::object();
  for (const auto& o : d.organs) {
    height = std::max(height, std::max(o.a.z, o.b.z));
    counts[o.type] = counts.value(o.type, 0) + 1;
    if (o.type == "leaf" && !o.removed) area += std::hypot(o.b.x - o.a.x, o.b.y - o.a.y) * o.width * .65;
    organs.push_back({{"id", o.id},
                      {"parent", o.parent},
                      {"type", o.type},
                      {"birth_day", o.birth},
                      {"start", vec(o.a)},
                      {"end", vec(o.b)},
                      {"radius_m", o.radius},
                      {"width_m", o.width},
                      {"mass_g", o.mass},
                      {"maturity", o.maturity},
                      {"harvested", o.harvested},
                      {"removed", o.removed}});
  }
  return {{"day", d.day},
          {"crop", crop_},
          {"variant", variant_},
          {"model",
           {{"name", variant_ == "F"   ? "anchored stochastic architecture approximation"
                     : variant_ == "S" ? "reduced radiation-use-efficiency source-sink approximation"
                                       : "botanical phytomer architecture approximation"},
            {"status", "scientific_approximation"},
            {"validated_yield_forecast", false}}},
          {"stage", d.stage},
          {"lifecycle",
           {{"terminal", d.terminal},
            {"last_day", management_ > 0 ? std::min(safety_, management_) : safety_},
            {"planned_terminal_day", management_ > 0 ? std::min(safety_, management_) : safety_},
            {"safety_max_days", safety_},
            {"physiological_maturity_day", maturity_ > 0 ? Json(maturity_) : Json(nullptr)},
            {"first_harvest_day", first_harvest_},
            {"stop_reason", d.stop_reason},
            {"definition", template_["phenology"]["lifecycle"]}}},
          {"metrics",
           {{"height_m", height},
            {"leaf_area_m2", area},
            {"leaf_count", d.leaf_count},
            {"organ_count", d.organs.size()},
            {"organ_counts", counts},
            {"biomass_g", d.biomass_g},
            {"harvest_g", d.harvest_g},
            {"thermal_time_degC_day", d.thermal_time},
            {"temperature_degC", d.temperature}}},
          {"events", d.events},
          {"organs", organs},
          {"simulated_data", true}};
}
Json Simulation::metrics() const {
  auto result = Json::array();
  for (const auto& d : days_) {
    auto j = snapshot(d.day)["metrics"];
    j["day"] = d.day;
    j["stage"] = d.stage;
    result.push_back(j);
  }
  return result;
}
Json Simulation::diagnostics() const {
  return {{"template_hash", hash128(template_.dump())},
          {"seed", seed_},
          {"variant", variant_},
          {"used_parameters", used_},
          {"template", template_},
          {"limits",
           "Uncalibrated literature-guided architecture. F uses bounded stochastic self-similar dimensions "
           "with crop anchors; B uses botanical phytomers; S adds a reduced RUE source/sink budget. Calendar "
           "lifecycle priors are scenario estimates. No validated yield forecasting."}};
}
} // namespace cropsim::sim
