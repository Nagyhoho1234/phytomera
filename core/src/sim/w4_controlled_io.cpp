#include "cropsim/sim/w4_controlled.hpp"

#include <array>
#include <bit>
#include <cstdint>
#include <initializer_list>
#include <stdexcept>
#include <string_view>
#include <utility>

#include "cropsim/foundation/build_info.hpp"
#include "w4_controlled_detail.hpp"

namespace cropsim::sim::w4_controlled_v1 {
namespace {

constexpr char scenario_format[] = "cropsim-w4-controlled-scenario-1";
constexpr char run_format[] = "cropsim-w4-controlled-run-1";
constexpr char profile_id[] = "twiggy-red-controlled-comparison";
constexpr unsigned profile_version = 1;
constexpr unsigned horizon = 80;
constexpr char base_revision[] = "b8fa660";
constexpr char base_file_sha256[] = "4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083";

[[noreturn]] void reject(const std::string& path, const char* message) {
  throw std::invalid_argument(path + ": " + message);
}

void equal_value(const Json& actual, const Json& expected, const std::string& path) {
  if (actual != expected) reject(path, "differs from the canonical controlled case");
}

void equal_record(const Json& actual, const Json& expected, const std::string& path) {
  if (actual.dump() != expected.dump()) reject(path, "differs from the canonical controlled run replay");
}

bool fields_match(const Json& value, std::initializer_list<std::string_view> fields) {
  if (!value.is_object() || value.size() != fields.size()) return false;
  for (const auto key : fields)
    if (!value.contains(key)) return false;
  return true;
}

unsigned day_index(const Json& value, const char* path) {
  if (!value.is_number_integer() || value < 0 || value > horizon)
    reject(path, "expected integer from 0 to 80");
  return value.get<unsigned>();
}

// FIPS 180-4 SHA-256 compression. This one-shot digest is for the bounded case document.
std::string sha256(std::string message) {
  constexpr std::array<std::uint32_t, 64> constants{
      0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
      0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
      0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
      0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
      0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
      0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
      0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
      0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
  std::array<std::uint32_t, 8> hash{0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
                                    0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
  const auto bits = static_cast<std::uint64_t>(message.size()) * 8;
  message.push_back(static_cast<char>(0x80));
  message.append((64 + 56 - message.size() % 64) % 64, '\0');
  for (int shift = 56; shift >= 0; shift -= 8)
    message.push_back(static_cast<char>((bits >> shift) & 0xff));

  for (std::size_t offset = 0; offset < message.size(); offset += 64) {
    std::array<std::uint32_t, 64> words{};
    for (std::size_t i = 0; i < 16; ++i)
      for (std::size_t byte = 0; byte < 4; ++byte)
        words[i] = (words[i] << 8) | static_cast<unsigned char>(message[offset + 4 * i + byte]);
    for (std::size_t i = 16; i < words.size(); ++i) {
      const auto x = words[i - 15], y = words[i - 2];
      const auto sigma0 = std::rotr(x, 7) ^ std::rotr(x, 18) ^ (x >> 3);
      const auto sigma1 = std::rotr(y, 17) ^ std::rotr(y, 19) ^ (y >> 10);
      words[i] = words[i - 16] + sigma0 + words[i - 7] + sigma1;
    }
    auto [a, b, c, d, e, f, g, h] = hash;
    for (std::size_t i = 0; i < words.size(); ++i) {
      const auto sum1 = std::rotr(e, 6) ^ std::rotr(e, 11) ^ std::rotr(e, 25);
      const auto choice = (e & f) ^ (~e & g);
      const auto t1 = h + sum1 + choice + constants[i] + words[i];
      const auto sum0 = std::rotr(a, 2) ^ std::rotr(a, 13) ^ std::rotr(a, 22);
      const auto majority = (a & b) ^ (a & c) ^ (b & c);
      h = g;
      g = f;
      f = e;
      e = d + t1;
      d = c;
      c = b;
      b = a;
      a = t1 + sum0 + majority;
    }
    const std::array working{a, b, c, d, e, f, g, h};
    for (std::size_t i = 0; i < hash.size(); ++i) hash[i] += working[i];
  }

  constexpr std::string_view hex = "0123456789abcdef";
  std::string result;
  result.reserve(64);
  for (const auto word : hash)
    for (int shift = 28; shift >= 0; shift -= 4) result.push_back(hex[(word >> shift) & 0xf]);
  return result;
}

Json canonical_provenance() {
  Json result{
      {"/parameter_set",
       {{"origin", "W4_FULL_PLANT_CONTRACT.md and W4_FULL_PLANT_ADMISSION.md"},
        {"confidence", "D"},
        {"units", "parameter set identity"},
        {"description", "S3-inspired fixed transplant under a named Twiggy Red research vector."}}},
      {"/initial",
       {{"origin", "W4_FULL_PLANT_CONTRACT.md, named initialization and reference experiment"},
        {"confidence", "D"},
        {"units", "Unit-coded fields. Modes and absorptance are dimensionless."},
        {"description", "Zero opening reserve and growth history. Unit absorptance and fixed one-sided sampling."}}}};
  for (const auto pointer : {"/case_id", "/demand_rule", "/source_rule", "/initial/subdivision_depth", "/days"})
    result[pointer] = {{"confidence", "D"},
                       {"origin", "W4_CONTROLLED_COMPARISON_CONTRACT.md v1"},
                       {"units", "see resolved parameters"},
                       {"description", pointer}};
  return result;
}

enum class Treatment { reference, shade, load };

struct Case {
  Treatment treatment;
  Operators operators;
};

Case parse_case(const Json& field) {
  if (!field.is_string()) reject("/case_id", "expected controlled case identifier");
  const auto& id = field.get_ref<const std::string&>();
  if (id.size() != 18 || !id.starts_with("CTRLPLANT-") || id[13] != '-' ||
      (id[14] != 'D' || (id[15] != '0' && id[15] != '1')) ||
      (id[16] != 'S' || (id[17] != '0' && id[17] != '1')))
    reject("/case_id", "expected one of the twelve CTRLPLANT case identifiers");
  const std::string_view label = std::string_view(id).substr(10, 3);
  Treatment treatment;
  if (label == "REF") treatment = Treatment::reference;
  else if (label == "SHA") treatment = Treatment::shade;
  else if (label == "LOD") treatment = Treatment::load;
  else reject("/case_id", "expected REF, SHA or LOD treatment");
  return {treatment, {id[15] == '0' ? DemandRule::absolute_headroom : DemandRule::daily_increment,
                      id[17] == '0' ? SourceRule::linear_beer_quantum_slope : SourceRule::patch_leaf_response}};
}

Json expected_day(unsigned day, Treatment treatment) {
  auto events = Json::array();
  if (day == 28 && treatment == Treatment::load) events.push_back({{"kind", "thin_fruit"}, {"organ_id", 34}});
  const Json beam{{"toward_light", {0.0, 0.0, 1.0}},
                  {"normal_par_umol_photons_m2_s", treatment == Treatment::shade ? 115.0 : 230.0}};
  const Json interval{{"start_hour", 0.0}, {"end_hour", 16.0}, {"beams", Json::array({beam})}};
  return {{"day", day}, {"mean_temperature_c", 21.0}, {"events", std::move(events)},
          {"intervals", Json::array({interval})}};
}

Json implementation(const Scenario& scenario) {
  auto build = Json::parse(foundation::build_info_json());
  build["nlohmann_json_version"] = std::to_string(NLOHMANN_JSON_VERSION_MAJOR) + "." +
                                   std::to_string(NLOHMANN_JSON_VERSION_MINOR) + "." +
                                   std::to_string(NLOHMANN_JSON_VERSION_PATCH);
  return {{"profile_revision", profile_version},
          {"base_revision", base_revision},
          {"base_file_sha256", base_file_sha256},
          {"hash_policy", {{"case", "sha256-nlohmann-json-compact-utf8-v1"},
                           {"biology", "xxh3-128-nlohmann-json-compact-le-bytes-v1"}}},
          {"resolved_parameters", plant::detail::resolved_parameters_json(scenario.plant_scenario())},
          {"resolved_source_parameters", detail::resolved_source_parameters()},
          {"build", std::move(build)}};
}

Json envelope(const Scenario& scenario, unsigned committed) {
  const auto& plant_scenario = scenario.plant_scenario();
  const auto operators = scenario.operators();
  return {{"format", run_format},
          {"scenario", scenario.document()},
          {"case_id", scenario.case_id()},
          {"case_sha256", scenario.case_sha256()},
          {"demand_rule", detail::demand_rule_name(operators.demand)},
          {"source_rule", detail::source_rule_name(operators.source)},
          {"subdivision_depth", plant_scenario.config.subdivision_depth},
          {"forcing_horizon", plant_scenario.days.size()},
          {"committed_day", committed},
          {"implementation", implementation(scenario)}};
}

Json diagnostics_json(const plant::DayDiagnostics& day, const SourceDiagnostics& source, SourceRule rule) {
  auto record = plant::detail::diagnostics_json(day);
  record["source_rule"] = detail::source_rule_name(rule);
  record["incident_par_mj_m2"] = source.incident_par_mj_m2;
  record["beer_intercepted_par_mj_per_plant"] = source.beer_intercepted_par_mj_per_plant;
  record["beer_model_gross_ch2o_mg"] = source.beer_model_gross_ch2o_mg;
  record["leaf_model_gross_ch2o_mg"] = source.leaf_model_gross_ch2o_mg;
  record["beer_opening_lamina_area_m2"] = source.beer_opening_lamina_area_m2;
  return record;
}

} // namespace

Scenario::Scenario(plant::Scenario base, Operators operators, std::string case_id,
                   std::string case_sha256, Json document)
    : plant_(std::move(base)), operators_(operators), case_id_(std::move(case_id)),
      case_sha256_(std::move(case_sha256)), document_(std::move(document)) {}

Scenario parse_scenario(const Json& document) {
  if (!fields_match(document, {"format", "model_profile", "parameter_set", "initial", "days", "provenance",
                               "case_id", "demand_rule", "source_rule"}))
    reject("/", "expected the nine controlled scenario fields");
  equal_value(document.at("format"), scenario_format, "/format");
  equal_value(document.at("model_profile"), Json{{"id", profile_id}, {"version", profile_version}}, "/model_profile");
  if (!document.at("model_profile").at("version").is_number_integer())
    reject("/model_profile/version", "expected integer version");
  equal_value(document.at("parameter_set"), "twiggy35-inventory-v1", "/parameter_set");
  const auto [treatment, operators] = parse_case(document.at("case_id"));
  equal_value(document.at("demand_rule"), detail::demand_rule_name(operators.demand), "/demand_rule");
  equal_value(document.at("source_rule"), detail::source_rule_name(operators.source), "/source_rule");
  const auto& initial = document.at("initial");
  const auto depth = day_index(initial.at("subdivision_depth"), "/initial/subdivision_depth");
  if (depth != 1 && depth != 4 && depth != 5)
    reject("/initial/subdivision_depth", "only canonical depths 1, 4 and 5 are allowed");
  equal_value(initial,
              Json{{"reserve_ch2o_mg", 0.0}, {"relative_growth_rates_per_day", {0.0, 0.0, 0.0, 0.0, 0.0}},
                   {"subdivision_depth", depth}, {"light_mode", "geometry-resolved-direct"}, {"par_absorptance", 1.0}},
              "/initial");
  equal_value(document.at("provenance"), canonical_provenance(), "/provenance");
  const auto& days = document.at("days");
  if (!days.is_array() || days.size() != horizon) reject("/days", "expected all 80 canonical days");
  for (unsigned i = 0; i < horizon; ++i) equal_value(days.at(i), expected_day(i + 1, treatment), "/days/" + std::to_string(i));

  const auto digest = sha256(document.dump());
  auto base = document;
  base["format"] = "cropsim-w4-plant-scenario-1";
  base["model_profile"]["id"] = "twiggy-red-determinate-inventory";
  for (const auto selector : {"case_id", "demand_rule", "source_rule"}) {
    base.erase(selector);
    base["provenance"].erase("/" + std::string(selector));
  }
  return Scenario(plant::parse_scenario(base), operators, document.at("case_id").get<std::string>(),
                  digest, document);
}

Json make_bundle(const Scenario& scenario, const RunResult& result) {
  const auto& plant_result = result.plant;
  if (plant_result.snapshots.empty() || plant_result.snapshots.front().day != 0 ||
      plant_result.snapshots.size() - 1 != plant_result.days.size() ||
      plant_result.snapshots.back().day != plant_result.days.size() ||
      plant_result.days.size() != result.source_days.size() || plant_result.days.size() > horizon)
    reject("/snapshots", "expected a committed controlled prefix");

  auto bundle = envelope(scenario, plant_result.snapshots.back().day);
  auto snapshots = Json::array();
  auto hashes = Json::array();
  for (const auto& state : plant_result.snapshots) {
    auto snapshot = plant::detail::state_json(state);
    hashes.push_back(hash128(snapshot.dump()));
    snapshots.push_back(std::move(snapshot));
  }
  auto days = Json::array();
  for (std::size_t i = 0; i < plant_result.days.size(); ++i)
    days.push_back(diagnostics_json(plant_result.days[i], result.source_days[i], scenario.operators().source));
  bundle["closing_state"] = snapshots.back();
  bundle["snapshots"] = std::move(snapshots);
  bundle["daily_hashes"] = std::move(hashes);
  bundle["days"] = std::move(days);
  return bundle;
}

RunResult resume_to(const Json& bundle, unsigned target_day) {
  if (!fields_match(bundle, {"format", "scenario", "case_id", "case_sha256", "demand_rule", "source_rule",
                             "subdivision_depth", "forcing_horizon", "committed_day", "implementation",
                             "closing_state", "snapshots", "days", "daily_hashes"}))
    reject("/", "unexpected controlled run fields");
  equal_value(bundle.at("format"), run_format, "/format");
  const auto committed = day_index(bundle.at("committed_day"), "/committed_day");
  if (target_day < committed || target_day > horizon)
    reject("/committed_day", "require committed day <= target <= forcing horizon");
  const auto scenario = parse_scenario(bundle.at("scenario"));
  const auto metadata = envelope(scenario, committed);
  for (const auto field : {"case_id", "case_sha256", "demand_rule", "source_rule", "subdivision_depth",
                           "forcing_horizon", "implementation"})
    equal_record(bundle.at(field), metadata.at(field), "/" + std::string(field));

  const auto& snapshots = bundle.at("snapshots");
  const auto& days = bundle.at("days");
  const auto& hashes = bundle.at("daily_hashes");
  if (!snapshots.is_array() || snapshots.size() != committed + 1 ||
      !days.is_array() || days.size() != committed ||
      !hashes.is_array() || hashes.size() != committed + 1)
    reject("/committed_day", "snapshots, days or daily hashes do not match the committed prefix length");
  return detail::run_checked(scenario, target_day,
      [&](const plant::State& state, const plant::DayDiagnostics* diagnostic, const SourceDiagnostics* source) {
        const auto day = state.day;
        if (day > committed) return;
        const auto index = "/" + std::to_string(day);
        const auto snapshot = plant::detail::state_json(state);
        equal_record(snapshots.at(day), snapshot, "/snapshots" + index);
        equal_record(hashes.at(day), Json(hash128(snapshot.dump())), "/daily_hashes" + index);
        if (diagnostic) {
          const auto record = diagnostics_json(*diagnostic, *source, scenario.operators().source);
          equal_record(days.at(day - 1), record, "/days/" + std::to_string(day - 1));
        }
        if (day == committed) equal_record(bundle.at("closing_state"), snapshot, "/closing_state");
      });
}

} // namespace cropsim::sim::w4_controlled_v1
