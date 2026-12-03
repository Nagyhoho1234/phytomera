#include "cropsim/research/derived_fruit_io.hpp"

#include <array>
#include <cerrno>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <initializer_list>
#include <random>
#include <system_error>
#include <utility>

#include <nlohmann/json.hpp>

#ifdef _WIN32
#include <io.h>
#include <windows.h>
#else
#include <fcntl.h>
#include <unistd.h>
#endif

namespace cropsim::research::derived_fruit {
namespace {

namespace fs = std::filesystem;
using Json = nlohmann::json;
constexpr std::size_t max_input_bytes = 4'194'304;
constexpr std::size_t max_depth = 3;

// Inspect decoded keys before inserting them. The default DOM discards duplicate
// members and its numeric values by themselves cannot distinguish zero from
// a nonzero token rounded to zero by the binary64 conversion.
class RequestDocument {
public:
  Json root;

  bool null() { throw InvalidRequest("null is not a request value"); }
  bool boolean(bool) { throw InvalidRequest("boolean is not a request value"); }
  bool binary(Json::binary_t&) { throw InvalidRequest("binary is not a request value"); }
  bool number_integer(Json::number_integer_t value) { return number_float(static_cast<double>(value), {}); }
  bool number_unsigned(Json::number_unsigned_t value) { return number_float(static_cast<double>(value), {}); }
  bool number_float(double value, const std::string& token) {
    const auto significand = std::string_view(token).substr(0, token.find_first_of("eE"));
    if (!std::isfinite(value) || (value == 0 && significand.find_first_of("123456789") != significand.npos))
      throw InvalidRequest("numeric token overflows or rounds a nonzero value to zero");
    append(value == 0 ? 0.0 : value);
    return true;
  }
  bool string(std::string& value) {
    append(std::move(value));
    return true;
  }
  bool start_object(std::size_t) { return enter(Json::object()); }
  bool start_array(std::size_t) { return enter(Json::array()); }
  bool end_object() { return leave(); }
  bool end_array() { return leave(); }
  bool key(std::string& name) {
    auto& frame = stack_[depth_ - 1];
    if (frame.node->contains(name)) throw InvalidRequest("duplicate decoded JSON key");
    frame.key = std::move(name);
    return true;
  }
  bool parse_error(std::size_t, const std::string&, const Json::exception&) {
    throw InvalidRequest("invalid UTF-8 JSON request or nonfinite numeric value");
  }

private:
  struct Frame {
    Json* node{};
    std::string key;
  };
  std::array<Frame, max_depth> stack_{};
  std::size_t depth_{};

