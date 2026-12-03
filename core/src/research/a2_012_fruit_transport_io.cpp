#include <algorithm>
#include <cmath>
#include <limits>
#include <set>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

#include <nlohmann/json.hpp>

#include "cropsim/research/a2_012_fruit_transport.hpp"

#include "a2_012_fruit_transport_detail.hpp"

namespace cropsim::research::a2_012_fruit_transport_v1 {
namespace {
using Json = nlohmann::json;
using namespace detail;

void require_object(const Json& value, std::string_view name,
                    std::initializer_list<std::string_view> allowed) {
  if (!value.is_object()) throw std::invalid_argument(std::string(name) + " must be an object");
  for (auto it = value.begin(); it != value.end(); ++it) {
    if (std::find(allowed.begin(), allowed.end(), it.key()) == allowed.end())
      throw std::invalid_argument(std::string(name) + " has unknown member " + it.key());
  }
}

double number(const Json& value, std::string_view label) {
  if (!value.is_number()) throw std::invalid_argument(std::string(label) + " must be a JSON number");
  const auto result = value.get<double>();
  if (!std::isfinite(result)) throw std::invalid_argument(std::string(label) + " must be finite");
  return result;
}

int minute(const Json& value, std::string_view label) {
  if (!value.is_number_integer()) throw std::invalid_argument(std::string(label) + " must be a JSON integer");
  const auto result = number(value, label);
  if (result < 0 || result > std::numeric_limits<int>::max())
    throw std::invalid_argument(std::string(label) + " lies outside the supported absolute-minute range");
  return static_cast<int>(result);
}

Series read_series(const Json& value, std::string_view label) {
  require_object(value, label, {"unit", "provenance", "knots"});
  Series series{value.at("unit").get<std::string>(), value.at("provenance").get<std::string>(), {}};
  const auto& knots = value.at("knots");
  if (!knots.is_array()) throw std::invalid_argument(std::string(label) + " knots must be an array");
  for (const auto& k : knots) {
    require_object(k, label, {"minute", "value"});
    series.knots.push_back({number(k.at("minute"), label), number(k.at("value"), label)});
  }
  return series;
}

template <typename SeriesSet, typename Fields>
SeriesSet read_series_set(const Json& value, std::string_view label, const Fields& fields) {
  if (!value.is_object()) throw std::invalid_argument(std::string(label) + " must be an object");
  for (auto it = value.begin(); it != value.end(); ++it) {
    if (std::none_of(fields.begin(), fields.end(), [&](const auto& field) { return it.key() == field.name; }))
      throw std::invalid_argument(std::string(label) + " has unknown member " + it.key());
  }
  SeriesSet result;
  for (const auto& field : fields) result.*field.series = read_series(value.at(field.name), field.name);
  return result;
}

Json inventory(const Inventory& v) {
  return {{"water_g", v.water_g},
          {"retained_carbohydrate_origin_carbon_umol_c", v.retained_carbohydrate_origin_carbon_umol_c}};
}

Json transfers(const Transfers& t) {
  auto output = Json::object();
  for (const auto& field : transfer_fields) output[field.name] = t.*field.value;
  return output;
}

Json exchange(const Exchange& e) {
  return {{"per_minute", transfers(e.per_minute)},
          {"phloem_hydrostatic_mpa", e.phloem_hydrostatic_mpa},
          {"reflection", e.reflection},
          {"reflection_complement", e.reflection_complement},
          {"xylem_open", e.xylem_open},
          {"phloem_open", e.phloem_open},
          {"diffusion_open", e.diffusion_open},
          {"advection_capped", e.advection_capped},
          {"active_enabled", e.active_enabled}};
}

template <typename V, typename Fields> Json input_values(const V& values, const Fields& fields) {
  auto result = Json::object();
  for (const auto& field : fields) result[field.name] = values.*field.value;
  return result;
}

template <typename SeriesSet, typename Fields>
Json series_metadata(const SeriesSet& series, const Fields& fields) {
  auto result = Json::object();
  for (const auto& field : fields) {
    const auto& s = series.*field.series;
    result[field.name] = {{"unit", s.unit},
                          {"provenance", s.provenance},
                          {"first_minute", s.knots.front().minute},
                          {"last_minute", s.knots.back().minute},
                          {"knot_count", s.knots.size()}};
  }
  return result;
}

Json balance(const Balance& b) {
  return {{"start_minute", b.start_minute},      {"end_minute", b.end_minute},
          {"opening", inventory(b.opening)},     {"closing", inventory(b.closing)},
          {"transfers", transfers(b.transfers)}, {"residual", inventory(b.residual)}};
}

std::string_view forcing_id(Forcing f) {
  switch (f) {
  case Forcing::synthetic_piecewise_constant:
    return "synthetic-piecewise-constant";
  case Forcing::s2_sine21:
    return "s2-sine21";
  case Forcing::s2_sine25:
    return "s2-sine25";
  }
  throw std::invalid_argument("unknown fruit transport forcing");
}

Json parameter(double value, std::string_view unit, std::string_view provenance) {
  return {{"value", value}, {"unit", unit}, {"provenance", provenance}};
}

Json parameters(const Parameters& p) {
  return {
      {"vascular_area_ratio", parameter(area_ratio, "1", "[M] Supplement p. 31")},
      {"phloem_conductivity_base",
       parameter(phloem_conductivity_base, "g_water/(cm2 MPa h)", "[M] Supplement pp. 31, 34")},
      {"phloem_conductivity_multiplier",
       parameter(phloem_conductivity_multiplier, "1", "[M] Supplement p. 23")},
      {"xylem_conductivity_ratio", parameter(xylem_conductivity_ratio, "1", "[M] Supplement p. 31")},
      {"phloem_conductivity",
       parameter(lp_hour, "g_water/(cm2 MPa h)", "[D] Product of printed coefficients")},
      {"xylem_conductivity",
       parameter(lx_hour, "g_water/(cm2 MPa h)", "[D] Product of printed coefficients")},
      {"permeability", parameter(permeability_hour, "g_sucrose/(cm2 h)", "[M] Supplement pp. 31, 34")},
      {"reflection_tau", parameter(reflection_tau, "1/h2", "[M] Supplement pp. 16, 31")},
      {"q10", parameter(q10, "1", "[M] Supplement pp. 26, 31")},
      {"activity_reference_temperature", parameter(activity_reference_c, "degC", "[M] Supplement p. 26")},
      {"q10_temperature_increment", parameter(activity_q10_delta_c, "degC", "[M] Supplement p. 26")},
      {"diagnostic_degree_day_base", parameter(degree_day_base_c, "degC", "[M] Supplement p. 29")},
      {"advective_cap", parameter(advection_cap, "umol_sucrose/(g_FW min)", "[M] Supplement pp. 31-33")},
      {"sucrose_mass", parameter(342.3, "g_sucrose/mol_sucrose", "[M] Supplement pp. 31-33")},
      {"active_coefficient",
       parameter(active_coefficient, "umol_sucrose_equivalent/(g_FW min)", "[M] Supplement p. 32")},
      {"active_b",
       parameter(p.active_b, "1",
                 p.active_b > 0 ? "[M] Supplement pp. 23, 32" : "[D] Synthetic inactive control")},
      {"inner_relative_humidity", parameter(inner_humidity, "1", "[M] Supplement pp. 16, 31")},
      {"evaporation_coefficient",
       parameter(evaporation_coefficient, "g_water/(cm2 MPa min)", "[M] Supplement pp. 31, 34")},
      {"carbon_atoms_per_sucrose_equivalent",
       parameter(carbon_atoms_per_sucrose, "umol_C/umol_sucrose_equivalent",
                 "[D] C12 sucrose or one C6 glucose plus one C6 fructose")},
      {"nominal_carbon_mass",
       parameter(carbon_g_per_umol, "g_C/umol_C", "[D] Carbon-12 mass for necessary physical bound")},
  };
}

} // namespace

Request parseRequest(std::string_view utf8_json) {
  if (utf8_json.find(char{0}) != std::string_view::npos)
    throw std::invalid_argument("fruit transport JSON contains a raw NUL byte");
  std::vector<std::set<std::string>> keys;
  const auto on_parse = [&](int, Json::parse_event_t event, Json& value) {
    if (event == Json::parse_event_t::object_start) keys.emplace_back();
    if (event == Json::parse_event_t::object_end) keys.pop_back();
    if (event == Json::parse_event_t::key && !keys.back().insert(value.get<std::string>()).second)
      throw std::invalid_argument("duplicate JSON member: " + value.get<std::string>());
    return true;
  };

  try {
    const auto root = Json::parse(utf8_json.begin(), utf8_json.end(), on_parse);
    require_object(root, "request",
                   {"experiment_id", "forcing_id", "start_minute", "end_minute", "opening", "parameters",
                    "controls", "climate", "tissue"});
    if (root.at("experiment_id").get<std::string>() != experiment_id)
      throw std::invalid_argument("unsupported fruit transport experiment_id");

    Request r;
    const auto f = root.at("forcing_id").get<std::string>();
    if (f == "synthetic-piecewise-constant")
      r.forcing = Forcing::synthetic_piecewise_constant;
    else if (f == "s2-sine21")
      r.forcing = Forcing::s2_sine21;
    else if (f == "s2-sine25")
      r.forcing = Forcing::s2_sine25;
    else
      throw std::invalid_argument("unknown fruit transport forcing_id");
    r.start_minute = minute(root.at("start_minute"), "start_minute");
    r.end_minute = minute(root.at("end_minute"), "end_minute");

    const auto& opening = root.at("opening");
    constexpr std::string_view carbon_key = "retained_carbohydrate_origin_carbon_umol_c";
    require_object(opening, "opening", {"water_g", carbon_key, "provenance"});
    r.opening = {number(opening.at("water_g"), "opening water_g"),
                 number(opening.at(carbon_key), carbon_key)};
    r.opening_provenance = opening.at("provenance").get<std::string>();

    const auto& p = root.at("parameters");
    require_object(p, "parameters", {"active_b"});
    r.parameters.active_b = number(p.at("active_b"), "active_b");
    if (root.contains("controls")) {
      const auto& c = root.at("controls");
      require_object(c, "controls", {"max_step_min", "absolute_tolerance", "relative_tolerance"});
      r.controls = {number(c.at("max_step_min"), "max_step_min"),
                    number(c.at("absolute_tolerance"), "absolute_tolerance"),
                    number(c.at("relative_tolerance"), "relative_tolerance")};
    }

    if (r.forcing == Forcing::synthetic_piecewise_constant) {
      r.synthetic_climate =
          read_series_set<SyntheticClimateSeries>(root.at("climate"), "climate", climate_fields);
    } else if (root.contains("climate")) {
      throw std::invalid_argument(
          "named sine forcing disallows any external climate or saturation-pressure override");
    }
    r.tissue = read_series_set<TissueSeries>(root.at("tissue"), "tissue", tissue_fields);
    return r;
  } catch (const Json::exception& e) {
    throw std::invalid_argument(std::string("invalid fruit transport JSON: ") + e.what());
  }
}

nlohmann::json encodeResult(const Request& r, const Result& result, std::string_view input_sha256) {
  const auto& c = r.controls;
  Json output = {
      {"experiment_id", experiment_id},
      {"forcing_id", forcing_id(r.forcing)},
      {"start_minute", r.start_minute},
      {"end_minute", r.end_minute},
      {"input_sha256", input_sha256},
      {"input_sha256_encoding", "exact UTF-8 input file bytes"},
      {"controls",
       {{"max_step_min", c.max_step_min},
        {"absolute_tolerance", c.absolute_tolerance},
        {"relative_tolerance", c.relative_tolerance}}},
      {"opening_provenance", r.opening_provenance},
      {"parameters", parameters(r.parameters)},
      {"series", {{"tissue", series_metadata(r.tissue, tissue_fields)}}},
      {"metadata",
       {
           {"balance_convention",
            "[D] Water and retained carbohydrate-origin carbon are independent inventories. Respiratory "
            "losses are external carbon transfers. Respiratory water is separately prescribed."},
           {"carbon_meaning", "[D] Opening assigned carbon plus carbohydrate imports less prescribed carbon "
                              "losses, including retained carbon after internal transformations."},
           {"mass_basis", "[D] Prescribed whole-fruit fresh mass bounds water and nominal carbon mass. The "
                          "ledger contains no prediction of fresh mass, sugar concentration or dry matter."},
           {"forcing_limits", "[D] Prescribed knots are right-continuous. Integration holds a segment's left "
                              "forcing through its terminal quadrature evaluation."},
           {"activity_clock", "[D] Integrated temperature-dependent Q10 exposure from anthesis."},
           {"receiving_concentration", "[D] Clamped g sucrose per g receiving solution."},
           {"advection_basis", "[D] Binary sucrose-to-solvent-water ratio. Cap-accepted mass alone enters "
                               "the carbon ledger. Rejected sucrose remains external."},
           {"active_supply", "[D] The printed plateau assumes a clamped external hexose supply and requires "
                             "positive sap sucrose fraction."},
           {"source",
            {{"doi", "10.1093/jxb/erag331"},
             {"supplement", "S-EPMC13672990"},
             {"supplement_sha256", "622ddec15fb5bc76aadfd9b63e72980de4df28e52031cd136b727cce74a8e867"}}},
       }},
  };
  if (r.synthetic_climate) {
    output["series"]["climate"] = series_metadata(*r.synthetic_climate, climate_fields);
  } else {
    output["nominal_temperature_c"] = r.forcing == Forcing::s2_sine21 ? 21 : 25;
    output["series"]["climate"] = {
        {"temperature_c", {{"unit", "degC"}, {"provenance", "[M] Supplement pp. 23, 26 daily sine"}}},
        {"sap_sucrose_mass_fraction",
         {{"unit", "g_sucrose/g_sap"}, {"provenance", "[M] Supplement p. 26 daily sine"}}},
        {"xylem_potential_mpa", {{"unit", "MPa"}, {"provenance", "[M] Supplement p. 26 daily sine"}}},
        {"ambient_relative_humidity", {{"unit", "1"}, {"provenance", "[M] Supplement p. 26 constant 0.75"}}},
        {"saturation_vapour_pressure_pa",
         {{"unit", "Pa"}, {"provenance", "[M] Supplement pp. 36-39 water-temperature law"}}},
    };
  }
  auto units = Json::object();
  for (const auto& field : transfer_fields) units[field.name] = field.unit;
  output["transfer_amount_units"] = units;
  for (auto& [key, unit] : units.items()) {
    static_cast<void>(key);
    unit = unit.get<std::string>() + "/min";
  }
  output["transfer_rate_units"] = std::move(units);

  auto records = Json::array();
  for (const auto& record : result.records) {
    records.push_back({
        {"minute", record.minute},
        {"inputs",
         {{"climate", input_values(record.inputs.climate, climate_fields)},
          {"tissue", input_values(record.inputs.tissue, tissue_fields)}}},
        {"exchange", exchange(record.exchange)},
        {"activity_hours", record.activity_hours},
        {"degree_days", record.degree_days},
        {"inventory", inventory(record.inventory)},
        {"cumulative", transfers(record.cumulative)},
        {"residual", inventory(record.residual)},
    });
  }
  output["records"] = std::move(records);
  auto balances = Json::array();
  for (const auto& b : result.daily_and_partial_balances) balances.push_back(balance(b));
  output["daily_and_partial_balances"] = std::move(balances);
  output["whole_window"] = balance(result.whole_window);
  return output;
}

} // namespace cropsim::research::a2_012_fruit_transport_v1
