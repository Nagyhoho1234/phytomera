// WOFOST parameter YAML loader.  Every value must carry provenance (conf + src); see io.hpp.
#include <filesystem>
#include <fstream>
#include <set>
#include <sstream>
#include <stdexcept>

#include <yaml-cpp/yaml.h>

#include "cropsim/yield/wofost/io.hpp"

namespace cropsim::yield::wofost {
namespace {

struct Scalar { const char* name; double WofostCropParams::* m; };
struct Table { const char* name; Afgen WofostCropParams::* m; };
struct SoilKey { const char* name; double WofostSoilParams::* m; };

#define S(n, f) {n, &WofostCropParams::f}
const Scalar kScalars[] = {
    S("TSUMEM", tsumem), S("TBASEM", tbasem), S("TEFFMX", teffmx), S("TSUM1", tsum1), S("TSUM2", tsum2),
    S("IDSL", idsl), S("DLO", dlo), S("DLC", dlc), S("DVSI", dvsi), S("DVSEND", dvsend),
    S("VERNSAT", vernsat), S("VERNBASE", vernbase), S("VERNDVS", verndvs),
    S("Q10", q10), S("RMR", rmr), S("RML", rml), S("RMS", rms), S("RMO", rmo),
    S("CVL", cvl), S("CVO", cvo), S("CVR", cvr), S("CVS", cvs),
    S("RGRLAI", rgrlai), S("SPAN", span), S("TBASE", tbase), S("PERDL", perdl), S("TDWI", tdwi), S("SPA", spa),
    S("RDI", rdi), S("RRI", rri), S("RDMCR", rdmcr), S("IAIRDU", iairdu),
    S("CFET", cfet), S("DEPNR", depnr), S("IOX", iox)};
const Table kTables[] = {
    {"DTSMTB", &WofostCropParams::dtsmtb}, {"VERNRTB", &WofostCropParams::vernrtb},
    {"AMAXTB", &WofostCropParams::amaxtb}, {"EFFTB", &WofostCropParams::efftb},
    {"KDIFTB", &WofostCropParams::kdiftb}, {"TMPFTB", &WofostCropParams::tmpftb},
    {"TMNFTB", &WofostCropParams::tmnftb}, {"RFSETB", &WofostCropParams::rfsetb},
    {"FRTB", &WofostCropParams::frtb}, {"FLTB", &WofostCropParams::fltb}, {"FSTB", &WofostCropParams::fstb},
    {"FOTB", &WofostCropParams::fotb}, {"SLATB", &WofostCropParams::slatb}, {"RDRSTB", &WofostCropParams::rdrstb},
    {"SSATB", &WofostCropParams::ssatb}, {"RDRRTB", &WofostCropParams::rdrrtb},
    {"CO2AMAXTB", &WofostCropParams::co2amaxtb}, {"CO2EFFTB", &WofostCropParams::co2efftb},
    {"CO2TRATB", &WofostCropParams::co2tratb}};
#undef S
const SoilKey kSoil[] = {
    {"SMFCF", &WofostSoilParams::smfcf}, {"SM0", &WofostSoilParams::sm0}, {"SMW", &WofostSoilParams::smw},
    {"SMLIM", &WofostSoilParams::smlim}, {"CRAIRC", &WofostSoilParams::crairc}, {"SOPE", &WofostSoilParams::sope},
    {"KSUB", &WofostSoilParams::ksub}, {"K0", &WofostSoilParams::k0}, {"RDMSOL", &WofostSoilParams::rdmsol},
    {"IFUNRN", &WofostSoilParams::ifunrn}, {"SSMAX", &WofostSoilParams::ssmax}, {"SSI", &WofostSoilParams::ssi},
    {"WAV", &WofostSoilParams::wav}, {"NOTINF", &WofostSoilParams::notinf}};
// documentation-only or handled elsewhere; accepted and ignored by the engine
const char* const kIgnored[] = {"CRPNAM", "LAIEM", "REFCO2L"};

std::string read_all(const std::string& path) {
  std::ifstream f(std::filesystem::path(std::u8string(path.begin(), path.end())), std::ios::binary);
  if (!f) throw std::invalid_argument("cannot read file: " + path);
  std::ostringstream ss;
  ss << f.rdbuf();
  return ss.str();
}

bool valid_msw_src(const std::string& s) {  // repo@commit:path#key
  const auto at = s.find('@'), colon = s.find(':', at == std::string::npos ? 0 : at), hash = s.find('#');
  return at != std::string::npos && at > 0 && colon != std::string::npos && colon > at + 1 && hash != std::string::npos &&
         hash > colon + 1 && hash + 1 < s.size();
}

}  // namespace

std::vector<std::string> required_crop_keys() {
  return {"TSUMEM", "TBASEM", "TEFFMX", "TSUM1", "TSUM2", "IDSL", "DVSI", "DVSEND", "DTSMTB", "AMAXTB", "EFFTB",
          "KDIFTB", "TMPFTB", "TMNFTB", "Q10", "RMR", "RML", "RMS", "RMO", "RFSETB", "FRTB", "FLTB", "FSTB", "FOTB",
          "CVL", "CVO", "CVR", "CVS", "RGRLAI", "SPAN", "TBASE", "PERDL", "TDWI", "SLATB", "RDRSTB", "SSATB", "SPA",
          "RDI", "RRI", "RDMCR", "RDRRTB", "IAIRDU", "CFET", "DEPNR", "IOX"};
}

bool apply_key(LoadedParams& p, const std::string& name, const std::vector<double>& v) {
  for (const auto& e : kScalars)
    if (name == e.name) {
      if (v.size() != 1) throw std::invalid_argument("parameter " + name + " must be a scalar");
      p.crop.*(e.m) = v[0];
      return true;
    }
  for (const auto& e : kTables)
    if (name == e.name) {
      p.crop.*(e.m) = v.empty() ? Afgen() : Afgen(v);
      return true;
    }
  for (const auto& e : kSoil)
    if (name == e.name) {
      if (v.size() != 1) throw std::invalid_argument("parameter " + name + " must be a scalar");
      p.soil.*(e.m) = v[0];
      p.has_soil = true;
      return true;
    }
  if (name == "CO2") {
    if (v.size() != 1) throw std::invalid_argument("parameter CO2 must be a scalar");
    p.co2 = v[0];
    return true;
  }
  for (const char* ig : kIgnored)
    if (name == ig) return false;
  throw std::invalid_argument("unknown WOFOST parameter '" + name + "'");
}

LoadedParams parse_params(const std::string& text, const std::string& label, bool require_crop) {
  YAML::Node root;
  try {
    root = YAML::Load(text);
  } catch (const YAML::Exception& e) {
    throw std::invalid_argument(label + ": YAML error: " + e.what());
  }
  if (!root.IsMap() || !root["format"] || root["format"].as<std::string>() != "cropsim-wofost72-params-1")
    throw std::invalid_argument(label + ": expected format cropsim-wofost72-params-1");
  const auto params = root["params"];
  if (!params || !params.IsMap()) throw std::invalid_argument(label + ": missing params map");
  static const std::set<std::string> confs{"M", "M-sw", "E", "D", "?", "C"};
  LoadedParams out;
  out.id = root["id"] ? root["id"].as<std::string>() : "";
  out.crop_kind = root["crop"] ? root["crop"].as<std::string>() : "";
  out.crop.crop_name = out.crop_kind;
  out.crop.variety = out.id;
  std::set<std::string> seen;
  for (const auto& kv : params) {
    const auto name = kv.first.as<std::string>();
    const auto& node = kv.second;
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
    if (pr.conf == "M-sw") {
      if (!node["sha256"] || node["sha256"].as<std::string>().size() != 64 || !valid_msw_src(pr.src))
        throw std::invalid_argument(label + ": [M-sw] parameter '" + name + "' needs src repo@commit:path#key and a 64-hex sha256");
    }
    if (node["page"]) pr.page = node["page"].as<std::string>();
    if (node["sha256"]) pr.sha256 = node["sha256"].as<std::string>();
    if (node["note"]) pr.note = node["note"].as<std::string>();
    seen.insert(name);
    out.provenance.push_back(pr);
    if (name == "CRPNAM") continue;
    std::vector<double> v;
    const auto& val = node["v"];
    if (val.IsSequence()) {
      for (const auto& x : val) v.push_back(x.as<double>());
    } else if (val.IsNull()) {
      // empty table
    } else {
      v.push_back(val.as<double>());
    }
    apply_key(out, name, v);
  }
  if (require_crop)
    for (const auto& k : required_crop_keys())
      if (!seen.count(k)) throw std::invalid_argument(label + ": missing required parameter '" + k + "'");
  if (require_crop && out.crop.idsl >= 2 && (!seen.count("VERNSAT") || !seen.count("VERNBASE") || !seen.count("VERNDVS") || !seen.count("VERNRTB")))
    throw std::invalid_argument(label + ": IDSL >= 2 needs VERNSAT, VERNBASE, VERNDVS and VERNRTB");
  if (require_crop && out.crop.idsl >= 1 && !(out.crop.dlo != out.crop.dlc))
    throw std::invalid_argument(label + ": IDSL >= 1 needs distinct DLO and DLC");
  return out;
}

LoadedParams load_params(const std::string& path) { return parse_params(read_all(path), path); }
LoadedParams load_soil_params(const std::string& path) { return parse_params(read_all(path), path, false); }

void set_param(LoadedParams& p, const std::string& name, const std::vector<double>& value) {
  if (!apply_key(p, name, value)) throw std::invalid_argument("parameter '" + name + "' cannot be overridden");
}

}  // namespace cropsim::yield::wofost
