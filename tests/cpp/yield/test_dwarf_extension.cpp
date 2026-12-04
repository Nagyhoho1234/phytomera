// C4 determinate-habit extension of the Vanthoor yield model (Righini 2026, A2-030 p. 8).
// Defaults must leave Vanthoor 2011 unchanged; the extension is enabled only by a parameter set.
#include <cmath>
#include <cstdio>
#include <sstream>
#include <string>

#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_floating_point.hpp>

#include "cropsim/yield/io.hpp"

using namespace cropsim::yield;

namespace {

std::string params_path() {
  return std::string(CROPSIM_SOURCE_DIR) + "/data/params/yield/tomato/vanthoor2011.yaml";
}

ForcingSeries chamber(double t, double par, double co2) {
  std::ostringstream o;
  o << "# cycle: true\ndatetime_local,t_canopy_degC,par_above_canopy_umol_m2_s,co2_ppm\n";
  for (int h = 0; h < 24; ++h) {
    char buf[40];
    std::snprintf(buf, sizeof buf, "2000-01-01T%02d:00:00", h);
    o << buf << ',' << t << ',' << (h >= 6 && h < 18 ? par : 0.0) << ',' << co2 << '\n';
  }
  return parse_forcing_csv(o.str(), "chamber");
}

RunOptions opts(int days, double tsum0) {
  RunOptions o;
  o.days = days;
  o.n_plants = 2.2;
  o.lai_max = 2.5;
  o.init.c_leaf = 3.8e3;
  o.init.c_stem = 2.5e3;
  o.init.t_can_sum = tsum0;
  return o;
}

}  // namespace

TEST_CASE("yield C4 extension is off by default; cardinal-built h_Tcan24 reproduces Table 9.2", "[yield]") {
  const auto lp = load_params(params_path());
  REQUIRE(lp.p.t_sum_final == 0.0);
  REQUIRE(lp.p.t_base_dev == 0.0);
  REQUIRE(lp.p.h24_from_cardinals == 0.0);
  REQUIRE(h_tsum24_final(lp.p, 5000.0) == 1.0);
  // with the Vanthoor cardinals (12/18/22/27) the rebuilt smooth switches equal the printed slopes and switch points
  auto q = lp.p;
  q.h24_from_cardinals = 1.0;
  for (double t : {10.0, 12.0, 15.0, 18.0, 20.0, 22.0, 24.5, 27.0, 30.0})
    REQUIRE_THAT(h_tcan24(q, t), Catch::Matchers::WithinAbs(h_tcan24(lp.p, t), 5e-4));
  // 3 % at the lower cardinal temperature relative to the plateau (M02 p. 265)
  REQUIRE_THAT(h_tcan24(q, 12.0) / h_tcan24(q, 20.0), Catch::Matchers::WithinAbs(0.03, 2e-3));
  q.t_base_24 = 15.5;  // moving a cardinal moves the switch
  REQUIRE(h_tcan24(q, 14.0) < h_tcan24(lp.p, 14.0));
}

TEST_CASE("yield C4 T_Sum^Final stops fruit set and growth (1 before, 0 after), carbon still closes", "[yield]") {
  const auto lp = load_params(params_path());
  auto p = lp.p;
  p.t_sum_final = 300.0;
  REQUIRE(h_tsum24_final(p, 0.0) > 0.99);
  REQUIRE_THAT(h_tsum24_final(p, 300.0), Catch::Matchers::WithinAbs(0.5, 1e-9));
  REQUIRE(h_tsum24_final(p, 400.0) < 0.01);
  auto hard = p;
  hard.smooth = false;
  REQUIRE(h_tsum24_final(hard, 299.0) == 1.0);
  REQUIRE(h_tsum24_final(hard, 301.0) == 0.0);
  const auto f = chamber(20.0, 400.0, 600.0);
  const auto o = opts(80, 0.0);
  const auto with_final = run(p, f, o);
  const auto without = run(lp.p, f, o);
  for (const auto& fr : with_final.frames) REQUIRE(fr.carbon_residual < 1e-8);
  // T_CanSum passes 300 after 15 d at 20 degC: afterwards no fruit is set and the standing fruit leaves the system
  REQUIRE(with_final.frames.back().sum_n_fruit < 0.05 * without.frames.back().sum_n_fruit);
}

TEST_CASE("yield C4 base temperature for T_CanSum and the n_plants_m2 forcing column", "[yield]") {
  const auto lp = load_params(params_path());
  auto p = lp.p;
  const auto f = chamber(20.0, 0.0, 600.0);
  const auto a = run(p, f, opts(2, 0.0));
  p.t_base_dev = 5.0;
  const auto b = run(p, f, opts(2, 0.0));
  REQUIRE_THAT(a.frames.back().t_sum, Catch::Matchers::WithinAbs(40.0, 1e-6));  // Eq. 9.8: 20 degC x 2 d
  REQUIRE_THAT(b.frames.back().t_sum, Catch::Matchers::WithinAbs(30.0, 1e-6));  // (20 - 5) x 2 d
  const std::string csv = "datetime_local,t_canopy_degC,par_above_canopy_umol_m2_s,co2_ppm,n_plants_m2\n"
                          "2000-01-01T00:00:00,20,0,600,4\n2000-01-01T01:00:00,20,0,600,8\n";
  const auto fs = parse_forcing_csv(csv, "np");
  REQUIRE(fs.v[0].n_plants == 4.0);
  REQUIRE(fs.v[1].n_plants == 8.0);
  REQUIRE(f.v[0].n_plants == 0.0);  // column absent: 0 = use the parameter default
  // a higher stem density sets more fruit: compare two constant-density forcings
  auto set_run = [&](double stems) {
    std::ostringstream o;
    o << "# cycle: true\ndatetime_local,t_canopy_degC,par_above_canopy_umol_m2_s,co2_ppm,n_plants_m2\n";
    for (int h = 0; h < 24; ++h) {
      char buf[40];
      std::snprintf(buf, sizeof buf, "2000-01-01T%02d:00:00", h);
      o << buf << ",20," << (h >= 6 && h < 18 ? 400 : 0) << ",600," << stems << '\n';
    }
    return run(lp.p, parse_forcing_csv(o.str(), "stems"), opts(30, 100.0)).frames.back().sum_n_fruit;
  };
  REQUIRE(set_run(8.0) > 1.5 * set_run(4.0));
}