  Json& append(Json value) {
    if (depth_ == 0) {
      root = std::move(value);
      return root;
    }
    auto& frame = stack_[depth_ - 1];
    if (frame.node->is_object()) {
      auto& child = (*frame.node)[frame.key];
      child = std::move(value);
      return child;
    }
    frame.node->push_back(std::move(value));
    return frame.node->back();
  }
  bool enter(Json value) {
    if (depth_ == max_depth) throw InvalidRequest("JSON request exceeds three nested containers");
    auto& child = append(std::move(value));
    stack_[depth_++] = Frame{&child, {}};
    return true;
  }
  bool leave() {
    --depth_;
    return true;
  }
};

void require_keys(const Json& record, std::initializer_list<std::string_view> keys, std::string_view label) {
  if (!record.is_object() || record.size() != keys.size())
    throw InvalidRequest(std::string(label) + " has missing or unknown fields");
  for (const auto key : keys) {
    if (!record.contains(key)) throw InvalidRequest(std::string(label) + " has missing or unknown fields");
  }
}

double binary64(const Json& value, std::string_view name) {
  if (!value.is_number_float()) throw InvalidRequest(std::string(name) + " must be a binary64 number");
  return value.get<double>();
}

double number(const Json& record, std::string_view name) { return binary64(record.at(name), name); }

double finite(double value) {
  if (!std::isfinite(value)) throw std::logic_error("derived-fruit JSON contains a nonfinite value");
  return value == 0 ? 0.0 : value;
}

Json encode_cumulative(const Cumulative& values) {
  return {{"accepted_sucrose_umol", finite(values.accepted_sucrose_umol)},
          {"phloem_solvent_g", finite(values.phloem_solvent_g)},
          {"xylem_solvent_g", finite(values.xylem_solvent_g)},
          {"evaporation_g", finite(values.evaporation_g)},
          {"hydrolysis_umol", finite(values.hydrolysis_umol)},
          {"repeat_construction_umol", finite(values.repeat_construction_umol)},
          {"maintenance_oxidation_umol", finite(values.maintenance_oxidation_umol)},
          {"growth_oxidation_umol", finite(values.growth_oxidation_umol)},
          {"oxygen_in_umol", finite(values.oxygen_in_umol)},
          {"carbon_dioxide_out_umol", finite(values.carbon_dioxide_out_umol)},
          {"unmet_maintenance_umol", finite(values.unmet_maintenance_umol)},
          {"unmet_construction_umol", finite(values.unmet_construction_umol)},
          {"unmet_growth_oxidation_umol", finite(values.unmet_growth_oxidation_umol)}};
}

Json encode_checkpoint(const Checkpoint& point) {
  return {{"time_min", finite(point.time_min)},
          {"sucrose_umol", finite(point.inventory.sucrose_umol)},
          {"hexose_umol", finite(point.inventory.hexose_umol)},
          {"repeat_umol", finite(point.inventory.repeat_umol)},
          {"water_g", finite(point.inventory.water_g)},
          {"dry_mass_g", finite(point.dry_mass_g)},
          {"fresh_mass_g", finite(point.fresh_mass_g)},
          {"carbon_umol", finite(point.carbon_umol)},
          {"cumulative", encode_cumulative(point.cumulative)}};
}

Json encode_rates(const std::optional<RateRecord>& rates) {
  if (!rates) return nullptr;
  const auto& r = *rates;
  return {{"accepted_sucrose_umol_per_min", finite(r.forcing.accepted_sucrose_umol_per_min)},
          {"phloem_solvent_g_per_min", finite(r.forcing.phloem_solvent_g_per_min)},
          {"xylem_solvent_g_per_min", finite(r.forcing.xylem_solvent_g_per_min)},
          {"evaporation_g_per_min", finite(r.forcing.evaporation_g_per_min)},
          {"temperature_c", finite(r.forcing.temperature_c)},
          {"hydrolysis_umol_per_min", finite(r.hydrolysis_umol_per_min)},
          {"repeat_construction_umol_per_min", finite(r.repeat_construction_umol_per_min)},
          {"maintenance_oxidation_umol_per_min", finite(r.maintenance_oxidation_umol_per_min)},
          {"growth_oxidation_umol_per_min", finite(r.growth_oxidation_umol_per_min)},
          {"oxygen_in_umol_per_min", finite(r.oxygen_in_umol_per_min)},
          {"carbon_dioxide_out_umol_per_min", finite(r.carbon_dioxide_out_umol_per_min)},
          {"unmet_maintenance_umol_per_min", finite(r.unmet_maintenance_umol_per_min)},
          {"unmet_construction_umol_per_min", finite(r.unmet_construction_umol_per_min)},
          {"unmet_growth_oxidation_umol_per_min", finite(r.unmet_growth_oxidation_umol_per_min)}};
}

Json encode_markers(const std::vector<Marker>& markers) {
  constexpr std::array names{"opening", "sample", "forcing_knot", "hexose_zero_contact", "hexose_release",
                             "horizon", "water_depleted"};
  auto values = Json::array();
  for (const auto marker : markers) values.push_back(names.at(static_cast<std::size_t>(marker)));
  return values;
}

[[noreturn]] void publication_error(const char* operation, const fs::path& path, std::errc error) {
  throw fs::filesystem_error(operation, path, std::make_error_code(error));
}

void require_physical_directory(const fs::path& path) {
#ifdef _WIN32
  const DWORD attributes = ::GetFileAttributesW(path.c_str());
  if (attributes == INVALID_FILE_ATTRIBUTES)
    throw fs::filesystem_error("cannot inspect output ancestor", path,
                               std::error_code(static_cast<int>(::GetLastError()), std::system_category()));
  if ((attributes & FILE_ATTRIBUTE_DIRECTORY) == 0 || (attributes & FILE_ATTRIBUTE_REPARSE_POINT) != 0)
#else
  if (!fs::is_directory(fs::symlink_status(path)))
#endif
    publication_error("output ancestor must be a physical directory", path, std::errc::not_a_directory);
}

void require_new_output(const fs::path& destination) {
  // Inspect components in lexical order so a link followed by ".." is still
  // rejected. A canonicalized path would silently discard that evidence.
  auto ancestor = destination.root_path();
  require_physical_directory(ancestor);
  for (const auto& component : destination.parent_path().relative_path()) {
    if (component.empty()) continue;
    ancestor /= component;
    require_physical_directory(ancestor);
  }
  if (fs::exists(fs::symlink_status(destination)))
    publication_error("output path already exists", destination, std::errc::file_exists);
}

struct StagingFile {
  fs::path path;
  std::FILE* stream{};

