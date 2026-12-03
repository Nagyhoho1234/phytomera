// Unit tests for the Vanthoor 2011 yield model (core/models/yield).  Equation/page references: M02.
#include <cmath>
#include <cstdio>
#include <stdexcept>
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

// One periodic day: 12 h light at `par` umol m-2 s-1 above canopy, constant temperature [Adams chambers, M02 p. 69].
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

RunOptions adams(int days) {
  RunOptions o;
  o.days = days;
  o.n_plants = 2.2;
  o.lai_max = 2.5;
  o.init.c_leaf = 3.8e3;
  o.init.c_stem = 2.5e3;
  o.init.t_can_sum = -550.0;
  return o;
}

}  // namespace

TEST_CASE("yield V0 anchors: fruit set, FGP, T-sum, cardinal inhibition", "[yield]") {
  const auto lp = load_params(params_path());
  auto hard = lp.p;
  hard.smooth = false;
  // Eq. 9.30 [M02 p. 257]: 2.5 plants m-2 at 20 degC -> 3.12 fruits m-2 d-1 (7.2 d per truss of 9 fruits)
  const double set_d = fruit_set_max(hard, 20.0, 2.5) * 86400.0;
  CHECK_THAT(set_d, Catch::Matchers::WithinRel(2.5 * (-1.71e-7 + 7.31e-7 * 20.0) * 86400.0, 1e-9));
  CHECK(std::abs(set_d - 3.12) < 0.01);
  CHECK(std::abs(9.0 / (set_d / 2.5) - 7.2) < 0.05);
  // Eq. 9.32 / 9.39 [M02 pp. 258-259]: FGP(20 degC) = 51.6 d
  CHECK_THAT(fgp_days(hard, 20.0), Catch::Matchers::WithinRel(1.0 / ((-7.64e-9 + 1.16e-8 * 20.0) * 86400.0), 1e-9));
  CHECK(std::abs(fgp_days(hard, 20.0) - 51.6) < 0.1);
  // T_Sum_End = 1035 degC d = one FGP at 20 degC [M02 p. 256, M03 p. 6]
  CHECK(std::abs(fgp_days(hard, 20.0) * 20.0 - hard.t_sum_end) < 5.0);
  // Eq. 9.28: g_Tcan24 = 1 at 20 degC
  CHECK_THAT(g_tcan24(hard, 20.0), Catch::Matchers::WithinAbs(1.0, 1e-12));
  // Fig. 3.3 / Table 9.1 [M02 p. 272]: h_T24 = 0 at 12 and 27, 1 on [18, 22]
  CHECK(h_tcan24(hard, 12.0) == 0.0);
  CHECK(h_tcan24(hard, 27.0) == 0.0);
  for (double t : {18.0, 19.5, 22.0}) CHECK(h_tcan24(hard, t) == 1.0);
  CHECK_THAT(h_tcan24(hard, 15.0), Catch::Matchers::WithinAbs(0.5, 1e-12));
  // The smooth forms deviate < 3 % (plus a small margin) from the hard trapezoid at the cardinal points [M02 p. 265]
  auto sm = lp.p;
  sm.smooth = true;
  for (double t : {12.0, 18.0, 22.0, 27.0}) CHECK(std::abs(h_tcan24(sm, t) - h_tcan24(hard, t)) < 0.031);
  CHECK(h_tcan24(sm, 12.0) < 0.031);
  CHECK(h_tcan24(sm, 20.0) > 0.99);
  // Gompertz anchors of the map (section 4): M(20 degC) = 23.4 d, B = 0.0843 d-1
  const double fgp = fgp_days(hard, 20.0);
  const double m = hard.gm_a + hard.gm_b * fgp;
  CHECK(std::abs(m - 23.4) < 0.1);
  CHECK(std::abs(1.0 / (hard.gb_a + hard.gb_b * m) - 0.0843) < 0.001);
}

TEST_CASE("yield carbon identity holds at every daily commit", "[yield]") {
  const auto lp = load_params(params_path());
  const auto res = run(lp.p, chamber(22.0, 315.0, 1000.0), adams(60));
  REQUIRE(res.frames.size() == 60);
  for (const auto& f : res.frames) CHECK(f.carbon_residual < 1e-10);
  CHECK(res.frames.back().dm_har_g_m2 > 0.0);  // first fruit harvest within 60 days at 22 degC
  // leaf pruning keeps LAI <= LAI_max
  for (const auto& f : res.frames) CHECK(f.lai <= 2.5 + 1e-9);
}

