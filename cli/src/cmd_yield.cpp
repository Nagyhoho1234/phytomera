// `cropsim run` dispatch for model profile "yield-vanthoor" (yield model Y, standalone coupling).
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>

#include <nlohmann/json.hpp>

#include "cropsim/sim/simulation.hpp"
#include "cropsim/yield/io.hpp"
#include "cropsim/yield/wofost/io.hpp"

#include "command.hpp"

namespace cropsim::cli {
namespace {

using Json = nlohmann::json;

std::filesystem::path u8(const std::string& s) { return std::filesystem::path(std::u8string(s.begin(), s.end())); }

std::string resolve(const std::string& spec_path, const std::string& rel) {
  auto p = u8(rel);
  if (p.is_relative()) p = (u8(spec_path).parent_path() / p).lexically_normal();
  const auto s = p.u8string();
  return std::string(s.begin(), s.end());
}

const Json& spec_of(const Json& document) { return document.contains("run_spec") ? document.at("run_spec") : document; }

}  // namespace

std::optional<int> try_run_yield(const Json& document, const std::string& input, std::optional<int> target,
                                 const std::string& output, bool hashes) {
  if (!document.is_object()) return std::nullopt;
  const Json& spec = spec_of(document);
  if (!spec.is_object() || !spec.contains("model_profile") || !spec.at("model_profile").is_object()) return std::nullopt;
  const auto& profile = spec.at("model_profile");
  if (profile.contains("id") && profile.at("id").is_string() &&
      cropsim::yield::wofost::is_wofost_profile(profile.at("id").get<std::string>())) {
    // WOFOST 7.2 standalone (C6a): yield-wofost-potato | yield-wofost-maize
    try {
      auto run = cropsim::yield::wofost::run_spec(document, input, target);
      Json daily_hashes = Json::array();
      if (hashes)
        for (const auto& f : run.bundle.at("yield")) daily_hashes.push_back(cropsim::sim::hash128(f.dump()));
      if (hashes) run.bundle["daily_hashes"] = daily_hashes;
      if (!output.empty()) {
        write_w4_bundle_atomically(output, run.bundle.dump(2));
        auto csv = u8(output);
        csv.replace_extension(".csv");
        std::ofstream f(csv, std::ios::binary);
        if (!f) throw std::runtime_error("cannot write " + csv.string());
        f << run.csv;
      }
      std::cout << run.bundle.at("closing_frame").dump(2) << '\n' << std::flush;
      return std::cout ? exit_code::ok : exit_code::io;
    } catch (const Json::exception& error) {
      std::fprintf(stderr, "error: %s: %s\n", input.c_str(), error.what());
      return exit_code::validation;
    } catch (const std::invalid_argument& error) {
      std::fprintf(stderr, "error: %s: %s\n", input.c_str(), error.what());
      return exit_code::validation;
    } catch (const std::exception& error) {
      std::fprintf(stderr, "error: %s: %s\n", input.c_str(), error.what());
      return exit_code::runtime;
    }
  }
  if (!profile.contains("id") || profile.at("id") != "yield-vanthoor") return std::nullopt;
  namespace Y = cropsim::yield;
  try {
    if (!spec.contains("yield") || !spec.at("yield").is_object())
      throw std::invalid_argument("yield-vanthoor run spec needs a 'yield' object");
    const auto& y = spec.at("yield");
    if (y.value("coupling", std::string("standalone")) != "standalone")
      throw std::invalid_argument("yield.coupling must be 'standalone' (3D coupling is track C3)");
    if (!y.contains("params")) throw std::invalid_argument("yield.params (parameter YAML path) is required");
    if (!spec.contains("hourly_weather_file")) throw std::invalid_argument("hourly_weather_file is required");
    const auto loaded = Y::load_params(resolve(input, y.at("params").get<std::string>()));
    auto forcing = Y::read_forcing_csv(resolve(input, spec.at("hourly_weather_file").get<std::string>()));
    if (y.contains("cycle_forcing")) forcing.cycle = y.at("cycle_forcing").get<bool>();
    Y::RunOptions opt;
    opt.n_plants = y.value("n_plants_m2", 0.0);
    opt.lai_max = y.value("lai_max", 0.0);
    opt.dt_s = y.value("dt_s", 0.0);
    if (y.contains("overrides"))
      for (const auto& [k, v] : y.at("overrides").items()) opt.overrides[k] = v.get<double>();
    if (y.contains("smooth_switches")) opt.smooth = y.at("smooth_switches").get<bool>();
    opt.days = target ? *target : y.value("days", 0);
    if (y.contains("initial")) {
      const auto& i = y.at("initial");
      opt.init.c_leaf = i.value("c_leaf_mg_m2", opt.init.c_leaf);
      opt.init.c_stem = i.value("c_stem_mg_m2", opt.init.c_stem);
      opt.init.c_buf = i.value("c_buf_mg_m2", opt.init.c_buf);
      opt.init.t_can_sum = i.value("t_can_sum_degC_d", opt.init.t_can_sum);
      opt.init.n_fruit1 = i.value("n_fruit1_m2", opt.init.n_fruit1);
      if (i.contains("t_can24_degC")) opt.init.t_can24 = i.at("t_can24_degC").get<double>();
    }
    const auto result = Y::run(loaded.p, forcing, opt);

    Json frames = Json::array();
    Json daily_hashes = Json::array();
    for (const auto& f : result.frames) {
      frames.push_back(Y::frame_to_json(f));
      if (hashes) daily_hashes.push_back(cropsim::sim::hash128(frames.back().dump()));
    }
    Json conf = Json::object();
    for (const auto& pr : loaded.provenance) conf[pr.conf] = conf.value(pr.conf, 0) + 1;
    Json bundle{{"format", "cropsim-yield-run-1"},
                {"model_profile", profile},
                {"params_id", loaded.id},
                {"parameter_provenance_counts", conf},
                {"n_plants_m2", result.n_plants},
                {"lai_max", result.lai_max},
                {"dt_s", result.dt_s},
                {"smooth_switches", result.smooth},
                {"forcing_meta", forcing.meta},
                {"yield", frames},
                {"closing_frame", frames.empty() ? Json::object() : frames.back()}};
    if (hashes) bundle["daily_hashes"] = daily_hashes;
    if (!output.empty()) {
      write_w4_bundle_atomically(output, bundle.dump(2));
      auto csv = u8(output);
      csv.replace_extension(".csv");
      std::ofstream f(csv, std::ios::binary);
      if (!f) throw std::runtime_error("cannot write " + csv.string());
      f << Y::frames_to_csv(result.frames);
    }
    std::cout << bundle.at("closing_frame").dump(2) << '\n' << std::flush;
    return std::cout ? exit_code::ok : exit_code::io;
  } catch (const Json::exception& error) {
    std::fprintf(stderr, "error: %s: %s\n", input.c_str(), error.what());
    return exit_code::validation;
  } catch (const std::invalid_argument& error) {
    std::fprintf(stderr, "error: %s: %s\n", input.c_str(), error.what());
    return exit_code::validation;
  } catch (const std::runtime_error& error) {
    std::fprintf(stderr, "error: %s: %s\n", input.c_str(), error.what());
    return exit_code::runtime;
  }
}

}  // namespace cropsim::cli
