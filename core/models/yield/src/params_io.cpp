// YAML parameter loader for the Vanthoor yield model.  Rejects any value without conf and src.
#include <filesystem>
#include <fstream>
#include <set>
#include <sstream>
#include <stdexcept>

#include <yaml-cpp/yaml.h>

#include "cropsim/yield/io.hpp"

namespace cropsim::yield {
namespace {

struct Entry {
  const char* name;
  double VanthoorParams::*member;
};

#define P(n) {#n, &VanthoorParams::n}
const Entry kTable[] = {
    P(alpha), P(theta), P(rho_can), P(rho_flr), P(eta_co2air_stom), P(eta_glob_par), P(tau_gh), P(c_gamma), P(e_j),
    P(h_deact), P(s_entropy), P(j25_leaf_max), P(k1), P(k2), P(m_ch2o), P(r_g), P(t25_k), P(sla), P(c_buf_max),
    P(c_buf_min), P(rg_fruit), P(rg_leaf), P(rg_stem), P(gt_slope), P(gt_intercept), P(t_sum_start), P(t_sum_end),
    P(t_base_24), P(t_opt1_24), P(t_opt2_24), P(t_max_24), P(t_base_inst), P(t_opt1_inst), P(t_opt2_inst),
    P(t_max_inst), P(c1_fruit_set), P(c2_fruit_set), P(r_maxfrtset), P(c_dev1), P(c_dev2), P(g_max), P(gm_a),
    P(gm_b), P(gb_a), P(gb_b), P(c_fruit_m), P(c_fruit_g), P(c_leaf_m), P(c_leaf_g), P(c_stem_m), P(c_stem_g),
    P(q10_m), P(c_rgr), P(eta_c_dm), P(tau_24), P(k_24), P(eta_dmfm), P(s_buf_airbuf), P(s_buf_buforg),
    P(s_tsum_mn), P(s_tcan_min), P(k_tcan_min), P(s_tcan_max), P(k_tcan_max), P(s_tcan24_min), P(k_tcan24_min),
    P(s_tcan24_max), P(k_tcan24_max), P(s_fruitset), P(k_fruitset), P(smooth_eps_b6), P(n_plants), P(lai_max),
    P(r_dev_floor), P(dt_s), P(rgr_const), P(rgr_mode), P(tau_rgr), P(gross_mode)};
// Optional determinate-habit extension keys (Righini 2026): absent in vanthoor2011.yaml, default = off.
const Entry kOptional[] = {P(t_base_dev), P(t_sum_final), P(s_tsum_final), P(h24_from_cardinals)};
#undef P

}  // namespace

LoadedParams parse_params(const std::string& text, const std::string& label) {
  YAML::Node root;
  try {
    root = YAML::Load(text);
  } catch (const YAML::Exception& e) {
    throw std::invalid_argument(label + ": YAML error: " + e.what());
  }
  if (!root.IsMap() || !root["format"] || root["format"].as<std::string>() != "cropsim-yield-params-1")
    throw std::invalid_argument(label + ": expected format cropsim-yield-params-1");
  const auto params = root["params"];
  if (!params || !params.IsMap()) throw std::invalid_argument(label + ": missing params map");

  static const std::set<std::string> confs{"M", "E", "D", "?", "C"};
  LoadedParams out;
  out.id = root["model"] ? root["model"].as<std::string>() : "";
  std::set<std::string> known{"n_dev", "smooth_switches"};
  for (const auto& e : kTable) known.insert(e.name);
  for (const auto& e : kOptional) known.insert(e.name);

  std::map<std::string, double> values;
  for (const auto& kv : params) {
    const auto name = kv.first.as<std::string>();
    const auto& node = kv.second;
    if (!known.count(name)) throw std::invalid_argument(label + ": unknown parameter '" + name + "'");
    if (!node.IsMap()) throw std::invalid_argument(label + ": parameter '" + name + "' must be a map");
    for (const char* req : {"v", "unit", "conf", "src"})
      if (!node[req]) throw std::invalid_argument(label + ": parameter '" + name + "' lacks required field '" + req + "'");
    ParamProvenance pr;
    pr.name = name;
    pr.unit = node["unit"].as<std::string>();
    pr.conf = node["conf"].as<std::string>();
    pr.src = node["src"].as<std::string>();
    if (pr.conf.empty() || pr.src.empty() || !confs.count(pr.conf))
      throw std::invalid_argument(label + ": parameter '" + name + "' has an invalid conf or src");
    if (pr.conf == "M" && !node["page"])
      throw std::invalid_argument(label + ": mapped parameter '" + name + "' lacks a physical page");
    if (node["page"]) pr.page = node["page"].as<std::string>();
    if (node["note"]) pr.note = node["note"].as<std::string>();
    pr.value = node["v"].as<double>();
    values[name] = pr.value;
    out.provenance.push_back(std::move(pr));
  }
  std::set<std::string> optional_keys;
  for (const auto& e : kOptional) optional_keys.insert(e.name);
  for (const auto& name : known)
    if (!values.count(name) && !optional_keys.count(name)) throw std::invalid_argument(label + ": missing parameter '" + name + "'");
  if (static_cast<int>(values.at("n_dev")) != kNDev)
    throw std::invalid_argument(label + ": n_dev must be " + std::to_string(kNDev));
  for (const auto& e : kTable) out.p.*(e.member) = values.at(e.name);
  for (const auto& e : kOptional)
    if (values.count(e.name)) out.p.*(e.member) = values.at(e.name);
  out.p.smooth = values.at("smooth_switches") != 0.0;
  return out;
}

void set_param(VanthoorParams& p, const std::string& name, double value) {
  if (name == "smooth_switches") {
    p.smooth = value != 0.0;
    return;
  }
  for (const auto& e : kTable)
    if (name == e.name) {
      p.*(e.member) = value;
      return;
    }
  for (const auto& e : kOptional)
    if (name == e.name) {
      p.*(e.member) = value;
      return;
    }
  throw std::invalid_argument("unknown yield parameter override '" + name + "'");
}

LoadedParams load_params(const std::string& path) {
  std::ifstream f(std::filesystem::path(std::u8string(path.begin(), path.end())), std::ios::binary);
  if (!f) throw std::invalid_argument("cannot read yield parameter file: " + path);
  std::ostringstream ss;
  ss << f.rdbuf();
  return parse_params(ss.str(), path);
}

}  // namespace cropsim::yield
