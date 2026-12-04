// WOFOST 7.2 engine tests (core/models/yield/wofost).  The PCSE reference cases are data under
// data/params/yield/wofost/wofost72 (EUPL); they are committed, so a missing file is a failure, never a silent skip.
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_floating_point.hpp>
#include <catch2/matchers/catch_matchers_string.hpp>

#include "cropsim/yield/wofost/io.hpp"
#include "cropsim/yield/wofost/no_dialogs.hpp"

using namespace cropsim::yield::wofost;
using Catch::Matchers::WithinAbs;
namespace fs = std::filesystem;

namespace {
// Process-scoped: no native error dialogs from this test binary (CLAUDE.md rule 8).
const bool kQuiet = (suppress_error_dialogs(), true);

std::string root() { return CROPSIM_SOURCE_DIR; }
std::string case_path(const std::string& kind, int idx) {
  char b[64];
  std::snprintf(b, sizeof b, "test_%s_wofost72_%02d.yaml", kind.c_str(), idx);
  return root() + "/data/params/yield/wofost/wofost72/" + b;
}
const int kIdx[] = {10, 11, 12, 13, 14, 15, 16, 40, 41, 42, 43, 44};

std::uint64_t fnv1a(const std::string& s) {
  std::uint64_t h = 1469598103934665603ULL;
  for (unsigned char c : s) {
    h ^= c;
    h *= 1099511628211ULL;
  }
  return h;
}
std::string hex(std::uint64_t v) {
  char b[24];
  std::snprintf(b, sizeof b, "%016llx", static_cast<unsigned long long>(v));
  return b;
}
}  // namespace

TEST_CASE("PCSE WOFOST 7.2 reference cases V1 (PP) and V2 (WLP-FD): every day within the stated precision", "[yield][wofost][repro]") {
  (void)kQuiet;
  for (const char* kind : {"potentialproduction", "waterlimitedproduction"})
    for (int idx : kIdx) {
      const auto c = load_pcse_case(case_path(kind, idx));
      const auto r = run(c.cfg, c.params.crop, c.params.soil, c.weather);
      INFO(kind << " " << idx);
      REQUIRE(r.frames.size() == c.expected.size());
      for (const auto& [name, prec] : c.precision)
        for (std::size_t i = 0; i < c.expected.size(); ++i) {
          const auto sim = frame_value(r.frames[i], name);
          REQUIRE(sim.has_value());
          INFO(name << " day " << r.frames[i].date.iso());
          REQUIRE(r.frames[i].date == c.expected[i].date);
          REQUIRE(std::abs(*sim - c.expected[i].v.at(name)) <= prec);
        }
    }
}

TEST_CASE("WOFOST closure: dry-matter identity and water-balance residuals", "[yield][wofost]") {
  for (const char* kind : {"potentialproduction", "waterlimitedproduction"})
    for (int idx : {11, 15, 40, 44}) {
      const auto c = load_pcse_case(case_path(kind, idx));
      const auto r = run(c.cfg, c.params.crop, c.params.soil, c.weather);
      INFO(kind << " " << idx);
      // TDWI + sum of daily dry-matter increase (day i's DMI enters the pools on day i+1) = all living + dead pools
      double sum = c.params.crop.tdwi;
      for (std::size_t i = 0; i + 1 < r.frames.size(); ++i) sum += r.frames[i].dmi;
      const auto& l = r.frames.back();
      const double pools = l.twlv + l.twst + l.twso + l.twrt;
      REQUIRE_THAT(pools, WithinAbs(sum, 1e-9 * std::max(1.0, sum)));
      REQUIRE_THAT(r.summary.wbal_root, WithinAbs(0.0, 1e-9));
      REQUIRE_THAT(r.summary.wbal_total, WithinAbs(0.0, 1e-9));
    }
}

TEST_CASE("WOFOST determinism: identical runs are byte-equal and match the golden hashes", "[yield][wofost]") {
  std::ifstream g(root() + "/data/params/yield/wofost/golden/csv_hashes.json", std::ios::binary);
  REQUIRE(g.good());
  nlohmann::json golden;
  g >> golden;
  for (const char* spec : {"pcse_pp_10", "pcse_wlp_10", "pcse_pp_40", "pcse_wlp_40"}) {
    const std::string path = root() + "/examples/yield/wofost/" + spec + ".json";
    std::ifstream f(path, std::ios::binary);
    REQUIRE(f.good());
    nlohmann::json doc;
    f >> doc;
    const auto a = run_spec(doc, path);
    const auto b = run_spec(doc, path);
    REQUIRE(a.csv == b.csv);
    INFO(spec << " hash " << hex(fnv1a(a.csv)));
    REQUIRE(golden.at(spec).get<std::string>() == hex(fnv1a(a.csv)));
  }
}

