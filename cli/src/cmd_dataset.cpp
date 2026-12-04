// `cropsim dataset CONFIG`: synthetic labelled LiDAR dataset (Track A, milestones A1/A2).
// Decision [D]: native subcommand rather than a Python driver. One Simulation per (crop, variant, scenario,
// seed) series is stepped once and every requested day is scanned from it, which a process-per-sample driver
// could not do without re-running the plant 10^4 times. Series run on a worker pool; results are collected by
// series index so the manifest is byte-identical for any worker count.
#include <atomic>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <mutex>
#include <thread>

#include <CLI/CLI.hpp>

#include "cropsim/observe/scanner.hpp"
#include "cropsim/sim/simulation.hpp"

#include "command.hpp"
namespace {
using cropsim::sim::Json;
namespace fs = std::filesystem;

struct Args {
  std::string config, out, source_commit;
  unsigned workers = 0;
  int max_series = -1;
  bool quiet = false;
};
Args args;

fs::path utf8path(const std::string& value) {
  return fs::path(std::u8string(value.begin(), value.end()));
}
std::string utf8string(const fs::path& p) {
  const auto u = p.generic_u8string();
  return std::string(u.begin(), u.end());
}

struct Scenario {
  std::string id;
  Json environment, scenario;
  std::vector<std::string> variants;  // empty = every variant; else only these (D4: no duplicate clouds)
};
struct Crop {
  std::string id, template_path, paramset;
  std::vector<int> days;                  // days since sowing
  std::vector<int> days_since_emergence;  // scanned at emergence_day + k (dense early window, D4)
  int model_version = 0;                  // dataset_version >= 2: pinned model profile version (>= 2); 0 = current
};
struct Series {
  size_t index = 0;
  const Crop* crop = nullptr;
  std::string variant;
  const Scenario* scenario = nullptr;
  uint64_t seed = 0;
  std::string split;
};
struct Config {
  std::string name = "cropsim-lidar";
  std::vector<std::string> formats{"ply"};
  std::vector<Crop> crops;
  std::vector<std::string> variants{"B"};
  std::vector<Scenario> scenarios;
  std::vector<uint64_t> seeds;
  std::vector<Json> scanners;
  std::vector<std::string> scanner_ids;
  double train = .7, val = .15, test = .15;
  std::string salt = "cropsim-lidar-v1";
  unsigned workers = 16;
  bool versioned_models = false;  // dataset_version >= 2: versioned run spec, model profile >= 2 (never the frozen v1 models)
  bool deduplicate = false;  // D4: drop samples whose cloud bytes equal an earlier sample (default on for version 2)
};

std::string pad(int v, int width) {
  auto s = std::to_string(v);
  return std::string(s.size() < static_cast<size_t>(width) ? width - s.size() : 0, '0') + s;
}

Config parse_config(const Json& doc, const fs::path& base) {
  Config c;
  // Version 2 adds per-scenario variant filters, days_since_emergence and the A5.2/A5.3 scanner keys; a version 1
  // config is accepted unchanged and produces the same files as before (new scanner keys default to off).
  const int version = doc.value("dataset_version", 0);
  if (version != 1 && version != 2) throw std::invalid_argument("dataset_version must be 1 or 2");
  c.name = doc.value("name", c.name);
  c.versioned_models = version >= 2;
  if (doc.contains("formats")) c.formats = doc.at("formats").get<std::vector<std::string>>();
  for (const auto& f : c.formats)
    if (f != "ply" && f != "laz") throw std::invalid_argument("formats must be ply and/or laz: " + f);
  for (const auto& j : doc.at("crops")) {
    Crop crop;
    crop.id = j.at("id").get<std::string>();
    auto t = utf8path(j.at("template").get<std::string>());
    if (t.is_relative()) t = base / t;
    crop.template_path = utf8string(t.lexically_normal());
    crop.paramset = j.value("paramset", std::string{});
    crop.model_version = j.value("model_version", 0);
    if (version >= 2 && crop.model_version != 0 && crop.model_version < 2)
      throw std::invalid_argument("crop " + crop.id + ": dataset_version 2 requires model_version >= 2 (v1 plant models are not allowed)");
    if (version < 2 && crop.model_version != 0)
      throw std::invalid_argument("crop " + crop.id + ": model_version needs dataset_version 2");
    crop.days = j.value("days", std::vector<int>{});
    if (j.contains("days_since_emergence")) {
      const auto& e = j.at("days_since_emergence");
      if (e.is_array()) {
        crop.days_since_emergence = e.get<std::vector<int>>();
      } else {
        for (int k = e.at("from").get<int>(); k <= e.at("to").get<int>(); k += e.value("step", 1)) crop.days_since_emergence.push_back(k);
      }
    }
    if (crop.days.empty() && crop.days_since_emergence.empty())
      throw std::invalid_argument("crop " + crop.id + ": days or days_since_emergence is required");
    c.crops.push_back(crop);
  }
  if (doc.contains("variants")) c.variants = doc.at("variants").get<std::vector<std::string>>();
  for (const auto& j : doc.at("scenarios"))
    c.scenarios.push_back({j.at("id").get<std::string>(), j.value("environment", Json::object()),
                           j.value("scenario", Json::object()), j.value("variants", std::vector<std::string>{})});
  const auto& s = doc.at("seeds");
  if (s.is_array()) {
    c.seeds = s.get<std::vector<uint64_t>>();
  } else {
    const auto start = s.at("start").get<uint64_t>();
    for (uint64_t i = 0; i < s.at("count").get<uint64_t>(); ++i) c.seeds.push_back(start + i);
  }
  for (const auto& j : doc.at("scanners")) {
    const auto resolved = cropsim::observe::resolve_scanner(j);  // validates keys early
    c.scanner_ids.push_back(j.value("id", resolved.at("profile").get<std::string>()));
    c.scanners.push_back(j);
  }
  if (doc.contains("split")) {
    const auto& sp = doc.at("split");
    c.train = sp.value("train", c.train);
    c.val = sp.value("val", c.val);
    c.test = sp.value("test", c.test);
    c.salt = sp.value("salt", c.salt);
  }
  if (std::abs(c.train + c.val + c.test - 1.0) > 1e-9) throw std::invalid_argument("split fractions must sum to 1");
  c.workers = doc.value("workers", c.workers);
  c.deduplicate = doc.value("deduplicate", version >= 2);
  if (c.crops.empty() || c.scenarios.empty() || c.seeds.empty() || c.scanners.empty() || c.variants.empty())
    throw std::invalid_argument("crops, scenarios, seeds, scanners and variants must be non-empty");
  return c;
}

std::string split_of(const Config& c, uint64_t seed) {
  const std::string key = c.salt + ":" + std::to_string(seed);
  const auto h = cropsim::observe::sha256(key.data(), key.size());
  const uint32_t v = static_cast<uint32_t>(h[0]) << 24 | static_cast<uint32_t>(h[1]) << 16 | static_cast<uint32_t>(h[2]) << 8 | h[3];
  const double u = static_cast<double>(v) / 4294967296.0;
  return u < c.train ? "train" : u < c.train + c.val ? "val" : "test";
}

uint64_t observation_seed(uint64_t seed, const std::string& scanner, int day) {
  const std::string key = "obs:" + std::to_string(seed) + ":" + scanner + ":" + std::to_string(day);
  const auto h = cropsim::observe::sha256(key.data(), key.size());
  uint64_t v = 0;
  for (int i = 0; i < 8; ++i) v = v << 8 | h[static_cast<size_t>(i)];
  return v;
}

std::string hex128(const std::array<uint8_t, 16>& h) {
  static const char* d = "0123456789abcdef";
  std::string s;
  for (auto b : h) {
    s += d[b >> 4];
    s += d[b & 15];
  }
  return s;
}

struct SeriesResult {
  std::vector<Json> samples;
  std::vector<Json> skipped;
  std::string error;
};

SeriesResult run_series(const Config& cfg, const Series& s, const fs::path& out) {
  SeriesResult result;
  try {
    Json spec{{"template", s.crop->template_path}, {"variant", s.variant}, {"seed", s.seed}};
    // Dataset version >= 2 must run the current (model version >= 2) plant models: a versioned run spec selects the
    // current profile of the variant; without it the frozen version 1 baseline would run (diagnosis F1).
    if (cfg.versioned_models) {
      spec["run_spec_version"] = 1;
      static const std::map<std::string, std::string> profile_of{{"F", "fractal-anchored"}, {"B", "botanical"}, {"S", "reduced-dm"}};
      if (s.crop->model_version >= 2) {
        const auto it = profile_of.find(s.variant);
        if (it == profile_of.end()) throw std::invalid_argument("no model profile for variant " + s.variant);
        spec["model_profile"] = {{"id", it->second}, {"version", s.crop->model_version}};
      }
    }
    if (!s.crop->paramset.empty()) spec["paramset"] = s.crop->paramset;
    if (!s.scenario->environment.empty()) spec["environment"] = s.scenario->environment;
    if (!s.scenario->scenario.empty()) spec["scenario"] = s.scenario->scenario;
    cropsim::sim::Simulation sim(spec);
    Json model{{"run_spec_version", sim.spec().value("run_spec_version", 0)},
               {"profile", sim.spec().contains("model_profile") ? sim.spec().at("model_profile").at("id") : Json("unversioned-v1")},
               {"version", sim.spec().contains("model_profile") ? sim.spec().at("model_profile").at("version").get<int>() : 1}};
    if (cfg.versioned_models && model.at("version").get<int>() < 2)
      throw std::runtime_error("dataset_version 2 resolved a version 1 plant model; refusing to generate");
    std::vector<int> days = s.crop->days;
    if (!s.crop->days_since_emergence.empty()) {
      // Find the emergence day of this very run by stepping day by day (run_to is incremental), then add the
      // requested offsets. A run that never emerges within the safety limit contributes no emergence-relative days.
      int emergence = 0;
      for (int day = 1; day <= sim.last_day(); ++day) {
        sim.run_to(day);
        if (sim.at(day).emergence_day > 0) {
          emergence = sim.at(day).emergence_day;
          break;
        }
      }
      if (emergence > 0)
        for (int k : s.crop->days_since_emergence) days.push_back(emergence + k);
    }
    std::sort(days.begin(), days.end());
    days.erase(std::unique(days.begin(), days.end()), days.end());
    for (int day : days) {
      if (day > sim.last_day()) {
        result.skipped.push_back({{"crop", s.crop->id}, {"variant", s.variant}, {"scenario", s.scenario->id},
                                  {"seed", s.seed}, {"day", day}, {"reason", "beyond the model's numerical safety limit"}});
        continue;
      }
      sim.run_to(day);
      const auto& d = sim.at(day);
      const auto mesh = sim.mesh(day, 0, 2);
      // Ground truth from committed organ state.
      Json counts = Json::object();
      double leaf_area = 0, height = 0, fruit_mass = 0;
      for (const auto& o : d.organs) {
        if (o.harvested || o.removed) continue;
        counts[o.type] = counts.value(o.type, 0) + 1;
        height = std::max(height, std::max(o.a.z, o.b.z));
        if (o.type == "leaf") leaf_area += o.area;
        if (o.type == "fruit" || o.type == "ear" || o.type == "tuber") fruit_mass += o.mass;
      }
      const std::string state_hash = hex128(cropsim::sim::hash128(sim.snapshot(day).dump()));
      for (size_t k = 0; k < cfg.scanners.size(); ++k) {
        const std::string& sid = cfg.scanner_ids[k];
        const uint64_t oseed = observation_seed(s.seed, sid, day);
        auto scan = cropsim::observe::scan(mesh, cfg.scanners[k], day, oseed);
        const std::string id = s.crop->id + "_" + s.variant + "_" + s.scenario->id + "_s" + std::to_string(s.seed) +
                               "_d" + pad(day, 3) + "_" + sid;
        const fs::path dir = fs::path(s.split) / s.crop->id;
        fs::create_directories(out / dir);
        Json files = Json::array();
        for (const auto& f : cfg.formats) {
          const fs::path rel = dir / (id + "." + f);
          const fs::path full = out / rel;
          if (f == "ply")
            cropsim::observe::write_ply_binary(
                scan.points, full, "CropSim simulated labelled cloud; Z-up metres; local frame; simulated_data=true");
          else
            cropsim::sim::export_points(scan.points, full, "laz");
          files.push_back({{"path", utf8string(rel)}, {"sha256", cropsim::observe::sha256_file(full)},
                           {"bytes", fs::file_size(full)}});
        }
        Json truth{{"organ_counts", counts},
                   {"visible_organ_count", mesh.organ_classes.size()},
                   {"leaf_area_m2", leaf_area},
                   {"plant_height_m", height},
                   {"fruit_count", counts.value("fruit", 0)},
                   {"ear_count", counts.value("ear", 0)},
                   {"tuber_count", counts.value("tuber", 0)},
                   {"fruit_or_storage_organ_fresh_mass_g", fruit_mass},
                   {"emergence_day", d.emergence_day},
                   {"days_since_emergence", day - d.emergence_day},
                   {"leaf_count_model", d.leaf_count},
                   {"biomass_g", d.biomass_g},
                   {"harvest_g", d.harvest_g},
                   {"stage", d.stage}};
        Json sample{{"id", id},
                    {"simulated_data", true},
                {"license", "CC-BY-4.0"},
                {"copyright", "Copyright 2026 Fehér Zsolt Zoltán"},
                    {"split", s.split},
                    {"crop", s.crop->id},
                    {"variant", s.variant},
                    {"scenario", {{"id", s.scenario->id}, {"environment", s.scenario->environment}, {"scenario", s.scenario->scenario}}},
                    {"paramset", s.crop->paramset},
                    {"model", model},
                    {"day", day},
                    {"biological_seed", s.seed},
                    {"observation_seed", oseed},
                    {"state_hash_128", state_hash},
                    {"scanner", {{"id", sid}, {"profile", scan.report.at("profile")}}},
                    {"scan_report", scan.report},
                    {"ground_truth", truth},
                    {"label_classes", {{"0", "soil"}, {"1", "stem"}, {"2", "leaf"}, {"3", "root"}, {"4", "flower"},
                                       {"5", "fruit"}, {"6", "tuber"}, {"7", "kernel"}, {"8", "ear"}, {"9", "stolon"},
                                       {"10", "seed"}, {"11", "cotyledon"}, {"12", "tassel"}, {"13", "coleoptile"},
                                       {"14", "inflorescence"}, {"15", "mother_tuber"}, {"16", "petiole"},
                                       {"17", "rachis"}, {"18", "support_pole"}, {"19", "pot_rim"}}},
                    {"part_class_note", "16 petiole and 17 rachis keep the leaf organ_id (instance) and appear only when "
                                        "scan_report.params.part_labels is true (tomato); blades stay 2. 18 support_pole and "
                                        "19 pot_rim use reserved organ_ids 4000000002 and 4000000001."},
                    {"point_attributes", "x y z (m, Z-up), intensity, organ_id (instance; 0 = soil), organ_class (semantic), day"},
                    {"files", files},
                    {"limits", "Virtual literature-driven plant; not an observation, calibration or yield forecast. "
                               "Scanner parameters carry provenance flags in scan_report.provenance."}};
        const fs::path jrel = dir / (id + ".json");
        {
          std::ofstream f(out / jrel, std::ios::binary);
          if (!f) throw std::runtime_error("cannot write sample JSON");
          f << sample.dump(1) << '\n';
        }
        result.samples.push_back({{"id", id}, {"split", s.split}, {"crop", s.crop->id}, {"variant", s.variant},
                                  {"scenario", s.scenario->id}, {"seed", s.seed}, {"day", day}, {"scanner", sid},
                                  {"model_version", model.at("version")},
                                  {"days_since_emergence", day - d.emergence_day},
                                  {"points", scan.points.size()}, {"state_hash_128", state_hash},
                                  {"json", utf8string(jrel)}, {"json_sha256", cropsim::observe::sha256_file(out / jrel)},
                                  {"files", files}});
      }
    }
  } catch (const std::exception& e) {
    result.error = e.what();
  }
  return result;
}

void setup(CLI::App& a) {
  a.add_option("config", args.config)->required();
  a.add_option("--out", args.out)->required();
  a.add_option("--workers", args.workers, "worker threads (capped at 64)");
  a.add_option("--source-commit", args.source_commit, "git commit of the plant-model source tree, recorded in the manifest");
  a.add_option("--max-series", args.max_series, "debug: run only the first N series");
  a.add_flag("--quiet", args.quiet);
}

int dataset(const cropsim::cli::GlobalOptions& global) {
  const auto started = std::chrono::steady_clock::now();
  const fs::path config_path = utf8path(args.config);
  Json doc;
  try {
    doc = cropsim::sim::read_document(args.config);
  } catch (const std::exception& e) {
    std::cerr << "dataset: cannot read config: " << e.what() << '\n';
    return cropsim::cli::exit_code::io;
  }
  Config cfg;
  try {
    cfg = parse_config(doc, config_path.parent_path());
  } catch (const std::exception& e) {
    std::cerr << "dataset: invalid config: " << e.what() << '\n';
    return cropsim::cli::exit_code::validation;
  }
  const fs::path out = utf8path(args.out);
  fs::create_directories(out);
  std::vector<Series> series;
  for (const auto& crop : cfg.crops)
    for (const auto& variant : cfg.variants)
      for (const auto& scenario : cfg.scenarios) {
        if (!scenario.variants.empty() && std::find(scenario.variants.begin(), scenario.variants.end(), variant) == scenario.variants.end())
          continue;  // D4: this scenario only differentiates the listed variants
        for (uint64_t seed : cfg.seeds) {
          Series s;
          s.index = series.size();
          s.crop = &crop;
          s.variant = variant;
          s.scenario = &scenario;
          s.seed = seed;
          s.split = split_of(cfg, seed);
          series.push_back(s);
        }
      }
  if (args.max_series >= 0 && static_cast<size_t>(args.max_series) < series.size()) series.resize(static_cast<size_t>(args.max_series));
  unsigned workers = args.workers ? args.workers : global.threads ? global.threads : cfg.workers;
  workers = std::clamp(workers, 1u, 64u);
  workers = std::min<unsigned>(workers, static_cast<unsigned>(series.size()));
  std::vector<SeriesResult> results(series.size());
  std::atomic<size_t> next{0}, done{0};
  std::mutex log;
  auto work = [&] {
    for (;;) {
      const size_t i = next.fetch_add(1);
      if (i >= series.size()) return;
      results[i] = run_series(cfg, series[i], out);
      const size_t n = ++done;
      if (!args.quiet && (n % 10 == 0 || n == series.size())) {
        std::lock_guard<std::mutex> lock(log);
        std::cerr << "dataset: " << n << '/' << series.size() << " series\n";
      }
    }
  };
  std::vector<std::thread> pool;
  for (unsigned t = 0; t < workers; ++t) pool.emplace_back(work);
  for (auto& t : pool) t.join();

  Json samples = Json::array(), skipped = Json::array(), failures = Json::array(), deduplicated = Json::array();
  std::map<std::string, std::string> seen;  // content sha256 -> first sample id
  std::map<std::string, size_t> by_split, by_crop, by_scanner, by_model;
  uint64_t points = 0;
  for (size_t i = 0; i < results.size(); ++i) {
    if (!results[i].error.empty()) {
      failures.push_back({{"crop", series[i].crop->id}, {"variant", series[i].variant}, {"scenario", series[i].scenario->id},
                          {"seed", series[i].seed}, {"error", results[i].error}});
      continue;
    }
    for (auto& s : results[i].samples) {
      if (cfg.deduplicate) {
        // D4: identical cloud content (same plant geometry, scanner, day and observation seed in two variants or
        // scenarios) is kept once, in series order, so the manifest is identical for any worker count.
        const std::string key = s["files"][0]["sha256"].get<std::string>();
        const auto first = seen.find(key);
        if (first != seen.end()) {
          for (const auto& f : s["files"]) fs::remove(out / utf8path(f["path"].get<std::string>()));
          fs::remove(out / utf8path(s["json"].get<std::string>()));
          deduplicated.push_back({{"id", s["id"]}, {"duplicate_of", first->second}, {"sha256", key}});
          continue;
        }
        seen.emplace(key, s["id"].get<std::string>());
      }
      ++by_split[s["split"].get<std::string>()];
      ++by_crop[s["crop"].get<std::string>()];
      ++by_scanner[s["scanner"].get<std::string>()];
      ++by_model["v" + std::to_string(s["model_version"].get<int>())];
      points += s["points"].get<uint64_t>();
      samples.push_back(std::move(s));
    }
    for (auto& s : results[i].skipped) skipped.push_back(std::move(s));
  }
  Json manifest{{"format", "cropsim-dataset-manifest-1"},
                {"name", cfg.name},
                {"simulated_data", true},
                {"config_sha256", cropsim::observe::sha256_hex(doc.dump().data(), doc.dump().size())},
                {"config", doc},
                {"generator", {{"source_commit", args.source_commit.empty() ? Json(nullptr) : Json(args.source_commit)}}},
                {"split_rule", {{"by", "biological seed"}, {"salt", cfg.salt}, {"train", cfg.train}, {"val", cfg.val}, {"test", cfg.test},
                                {"method", "u = first 32 bits of SHA-256(salt:seed) / 2^32; train if u<train, val if u<train+val, else test"}}},
                {"sample_count", samples.size()},
                {"total_points", points},
                {"samples_by_split", by_split},
                {"samples_by_crop", by_crop},
                {"samples_by_scanner", by_scanner},
                {"model_versions", {{"dataset_requires_model_version_at_least", cfg.versioned_models ? 2 : 1},
                                    {"samples_by_model_version", by_model}}},
                {"deduplicated_count", deduplicated.size()},
                {"deduplicated", deduplicated},
                {"skipped", skipped},
                {"failed_series", failures},
                {"samples", samples}};
  {
    std::ofstream f(out / "manifest.json", std::ios::binary);
    if (!f) {
      std::cerr << "dataset: cannot write manifest\n";
      return cropsim::cli::exit_code::io;
    }
    f << manifest.dump(1) << '\n';
  }
  const double seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - started).count();
  Json summary{{"samples", samples.size()}, {"series", series.size()}, {"failed_series", failures.size()},
               {"skipped_days", skipped.size()}, {"total_points", points}, {"workers", workers}, {"seconds", seconds},
               {"samples_by_split", by_split}, {"samples_by_crop", by_crop}};
  std::cout << summary.dump() << '\n';
  if (!failures.empty()) {
    for (const auto& f : failures) std::cerr << "dataset: series failed: " << f.dump() << '\n';
    return cropsim::cli::exit_code::runtime;
  }
  return cropsim::cli::exit_code::ok;
}
}  // namespace
CROPSIM_CLI_COMMAND("dataset", setup, dataset);
