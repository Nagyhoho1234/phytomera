// Runs PCSE WOFOST 7.2 reference cases (read directly from the PCSE test YAMLs) through the engine and compares every
// day of every variable listed in the file's Precision block.  Usage:
//   cropsim_wofost_verify <cases_dir> [--json out.json] [--filter substring] [--indices 10,11,...]
// Exit code 0 only if every compared value is within its stated precision.  No tolerance is ever loosened here.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <set>
#include <sstream>
#include <string>
#include <vector>

#include <nlohmann/json.hpp>

#include "cropsim/yield/wofost/io.hpp"
#include "cropsim/yield/wofost/no_dialogs.hpp"

using namespace cropsim::yield::wofost;
namespace fs = std::filesystem;

static int real_main(int argc, char** argv);

int main(int argc, char** argv) {
  cropsim::yield::wofost::suppress_error_dialogs();
  try {
    return real_main(argc, argv);
  } catch (const std::exception& e) {
    std::fprintf(stderr, "fatal: %s\n", e.what());
    return 4;
  }
}

static int real_main(int argc, char** argv) {
  if (argc < 2) {
    std::fprintf(stderr, "usage: cropsim_wofost_verify <cases_dir> [--json out.json] [--filter s] [--kinds a,b]\n");
    return 2;
  }
  fs::path dir = fs::path(std::u8string(argv[1], argv[1] + std::char_traits<char>::length(argv[1])));
  std::string json_out, filter;
  std::set<std::string> kinds{"potentialproduction", "waterlimitedproduction"};
  for (int i = 2; i < argc; ++i) {
    const std::string a = argv[i];
    if (a == "--json" && i + 1 < argc) json_out = argv[++i];
    else if (a == "--filter" && i + 1 < argc) filter = argv[++i];
    else if (a == "--kinds" && i + 1 < argc) {
      kinds.clear();
      std::stringstream ss(argv[++i]);
      std::string k;
      while (std::getline(ss, k, ',')) kinds.insert(k);
    }
  }
  std::vector<std::string> files;
  for (const auto& e : fs::directory_iterator(dir)) {
    const auto name = e.path().filename().string();
    if (name.rfind("test_", 0) != 0 || e.path().extension() != ".yaml") continue;
    bool ok = false;
    for (const auto& k : kinds)
      if (name.find("_" + k + "_") != std::string::npos) ok = true;
    if (ok && (filter.empty() || name.find(filter) != std::string::npos)) files.push_back(e.path().string());
  }
  std::sort(files.begin(), files.end());
  nlohmann::json report = nlohmann::json::array();
  long total = 0, passed = 0;
  int failed_cases = 0;
  for (const auto& f : files) {
    nlohmann::json cj;
    cj["file"] = fs::path(f).filename().string();
    try {
      const auto c = load_pcse_case(f);
      const auto r = run(c.cfg, c.params.crop, c.params.soil, c.weather);
      cj["crop"] = c.crop_name;
      cj["mode"] = c.cfg.mode == WaterMode::PP ? "pp" : "wlp_fd";
      cj["days_expected"] = c.expected.size();
      cj["days_simulated"] = r.frames.size();
      bool case_ok = r.frames.size() == c.expected.size();
      nlohmann::json vars = nlohmann::json::object();
      for (const auto& [name, prec] : c.precision) {
        long n = 0, ok = 0;
        double maxerr = 0;
        std::string first_fail;
        const std::size_t m = std::min(r.frames.size(), c.expected.size());
        for (std::size_t i = 0; i < c.expected.size(); ++i) {
          ++n;
          if (i >= m) continue;
          const auto it = c.expected[i].v.find(name);
          const auto sim = frame_value(r.frames[i], name);
          if (it == c.expected[i].v.end() || !sim) continue;
          const double err = std::abs(*sim - it->second);
          if (!(r.frames[i].date == c.expected[i].date)) {
            if (first_fail.empty()) first_fail = "date mismatch " + r.frames[i].date.iso() + " vs " + c.expected[i].date.iso();
            continue;
          }
          maxerr = std::max(maxerr, err);
          if (err <= prec) ++ok;
          else if (first_fail.empty()) first_fail = r.frames[i].date.iso();
        }
        vars[name] = {{"precision", prec}, {"n", n}, {"pass", ok}, {"max_abs_err", maxerr}, {"first_fail", first_fail}};
        total += n;
        passed += ok;
        if (ok != n) case_ok = false;
      }
      cj["variables"] = vars;
      cj["pass"] = case_ok;
      cj["twso_sim"] = r.frames.back().twso;
      cj["twso_ref"] = c.expected.back().v.count("TWSO") ? c.expected.back().v.at("TWSO") : 0.0;
      if (!case_ok) ++failed_cases;
    } catch (const std::exception& e) {
      cj["pass"] = false;
      cj["error"] = e.what();
      ++failed_cases;
    }
    std::printf("%-58s %s", cj["file"].get<std::string>().c_str(), cj["pass"].get<bool>() ? "PASS" : "FAIL");
    if (cj.contains("error")) std::printf("  error: %s", cj["error"].get<std::string>().c_str());
    if (cj.contains("variables")) {
      for (const auto& [name, v] : cj["variables"].items())
        if (v["pass"] != v["n"])
          std::printf("  %s %ld/%ld (max err %.4g, first %s)", name.c_str(), v["pass"].get<long>(), v["n"].get<long>(),
                      v["max_abs_err"].get<double>(), v["first_fail"].get<std::string>().c_str());
    }
    std::printf("\n");
    report.push_back(cj);
  }
  std::printf("cases %zu, failed %d, values %ld, within precision %ld\n", files.size(), failed_cases, total, passed);
  if (!json_out.empty()) {
    std::ofstream o(fs::path(std::u8string(json_out.begin(), json_out.end())), std::ios::binary);
    o << report.dump(1);
  }
  if (files.empty()) {
    std::fprintf(stderr, "no reference cases found in %s\n", argv[1]);
    return 3;
  }
  return failed_cases == 0 ? 0 : 1;
}