TEST_CASE("run spec pipeline equals the direct PCSE-case run (params, forcing CSV and spec round trip)", "[yield][wofost]") {
  for (int idx : {10, 11, 40, 43}) {
    const bool maize = idx < 20;
    for (const char* mode : {"pp", "wlp"}) {
      const std::string path = root() + "/examples/yield/wofost/pcse_" + mode + "_" + std::to_string(idx) + ".json";
      std::ifstream f(path, std::ios::binary);
      REQUIRE(f.good());
      nlohmann::json doc;
      f >> doc;
      const auto viaspec = run_spec(doc, path);
      const auto c = load_pcse_case(case_path(std::string(mode) == "pp" ? "potentialproduction" : "waterlimitedproduction", idx));
      const auto direct = run(c.cfg, c.params.crop, c.params.soil, c.weather);
      INFO(path << (maize ? " maize" : " potato"));
      REQUIRE(viaspec.result.frames.size() == direct.frames.size());
      for (std::size_t i = 0; i < direct.frames.size(); ++i) {
        REQUIRE_THAT(viaspec.result.frames[i].twso, WithinAbs(direct.frames[i].twso, 1e-6));
        REQUIRE_THAT(viaspec.result.frames[i].lai, WithinAbs(direct.frames[i].lai, 1e-9));
      }
      REQUIRE(viaspec.bundle.at("format") == "cropsim-yield-run-1");
      REQUIRE(viaspec.bundle.at("parameter_provenance_counts").at("M-sw").get<int>() > 40);
    }
  }
}

TEST_CASE("Penman and Penman-Monteith equal the PCSE 6.1.0 oracle and track the reference weather files", "[yield][wofost]") {
  // Oracle values computed with pcse.util (pip pcse 6.1.0) for case 40, 2010-07-25 (lat 48.10582, elev 195 m,
  // TMIN 8.9, TMAX 22.3, IRRAD 19.9 MJ, VAP 12.9 hPa, wind 1.1493216645824735 m/s), mm d-1, Angstrom 0.29/0.49.
  Site site;
  site.lat = 48.10582;
  site.elev = 195.0;
  const Date d = Date::parse("2010-07-25");
  const auto p = penman(d, site, 8.9, 22.3, 19.9e6, 12.9, 1.1493216645824735);
  REQUIRE_THAT(p.e0, WithinAbs(4.249292385622098, 1e-9));
  REQUIRE_THAT(p.es0, WithinAbs(3.7341198683049184, 1e-9));
  REQUIRE_THAT(penman_monteith(d, site, 8.9, 22.3, 19.9e6, 12.9, 1.1493216645824735) / 10.0, WithinAbs(0.34010500261429716, 1e-9));
  // The reference files hold ET0 (Penman-Monteith) computed from unrounded source weather, while they store rounded
  // TMIN/TMAX/IRRAD/VAP/WIND, so only loose agreement is possible (observed max about 0.04 cm d-1); their E0/ES0 columns derive from other inputs
  // (documented in the report).  The engine is verified with the supplied E0/ES0/ET0.
  for (int idx : {40, 10, 43}) {
    const auto c = load_pcse_case(case_path("potentialproduction", idx));
    double sum = 0.0, mx = 0.0;
    for (const auto& w : c.weather) {
      const double et0 = penman_monteith(w.date, c.cfg.site, w.tmin, w.tmax, w.irrad, w.vap, w.wind) / 10.0;
      const double dlt = std::abs(et0 - w.et0);
      sum += dlt;
      mx = std::max(mx, dlt);
    }
    INFO("case " << idx << " max " << mx << " mean " << sum / static_cast<double>(c.weather.size()));
    REQUIRE(mx <= 0.08);  // sanity bound on rounded-input scatter, not a verification tolerance
    REQUIRE(sum / static_cast<double>(c.weather.size()) <= 0.012);
  }
}

TEST_CASE("astro: day length and calendar helpers", "[yield][wofost]") {
  const Date d = Date::parse("2010-06-21");
  REQUIRE(d.doy() == 172);
  REQUIRE(Date::from_serial(d.serial() + 10).iso() == "2010-07-01");
  const auto a = astro(d, 47.5, 20.0e6);
  REQUIRE(a.dayl > 15.5);
  REQUIRE(a.dayl < 16.5);
  REQUIRE_THAT(astro(Date::parse("2010-03-21"), 0.0, 1.0e7).dayl, WithinAbs(12.0, 0.1));
  REQUIRE(daylength(Date::parse("2010-03-21"), 0.0) > 12.4);  // photoperiodic day length counts civil twilight (-4 degrees)
  REQUIRE_THROWS(Date::parse("2010-02-30"));
}

TEST_CASE("AFGEN: interpolation, extrapolation and PCSE padding rules", "[yield][wofost]") {
  const Afgen a({0.0, 30.0, 1.57, 30.0, 2.0, 0.0, 0.0, 0.0, 0.0, 0.0});
  REQUIRE(a.xs().size() == 3);
  REQUIRE_THAT(a(-1), WithinAbs(30.0, 1e-12));
  REQUIRE_THAT(a(1.785), WithinAbs(15.0, 1e-9));
  REQUIRE_THAT(a(5), WithinAbs(0.0, 1e-12));
  REQUIRE_THROWS(Afgen({0, 1, 2}));
  REQUIRE_THROWS(Afgen({0, 1, 2, 1, 1, 1, 3, 1}));
}