  ~StagingFile() {
    if (stream) std::fclose(stream);
    if (!path.empty()) {
      std::error_code ignored;
      fs::remove(path, ignored);
    }
  }
};

void stage(const fs::path& parent, StagingFile& staging) {
  std::random_device random;
  for (int attempt = 0; attempt < 16; ++attempt) {
    auto candidate = parent / (".derived-fruit-" + std::to_string(random()) + "-" + std::to_string(random()));
#ifdef _WIN32
    const int error = _wfopen_s(&staging.stream, candidate.c_str(), L"wbx");
#else
    const int descriptor = ::open(candidate.c_str(), O_WRONLY | O_CREAT | O_EXCL, 0600);
    const int error = descriptor < 0 ? errno : 0;
    if (descriptor >= 0) {
      staging.path = std::move(candidate);
      staging.stream = ::fdopen(descriptor, "wb");
      if (!staging.stream) {
        const auto open_error = std::error_code(errno, std::generic_category());
        ::close(descriptor);
        throw fs::filesystem_error("cannot open staged output stream", staging.path, open_error);
      }
      return;
    }
#endif
    if (staging.stream) {
      staging.path = std::move(candidate);
      return;
    }
    if (error != EEXIST)
      throw fs::filesystem_error("cannot create staged output", candidate,
                                 std::error_code(error, std::generic_category()));
  }
  publication_error("cannot reserve staged output", parent, std::errc::file_exists);
}

void flush_staged(StagingFile& staging, std::string_view payload) {
  auto* stream = staging.stream;
  if (std::fwrite(payload.data(), 1, payload.size(), stream) != payload.size() || std::fflush(stream) != 0)
    throw fs::filesystem_error("cannot write staged output", staging.path,
                               std::error_code(errno, std::generic_category()));
#ifdef _WIN32
  const int sync_result = _commit(_fileno(stream));
#else
  const int sync_result = ::fsync(::fileno(stream));
#endif
  if (sync_result != 0)
    throw fs::filesystem_error("cannot flush staged output", staging.path,
                               std::error_code(errno, std::generic_category()));
  staging.stream = nullptr;
  if (std::fclose(stream) != 0)
    throw fs::filesystem_error("cannot close staged output", staging.path,
                               std::error_code(errno, std::generic_category()));
}

} // namespace

Request parse_request(std::string_view source) {
  if (source.size() > max_input_bytes) throw InvalidRequest("JSON request exceeds 4194304 bytes");
  if (source.starts_with("\xEF\xBB\xBF")) throw InvalidRequest("UTF-8 BOM is not permitted");
  if (source.find('\0') != source.npos) throw InvalidRequest("raw NUL is not permitted in JSON");
  RequestDocument document;
  if (!Json::sax_parse(source.begin(), source.end(), &document)) throw InvalidRequest("invalid UTF-8 JSON request");

  const auto& root = document.root;
  require_keys(root, {"contract", "opening", "parameters", "forcing", "sample_minutes"}, "request");
  const auto& contract = root.at("contract");
  if (!contract.is_string() || std::string_view(contract.get_ref<const std::string&>()) != contract_id)
    throw InvalidRequest("contract must be derived-fruit/1");

  const auto& opening = root.at("opening");
  require_keys(opening, {"sucrose_umol", "hexose_umol", "repeat_umol", "water_g"}, "opening");
  const auto& parameters = root.at("parameters");
  require_keys(parameters, {"hydrolysis_per_min", "maintenance_umol_per_min", "construction_umol_per_min",
                            "growth_oxidation_per_repeat"}, "parameters");
  Request request;
  request.opening = {number(opening, "sucrose_umol"), number(opening, "hexose_umol"),
                     number(opening, "repeat_umol"), number(opening, "water_g")};
  request.parameters = {number(parameters, "hydrolysis_per_min"), number(parameters, "maintenance_umol_per_min"),
                        number(parameters, "construction_umol_per_min"),
                        number(parameters, "growth_oxidation_per_repeat")};

  const auto& forcing = root.at("forcing");
  if (!forcing.is_array() || forcing.empty() || forcing.size() > 1024)
    throw InvalidRequest("forcing must contain 1 to 1024 segments");
  request.forcing.reserve(forcing.size());
  for (const auto& row : forcing) {
    require_keys(row, {"end_min", "accepted_sucrose_umol_per_min", "phloem_solvent_g_per_min",
                       "xylem_solvent_g_per_min", "evaporation_g_per_min", "temperature_c"}, "forcing segment");
    request.forcing.push_back({number(row, "end_min"),
                               {number(row, "accepted_sucrose_umol_per_min"), number(row, "phloem_solvent_g_per_min"),
                                number(row, "xylem_solvent_g_per_min"), number(row, "evaporation_g_per_min"),
                                number(row, "temperature_c")}});
  }
  const auto& samples = root.at("sample_minutes");
  if (!samples.is_array() || samples.size() > 16'384)
    throw InvalidRequest("sample_minutes must be a JSON array with at most 16384 entries");
  request.sample_minutes.reserve(samples.size());
  for (const auto& time : samples) request.sample_minutes.push_back(binary64(time, "sample_minutes value"));
  validate_request(request);
  return request;
}

Request load_request(const fs::path& path) {
  std::ifstream input(path, std::ios::binary);
  if (!input) throw InvalidRequest("cannot open input file");
  std::string bytes(max_input_bytes + 1, '\0');
  input.read(bytes.data(), static_cast<std::streamsize>(bytes.size()));
  if (input.bad() || (input.fail() && !input.eof())) throw InvalidRequest("cannot read input file");
  bytes.resize(static_cast<std::size_t>(input.gcount()));
  return parse_request(bytes);
}

std::string encode_result(const Result& result) {
  auto rows = Json::array();
  for (const auto& row : result.rows) {
    auto encoded = encode_checkpoint(row.checkpoint);
    encoded["markers"] = encode_markers(row.markers);
    encoded["rates_left"] = encode_rates(row.rates_left);
    encoded["rates_right"] = encode_rates(row.rates_right);
    rows.push_back(std::move(encoded));
  }
  auto events = Json::array();
  for (const auto& event : result.event_evidence) {
    Json encoded = {{"time_min", finite(event.time_min)}, {"markers", encode_markers(event.markers)},
                    {"bracket_min", event.bracket_min}};
    if (event.exact_time_min) encoded["exact_time_min"] = *event.exact_time_min;
    events.push_back(std::move(encoded));
  }
  const Json document = {{"contract", contract_id},
                         {"status", result.status == Status::completed ? "completed" : "water_depleted"},
                         {"rows", std::move(rows)}, {"event_evidence", std::move(events)}};
  return document.dump() + '\n';
}

std::string encode_failure(const NumericalFailure& failure) {
  const Json document = {{"status", "numerical_failure"}, {"channel", failure.channel},
                         {"bracket_min", failure.bracket_min}, {"checkpoint", encode_checkpoint(failure.checkpoint)},
                         {"message", failure.what()}};
  return document.dump() + '\n';
}

void publish_result(const fs::path& path, std::string_view payload) {
  if (path.empty() || path.filename().empty())
    publication_error("output must name a new file", path, std::errc::invalid_argument);
  // Avoid fs::absolute on Windows, where it may resolve ".." before the link checks.
  const auto destination = path.is_absolute() ? path : fs::current_path() / path;
  if (!destination.is_absolute())
    publication_error("cannot determine absolute output path", path, std::errc::invalid_argument);
  require_new_output(destination);
  StagingFile staging;
  stage(destination.parent_path(), staging);
  flush_staged(staging, payload);
  require_new_output(destination);
  fs::create_hard_link(staging.path, destination);
}

} // namespace cropsim::research::derived_fruit