TEST_CASE("yield hard-switch mode closes carbon too", "[yield]") {
  const auto lp = load_params(params_path());
  auto o = adams(40);
  o.smooth = false;
  const auto res = run(lp.p, chamber(20.0, 315.0, 1000.0), o);
  for (const auto& f : res.frames) CHECK(f.carbon_residual < 1e-10);
}

TEST_CASE("yield dt convergence: 60 s vs 10 s within 0.1 %", "[yield]") {
  const auto lp = load_params(params_path());
  auto o60 = adams(90);
  auto o10 = adams(90);
  o10.dt_s = 10.0;
  const auto a = run(lp.p, chamber(22.0, 315.0, 1000.0), o60);
  const auto b = run(lp.p, chamber(22.0, 315.0, 1000.0), o10);
  const double ya = a.frames.back().dm_har_g_m2, yb = b.frames.back().dm_har_g_m2;
  REQUIRE(yb > 1.0);
  CHECK(std::abs(ya - yb) / yb < 1e-3);
  CHECK_THAT(a.frames.back().sum_c_fruit, Catch::Matchers::WithinRel(b.frames.back().sum_c_fruit, 1e-3));
}

TEST_CASE("yield determinism: identical runs are byte-equal", "[yield]") {
  const auto lp = load_params(params_path());
  const auto a = run(lp.p, chamber(18.0, 315.0, 1000.0), adams(45));
  const auto b = run(lp.p, chamber(18.0, 315.0, 1000.0), adams(45));
  CHECK(frames_to_csv(a.frames) == frames_to_csv(b.frames));
}

TEST_CASE("yield forcing reader rejects bad input", "[yield]") {
  const std::string head = "datetime_local,t_canopy_degC,par_above_canopy_umol_m2_s,co2_ppm\n";
  CHECK_THROWS_AS(parse_forcing_csv("datetime_local,t_canopy_degC,co2_ppm\n2000-01-01T00:00:00,20,400\n", "x"),
                  std::invalid_argument);  // missing PAR column
  CHECK_THROWS_AS(parse_forcing_csv("datetime_local,par_above_canopy_umol_m2_s,co2_ppm\n2000-01-01T00:00:00,0,400\n", "x"),
                  std::invalid_argument);  // missing temperature column
  CHECK_THROWS_AS(parse_forcing_csv(head + "2000-01-01T01:00:00,20,0,400\n2000-01-01T01:00:00,20,0,400\n", "x"),
                  std::invalid_argument);  // non-monotone time
  CHECK_THROWS_AS(parse_forcing_csv(head + "2000-01-01T00:00:00,nan,0,400\n", "x"), std::invalid_argument);
  CHECK_THROWS_AS(parse_forcing_csv(head + "2000-01-01T00:00:00,20,,400\n", "x"), std::invalid_argument);
  CHECK_THROWS_AS(parse_forcing_csv("datetime_local,t_canopy_degC,global_rad_out_w_m2,co2_ppm\n2000-01-01T00:00:00,20,100,400\n", "x"),
                  std::invalid_argument);  // global radiation needs a transmission header
  const auto ok = parse_forcing_csv(head + "2000-01-01T00:00:00,20,100,400\n2000-01-01T01:00:00,21,0,400\n", "x");
  CHECK(ok.t_s.size() == 2);
  CHECK(ok.span_s == 7200.0);
  double nb = 0;
  CHECK(ok.at(3599.0, &nb).t_can == 20.0);
  CHECK(nb == 3600.0);
  CHECK(ok.at(3600.0, &nb).t_can == 21.0);
}

TEST_CASE("yield global radiation forcing follows Eq. 9.19", "[yield]") {
  const auto f = parse_forcing_csv(
      "# transmission: 0.78\ndatetime_local,t_air_degC,global_rad_out_w_m2,co2_ppm\n2000-01-01T00:00:00,20,100,400\n", "x");
  CHECK_THAT(f.v[0].par, Catch::Matchers::WithinRel(0.78 * 2.3 * 100.0, 1e-12));
}