namespace {
const char* kGoodCsv =
    "# lat: 47.5\n# elev: 100\ndate,tmin_degC,tmax_degC,irrad_MJ_m2_d,vap_hPa,wind2m_m_s,rain_mm\n"
    "2020-05-01,5,15,15,8,2,0\n2020-05-02,6,16,16,8,2,1.5\n";
}

TEST_CASE("forcing reader rejects bad input with precise messages", "[yield][wofost]") {
  const auto f = parse_forcing_csv(kGoodCsv, "good");
  REQUIRE(f.rows.size() == 2);
  REQUIRE_THAT(f.rows[1].rain, WithinAbs(0.15, 1e-12));  // mm -> cm
  REQUIRE_THAT(f.rows[0].irrad, WithinAbs(15.0e6, 1e-3));
  REQUIRE(f.rows[0].e0 > 0);  // Penman filled in
  auto bad = [](std::string text) { return [text] { parse_forcing_csv(text, "bad"); }; };
  std::string s = kGoodCsv;
  auto replace = [&](const std::string& a, const std::string& b) {
    std::string t = s;
    t.replace(t.find(a), a.size(), b);
    return t;
  };
  REQUIRE_THROWS_WITH(bad(replace("rain_mm", "rain_cm"))(), Catch::Matchers::ContainsSubstring("rain_mm"));
  REQUIRE_THROWS_WITH(bad(replace("2020-05-02", "2020-04-30"))(), Catch::Matchers::ContainsSubstring("consecutive"));
  REQUIRE_THROWS_WITH(bad(replace("16,16,8,2,1.5", "16,nan,8,2,1.5"))(), Catch::Matchers::ContainsSubstring("non-finite"));
  REQUIRE_THROWS_WITH(bad(replace("6,16,16", "6,16,16000"))(), Catch::Matchers::ContainsSubstring("wrong units"));
  REQUIRE_THROWS_WITH(bad(replace("# lat: 47.5\n", ""))(), Catch::Matchers::ContainsSubstring("lat"));
  REQUIRE_THROWS_WITH(bad(replace("date,", "date,junk_col,"))(), Catch::Matchers::ContainsSubstring("unknown column"));
}

TEST_CASE("parameter loader enforces provenance", "[yield][wofost]") {
  const std::string good = root() + "/data/params/yield/potato/wofost72_potato_701.yaml";
  std::ifstream f(good, std::ios::binary);
  std::stringstream ss;
  ss << f.rdbuf();
  const std::string text = ss.str();
  const auto p = parse_params(text, "potato_701");
  REQUIRE(p.crop.tsum1 == 150.0);
  REQUIRE(p.crop.tsum2 == 1550.0);
  for (const auto& pr : p.provenance) REQUIRE(pr.conf == "M-sw");
  auto mutate = [&](const std::string& from, const std::string& to) {
    std::string t = text;
    const auto at = t.find(from);
    REQUIRE(at != std::string::npos);
    t.replace(at, from.size(), to);
    return t;
  };
  REQUIRE_THROWS_WITH(parse_params(mutate("conf: M-sw, src:", "src:"), "x"), Catch::Matchers::ContainsSubstring("conf"));
  REQUIRE_THROWS_WITH(parse_params(mutate("conf: M-sw", "conf: M"), "x"), Catch::Matchers::ContainsSubstring("page"));
  REQUIRE_THROWS_WITH(parse_params(mutate("  TSUM1:", "  TSUM1X:"), "x"), Catch::Matchers::ContainsSubstring("unknown WOFOST parameter"));
  REQUIRE_THROWS_WITH(parse_params(mutate("conf: M-sw, src: \"WOFOST_crop_parameters@fc6eda46:potato.yaml#CropParameters/Varieties/Potato_701/TSUM1\"",
                                          "conf: M-sw, src: \"somewhere\""), "x"),
                      Catch::Matchers::ContainsSubstring("M-sw"));
}

TEST_CASE("crop emerging on a freezing day does not start and the run stays finite", "[yield][wofost]") {
  const auto c = load_pcse_case(case_path("waterlimitedproduction", 42));
  auto w = c.weather;
  for (int i = 0; i < 20; ++i) {
    w[static_cast<std::size_t>(i)].tmin = -8;
    w[static_cast<std::size_t>(i)].tmax = 0;
  }
  const auto r = run(c.cfg, c.params.crop, c.params.soil, w);
  REQUIRE(r.frames[19].stage == Stage::Emerging);
  REQUIRE(std::isfinite(r.frames.back().twso));
  REQUIRE(std::abs(r.summary.wbal_total) < 1e-9);
}
