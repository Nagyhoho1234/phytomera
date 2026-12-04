#include <filesystem>
#include <fstream>
#include <iostream>

#include <CLI/CLI.hpp>

#include "cropsim/sim/simulation.hpp"
#include "cropsim/yield/wofost/io.hpp"

#include "command.hpp"
using cropsim::sim::Json;
namespace {
std::filesystem::path utf8path(const std::string& value) {
  return std::filesystem::path(std::u8string(value.begin(), value.end()));
}
struct Args {
  std::string input, out, scanner, format = "obj", paramset;
  int day = -1, lod = 0, days = -1;
  bool hash = false;
};
Args validate_args, options_args, run_args, metrics_args, mesh_args, scan_args;
CLI::Option* run_days_option = nullptr;
void input(CLI::App& a, Args& p) {
  a.add_option("input", p.input)->required();
}
cropsim::sim::Simulation load(const std::string& path, const Json& j) {
  const auto format = j.value("format", std::string{});
  if (format == "cropsim-run-2" || format == "cropsim-run-3") return cropsim::sim::Simulation::from_bundle(j);
  auto spec = j.contains("run_spec") ? j["run_spec"] : j;
  if (spec.contains("template") && (!spec.contains("run_spec_version") || spec["template"].is_string())) {
    auto text = spec["template"].get<std::string>();
    auto p = std::filesystem::path(std::u8string(text.begin(), text.end()));
    if (p.is_relative()) {
      auto parent = std::filesystem::path(std::u8string(path.begin(), path.end())).parent_path();
      auto utf8 = (parent / p).lexically_normal().u8string();
      spec["template"] = std::string(utf8.begin(), utf8.end());
    }
  }
  // Yield-coupled profiles (track C3): file references are relative to the run spec.
  const auto resolve_next_to_spec = [&](Json& holder, const char* key) {
    if (!holder.is_object() || !holder.contains(key) || !holder[key].is_string()) return;
    auto text = holder[key].get<std::string>();
    auto p = std::filesystem::path(std::u8string(text.begin(), text.end()));
    if (!p.is_relative()) return;
    auto parent = std::filesystem::path(std::u8string(path.begin(), path.end())).parent_path();
    auto utf8 = (parent / p).lexically_normal().u8string();
    holder[key] = std::string(utf8.begin(), utf8.end());
  };
  if (spec.contains("model_profile") && spec["model_profile"].is_object() &&
      spec["model_profile"].value("id", std::string{}).starts_with("yield-vanthoor-")) {
    resolve_next_to_spec(spec, "hourly_weather_file");
    if (spec.contains("yield")) resolve_next_to_spec(spec["yield"], "params");
  }
  if (spec.contains("model_profile") && spec["model_profile"].is_object() &&
      cropsim::yield::wofost::is_wofost_architecture_profile(spec["model_profile"].value("id", std::string{}))) {
    // WOFOST coupled to the architecture (track C6b)
    resolve_next_to_spec(spec, "daily_field_weather_file");
    if (spec.contains("yield")) {
      resolve_next_to_spec(spec["yield"], "params");
      resolve_next_to_spec(spec["yield"], "soil");
    }
  }
  cropsim::sim::Simulation s(spec);
  if (j.contains("last_day")) s.run_to(j["last_day"].get<int>());
  return s;
}
cropsim::sim::Simulation load(const std::string& path) {
  return load(path, cropsim::sim::read_document(path));
}
void setup_validate(CLI::App& a) {
  input(a, validate_args);
  a.add_option("--paramset", validate_args.paramset);
}
int validate(const cropsim::cli::GlobalOptions&) {
  auto j = cropsim::sim::read_document(validate_args.input);
  auto r = cropsim::sim::validate_template(j);
  if (!validate_args.paramset.empty()) {
    Json spec{{"template", validate_args.input}, {"paramset", validate_args.paramset}};
    cropsim::sim::Simulation s(spec);
    r["paramset"] = validate_args.paramset;
  }
  std::cout << r.dump(2) << '\n';
  return r["valid"].get<bool>() ? 0 : 2;
}
void setup_options(CLI::App& a) {
  input(a, options_args);
}
int options(const cropsim::cli::GlobalOptions&) {
  std::cout << cropsim::sim::options(cropsim::sim::read_document(options_args.input)).dump(2) << '\n';
  return 0;
}
void setup_run(CLI::App& a) {
  input(a, run_args);
  run_days_option = a.add_option("--days", run_args.days);
  a.add_option("--out", run_args.out);
  a.add_flag("--hash-every-day", run_args.hash);
}
int run(const cropsim::cli::GlobalOptions&) {
  const auto document = cropsim::cli::read_run_input(run_args.input);
  const auto target = run_days_option->count() ? std::optional<int>(run_args.days) : std::nullopt;
  if (const auto yield_run = cropsim::cli::try_run_yield(document, run_args.input, target, run_args.out, run_args.hash))
    return *yield_run;
  if (const auto controlled =
          cropsim::cli::try_run_w4_controlled(document, run_args.input, target, run_args.out))
    return *controlled;
  if (const auto plant = cropsim::cli::try_run_w4_plant(document, run_args.input, target, run_args.out, run_args.hash))
    return *plant;
  if (const auto w4 = cropsim::cli::try_run_w4(document, run_args.input, target, run_args.out, run_args.hash))
    return *w4;
  auto s = load(run_args.input, document);
  s.run_to(run_args.days < 0 ? s.last_day() : run_args.days);
  Json result = s.bundle();
  result["snapshot"] = s.snapshot(s.current_day());
  if (run_args.hash) {
    auto h = Json::array();
    for (int d = 0; d <= s.current_day(); ++d) h.push_back(cropsim::sim::hash128(s.snapshot(d).dump()));
    result["daily_hashes"] = h;
  }
  if (!run_args.out.empty()) cropsim::sim::write_json(utf8path(run_args.out), result);
  std::cout << result["snapshot"].dump(2) << '\n';
  return 0;
}
void setup_metrics(CLI::App& a) {
  input(a, metrics_args);
  a.add_option("--csv", metrics_args.out);
}
int metrics(const cropsim::cli::GlobalOptions&) {
  auto s = load(metrics_args.input);
  if (s.current_day() == 0) s.run_to(s.last_day());
  auto rows = s.metrics();
  if (metrics_args.out.empty())
    std::cout << rows.dump(2) << '\n';
  else {
    std::ofstream f(utf8path(metrics_args.out));
    if (!f) throw std::runtime_error("cannot write metrics CSV");
    f << "day,stage,height_m,leaf_area_m2,leaf_count,biomass_g,harvest_g,thermal_time_degC_day,dry_biomass_g,"
         "nonstructural_reserve_dry_g,total_dry_matter_g\n";
    for (const auto& r : rows)
      f << r["day"] << ',' << r["stage"].get<std::string>() << ',' << r["height_m"] << ','
        << r["leaf_area_m2"] << ',' << r["leaf_count"] << ',' << r["biomass_g"] << ',' << r["harvest_g"]
        << ',' << r["thermal_time_degC_day"] << ',' << r["dry_biomass_g"] << ','
        << r["nonstructural_reserve_dry_g"] << ',' << r["total_dry_matter_g"] << '\n';
  }
  return 0;
}
void setup_mesh(CLI::App& a) {
  input(a, mesh_args);
  a.add_option("--day", mesh_args.day)->required();
  a.add_option("--lod", mesh_args.lod);
  a.add_option("--format", mesh_args.format);
  a.add_option("--out", mesh_args.out)->required();
}
int mesh(const cropsim::cli::GlobalOptions&) {
  auto s = load(mesh_args.input);
  s.run_to(mesh_args.day);
  cropsim::sim::export_mesh(s.mesh(mesh_args.day, 0, mesh_args.lod), utf8path(mesh_args.out),
                            mesh_args.format);
  return 0;
}
void setup_scan(CLI::App& a) {
  input(a, scan_args);
  scan_args.format = "ply";
  a.add_option("--day", scan_args.day)->required();
  a.add_option("--scanner", scan_args.scanner)->required();
  a.add_option("--format", scan_args.format);
  a.add_option("--out", scan_args.out)->required();
}
int scan(const cropsim::cli::GlobalOptions&) {
  auto s = load(scan_args.input);
  s.run_to(scan_args.day);
  auto scanner = cropsim::sim::read_document(scan_args.scanner);
  auto points = cropsim::sim::scan(s.mesh(scan_args.day, 0, 2), scanner, scan_args.day,
                                   s.spec().value("seed", uint64_t{42}));
  cropsim::sim::export_points(points, utf8path(scan_args.out), scan_args.format);
  Json summary{{"point_count", points.size()}, {"simulated_data", true}};
  if (scanner.contains("observation_seed"))
    summary["effective_observation_seed"] = scanner.at("observation_seed");
  std::cout << summary.dump() << '\n';
  return 0;
}
} // namespace
CROPSIM_CLI_COMMAND("validate", setup_validate, validate);
CROPSIM_CLI_COMMAND("options", setup_options, options);
CROPSIM_CLI_COMMAND("run", setup_run, run);
CROPSIM_CLI_COMMAND("metrics", setup_metrics, metrics);
CROPSIM_CLI_COMMAND("mesh", setup_mesh, mesh);
CROPSIM_CLI_COMMAND("scan", setup_scan, scan);