TEST_CASE("yield parameter loader rejects values without provenance", "[yield]") {
  const std::string good =
      "format: cropsim-yield-params-1\nmodel: t\nparams:\n  alpha: {v: 0.385, unit: x, conf: M, src: M02, page: 269}\n";
  CHECK_THROWS_AS(parse_params(good, "t"), std::invalid_argument);  // incomplete set: missing parameters
  CHECK_THROWS_AS(parse_params("format: cropsim-yield-params-1\nparams:\n  alpha: {v: 0.385, unit: x, src: M02, page: 1}\n", "t"),
                  std::invalid_argument);  // no conf
  CHECK_THROWS_AS(parse_params("format: cropsim-yield-params-1\nparams:\n  alpha: {v: 0.385, unit: x, conf: M, page: 1}\n", "t"),
                  std::invalid_argument);  // no src
  CHECK_THROWS_AS(parse_params("format: cropsim-yield-params-1\nparams:\n  bogus: {v: 1, unit: x, conf: M, src: M02, page: 1}\n", "t"),
                  std::invalid_argument);  // unknown key
  const auto lp = load_params(params_path());
  CHECK(lp.provenance.size() > 70);
  for (const auto& pr : lp.provenance) {
    CHECK(!pr.conf.empty());
    CHECK(!pr.src.empty());
  }
}

TEST_CASE("yield daily disaggregation conserves radiation", "[yield]") {
  const auto f = disaggregate_daily({{10.0, 20.0, 12.0, 400.0}}, 12.0, 0.78);
  REQUIRE(f.v.size() == 24);
  double sum = 0;
  for (const auto& h : f.v) sum += h.par * 3600.0;
  CHECK_THAT(sum, Catch::Matchers::WithinRel(12.0e6 * 0.78 * 2.3, 1e-9));
}

TEST_CASE("yield Eq. 9.10-9.13: net assimilation equals the Farquhar J(C-G)/(4(C+2G)) rate", "[yield]") {
  // gross_mode 1 [D]: P = J C/(4(C+2G)), R = P G/C, so P - R = J (C - G)/(4 (C + 2G)): photorespiration counted once.
  const auto lp = load_params(params_path());
  auto p = lp.p;
  VanthoorState s;
  s.c_leaf = 2.5 / p.sla;
  s.c_buf = 5000.0;
  s.t_can24 = 20.0;
  HourlyForcing f;
  f.t_can = 20.0;
  f.par = 600.0;
  f.co2 = 370.0;
  f.par_is_absorbed = true;
  VanthoorState d;
  Fluxes fl1, fl0;
  p.gross_mode = 1;
  derivatives(p, s, f, d, &fl1);
  p.gross_mode = 0;
  derivatives(p, s, f, d, &fl0);
  const double c = p.eta_co2air_stom * f.co2;
  const double gamma = 0.4 * p.c_gamma * 20.0 + 20.0 * p.c_gamma * 0.6;  // Eq. 9.23 at LAI 2.5
  const double j = fl1.p * 4.0 * (c + 2.0 * gamma) / c;                  // invert the gross form
  CHECK_THAT(fl1.p - fl1.r, Catch::Matchers::WithinRel(j * (c - gamma) / (4.0 * (c + 2.0 * gamma)), 1e-12));
  CHECK_THAT(fl0.p, Catch::Matchers::WithinRel(fl1.p - fl1.r, 1e-12));  // printed Eq. 9.12 already equals that net rate
  CHECK_THAT((fl1.p - fl1.r) / (fl0.p - fl0.r), Catch::Matchers::WithinRel(c / (c - gamma), 1e-12));
}

TEST_CASE("yield RGR rules of Eq. 9.45 close carbon and order maintenance", "[yield]") {
  const auto lp = load_params(params_path());
  double dm[3] = {0, 0, 0};
  for (int mode = 0; mode < 3; ++mode) {
    auto p = lp.p;
    p.rgr_mode = mode;
    const auto res = run(p, chamber(20.0, 315.0, 1000.0), adams(120));
    for (const auto& f : res.frames) CHECK(f.carbon_residual < 1e-10);
    dm[mode] = res.frames.back().dm_har_g_m2;
  }
  // constant 3e-6 s-1 gives (1 - exp(-c_RGR RGR)) ~ 1: the largest maintenance and the smallest yield
  CHECK(dm[0] < dm[1]);
  CHECK(dm[0] < dm[2]);
}
