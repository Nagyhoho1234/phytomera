// Scanner profile defaults with per-parameter provenance. Paper content is data: values below cite the map id
// (literature/addendum/maps/<id>.md) and the physical PDF page.
#include <stdexcept>

#include "cropsim/observe/scanner.hpp"

namespace cropsim::observe {
namespace {
struct Builder {
  Json params = Json::object(), provenance = Json::object();
  void set(const char* key, Json value, const char* prov) {
    params[key] = std::move(value);
    provenance[key] = prov;
  }
};

Builder common() {
  Builder b;
  b.set("type", "grid", "[D] ray-grid (TLS) or profile_sweep (laser line)");
  // Grid geometry.
  b.set("view_count", 1, "[D]");
  b.set("view_azimuth_offset_deg", 0.0, "[D]");
  b.set("view_distance_m", 0.0, "[D] 0 selects max(1.0, 2.5 x plant bounding radius)");
  b.set("view_elevation_deg", 20.0, "[D]");
  b.set("target", "auto", "[D] auto = centre of the plant bounding box");
  b.set("fov_deg", "auto", "[D] auto fits the plant bounding sphere");
  b.set("angular_step_deg", 0.25, "[D]");
  b.set("max_range_m", 30.0, "[D]");
  // Sweep geometry.
  b.set("stand_off_m", 0.1, "[D]");
  b.set("profile_width_m", 0.12, "[D]");
  b.set("profile_spacing_m", 0.004, "[D]");
  b.set("line_spacing_m", 0.004, "[D]");
  b.set("elevations_deg", Json::array({0.0}), "[D]");
  b.set("depth_levels", Json::array({1.0}), "[D]");
  b.set("band_overlap", 0.2, "[D]");
  b.set("reach_m", 0.2, "[D]");
  b.set("spacing_jitter", 0.0, "[D]");
  // Soil.
  b.set("ground_plane", true, "[D] opaque soil disc (organ id 0, class 0) so labels include soil as in Pheno4D");
  b.set("ground_radius_m", 0.0, "[D] 0 selects max(0.12, plant horizontal radius)");
  // Sensor error model.
  b.set("range_noise_m", 0.0, "[D]");
  b.set("range_noise_per_m", 0.0, "[D]");
  b.set("incidence_noise", false, "[D]");
  b.set("dropout", 0.0, "[D]");
  b.set("grazing_start_deg", 90.0, "[D]");
  b.set("grazing_end_deg", 90.0, "[D]");
  b.set("min_intensity", 0.0, "[D]");
  b.set("beam_divergence_mrad", 0.0, "[D]");
  b.set("beam_exit_diameter_m", 0.0, "[D]");
  b.set("mixed_pixel_gap_m", 0.01, "[D]");
  // Multi-view registration.
  b.set("pose_error_translation_m", 0.0, "[D]");
  b.set("pose_error_rotation_deg", 0.0, "[D]");
  b.set("icp_enabled", false, "[D]");
  b.set("icp_iterations", 30, "[D]");
  b.set("icp_max_pair_dist_m", 0.03, "[D]");
  b.set("icp_sample_stride", 4, "[D]");
  b.set("max_points", 0, "[D] 0 = unlimited; otherwise a deterministic uniform thinning cap");
  // Part labels (A5.2, D1).
  b.set("part_labels", false, "[D] true reports petiole (16) / rachis (17) triangles of tomato leaves as their own class; off keeps the leaf class");
  // Scale-aware sampling rule (A5.3, D3). Off by default so existing configs reproduce.
  b.set("spacing_rule", "fixed", "[D] fixed = the spacing keys below; voxel_fraction = spacing_fraction x spacing_voxel_normalised x spacing_crop_radius_h x H");
  b.set("spacing_fraction", 0.5, "[E] Nyquist-Shannon half-sampling: at least two returns across the consumer voxel edge; sampling theory, no mapped sensor paper states it");
  b.set("spacing_voxel_normalised", 0.012, "[D] consumer voxel edge in normalised units (tools/ml/common.py VOXEL)");
  b.set("spacing_crop_radius_h", 1.2, "[D] normalisation unit length in plant heights (tools/ml/common.py RADIUS_H)");
  b.set("spacing_min_m", 0.0, "[D] sensor floor for sweep spacing; 0 = none");
  b.set("angular_step_min_deg", 0.0, "[D] sensor floor for the grid angular step; 0 = none");
  b.set("ray_budget", 0, "[D] 0 = unlimited; otherwise both spacings are coarsened uniformly until the estimated ray count fits");
  // Scene realism (A5.3, D5). Off by default.
  b.set("ground_radius_h", 0.0, "[D] 0 = off; else the soil disc radius is at least this many plant heights (1.8 = 1.5 x the normalisation crop radius 1.2 H)");
  b.set("ground_sweep_radius_h", 0.0, "[D] 0 = off; sweep scanners add a top-down soil pass out to this many plant heights");
  b.set("soil_extent", "disc", "[D] disc = soil radius from ground_radius_h (scales with plant height); pot = per-sample pot radius drawn from pot_rim_radius_m, independent of plant height, sweep limited to the pot (A5 amendment 2026-12-04, DATASET_V2_GAP_DIAGNOSIS F3); Pheno4D plants grow in pots (P01 p6, p15)");
  b.set("pot_rim_probability", 0.0, "[D] probability that a pot rim (class 19) is present; drawn per sample from the observation seed");
  b.set("pot_rim_radius_m", Json::array({0.05, 0.10}), "[E] pot rim radius range; Pheno4D plants grow in pots (P01 p15) but no pot size is reported");
  b.set("pot_rim_wall_height_m", 0.02, "[E] rim height above the soil plane");
  b.set("pot_rim_width_m", 0.006, "[E] rim lip width");
  b.set("pole_probability", 0.0, "[D] probability that a vertical support pole (class 18) is present; drawn per sample");
  b.set("pole_offset_m", Json::array({0.025, 0.06}), "[E] horizontal pole offset from the plant axis; TomatoWUR scenes contain a pole (P02 p9) without dimensions");
  b.set("pole_radius_m", 0.006, "[E] round stake radius");
  b.set("pole_height_h", 1.1, "[D] pole height in plant heights");
  // Scanner domain randomisation (A5.3, D6). Ranges [D]; log-uniform for scales; every draw is recorded per sample.
  b.set("randomise", false, "[D] per-sample draws from the observation seed; recorded in scan_report.randomisation");
  b.set("randomise_spacing_scale", Json::array({0.5, 2.0}), "[D] multiplies the sampling spacing");
  b.set("randomise_range_noise_scale", Json::array({0.5, 2.0}), "[D] multiplies range_noise_m");
  b.set("randomise_pose_scale", Json::array({0.5, 2.0}), "[D] multiplies the pose errors");
  b.set("randomise_dropout", Json::array({0.0, 0.05}), "[E] random return loss range");
  b.set("randomise_grazing_start_deg", Json::array({65.0, 80.0}), "[E] grazing-angle fade start range");
  b.set("randomise_grazing_end_deg", Json::array({85.0, 89.5}), "[E] grazing-angle fade end range");
  b.set("randomise_views", Json::array({2, 4}), "[D] view count (grid) or elevation passes (sweep)");
  return b;
}

Builder tls_reference() {
  auto b = common();
  b.set("view_count", 1, "[D] single ideal first-hit view");
  b.set("view_elevation_deg", 20.0, "[D]");
  b.set("ground_plane", true, "[D]");
  return b;
}

Builder tls_field() {
  auto b = common();
  b.set("view_count", 3, "[M] L11 p3: 3 scan positions 120 deg apart in azimuth");
  b.set("view_azimuth_offset_deg", 0.0, "[D]");
  b.set("view_elevation_deg", 15.0, "[E] L11 p3 reports a near-horizontal beam (zenith 94+-13 deg); elevation chosen by us");
  b.set("angular_step_deg", 0.2, "[D] L11 p3 reports ~2 mm point spacing at ~5 m (0.023 deg, derived); coarsened ~9x for tractability");
  b.set("range_noise_m", 0.001, "[E] L11 p3 range resolution ~1 mm used as the Gaussian sigma (interpretation)");
  b.set("range_noise_per_m", 0.0, "[?] distance dependence of the noise is not reported; L01 p16 only states per-scanner Normal ranging error");
  b.set("incidence_noise", true, "[E] sigma grows as 1/cos(incidence), capped at 5x; standard triangulation/ToF behaviour, not from a mapped page");
  b.set("dropout", 0.02, "[E] random return loss; no mapped value");
  b.set("grazing_start_deg", 70.0, "[E] returns fade out toward grazing incidence; no mapped value");
  b.set("grazing_end_deg", 88.0, "[E]");
  b.set("min_intensity", 0.004, "[E] detection threshold on intensity 0.45 cos/range^2 (reference intensity model of the legacy scanner)");
  b.set("beam_divergence_mrad", 0.3, "[M] L01 p12 example beam divergence 0.3 mrad (illustrative value in HELIOS++ Fig. 6)");
  b.set("beam_exit_diameter_m", 0.003, "[E] no mapped value");
  b.set("mixed_pixel_gap_m", 0.01, "[E]");
  b.set("pose_error_translation_m", 0.01, "[E] initial registration offset before ICP (hand-placed positions without targets); no mapped value");
  b.set("pose_error_rotation_deg", 0.3, "[E]");
  b.set("icp_enabled", true, "[M] L11 p3: positions co-registered by ICP (Besl and McKay)");
  b.set("icp_iterations", 30, "[D]");
  b.set("icp_max_pair_dist_m", 0.015, "[D]");
  b.set("icp_sample_stride", 1, "[D]");
  b.set("angular_step_min_deg", 0.023, "[M] L11 p3: ~2 mm spacing at ~5 m = 0.023 deg is the sensor floor for the sampling rule (derived)");
  return b;
}

Builder triangulation() {
  auto b = common();
  b.set("type", "profile_sweep", "[M] P01 p5-6: laser line (light-section) scanner moved around the plant");
  b.set("stand_off_m", 0.1, "[M] P01 p6: mean measuring distance 100 mm");
  b.set("profile_width_m", 0.116, "[E] P01 p6: line width 93-140 mm depending on distance; midpoint used");
  b.set("nominal_points_per_profile", 7640, "[M] P01 p6: up to 7640 points per profile (informational; simulated line spacing is coarser)");
  b.set("profile_rate_hz", 60, "[M] P01 p6: up to 60 profiles/s (informational)");
  b.set("line_spacing_m", 0.005, "[D] P01 p6 derived along-line spacing 0.012-0.018 mm; coarsened ~300x so a labelled cloud stays 1e4-1e5 points");
  b.set("profile_spacing_m", 0.006, "[D] sweep step; real hand-guided sweeps give inhomogeneous density (P01 p6-7)");
  b.set("spacing_jitter", 0.5, "[E] P01 p6-7 reports inhomogeneous point density from hand-guided sweeps; jitter amplitude chosen by us");
  b.set("elevations_deg", Json::array({0.0, 45.0, 80.0}), "[M] P01 p5-6: scanner moved from different positions and angles (angles chosen by us)");
  b.set("depth_levels", Json::array({1.0, 0.55}), "[E] sweeps reach inside the canopy, not only its outer envelope");
  b.set("reach_m", 0.2, "[E] usable range beyond the stand-off; arm volume radius 1.4 m (P01 p6) is not the limit");
  b.set("band_overlap", 0.25, "[E]");
  b.set("range_noise_m", 0.000012, "[M] P01 p6: profile measurement error 0.012 mm (used as Gaussian sigma)");
  b.set("range_noise_per_m", 0.0, "[?]");
  b.set("incidence_noise", true, "[E] sigma grows as 1/cos(incidence), capped at 5x");
  b.set("dropout", 0.01, "[E] residual occlusion/specular holes (P01 p6 notes remaining gaps); no value");
  b.set("grazing_start_deg", 75.0, "[E]");
  b.set("grazing_end_deg", 89.0, "[E]");
  b.set("min_intensity", 0.0, "[D]");
  b.set("beam_exit_diameter_m", 0.0004, "[E] laser spot size is not reported in P01");
  b.set("mixed_pixel_gap_m", 0.002, "[E]");
  b.set("pose_error_translation_m", 0.000045, "[M] P01 p6: arm tip accuracy 45 um (per-sweep pose offset)");
  b.set("pose_error_rotation_deg", 0.002, "[E]");
  b.set("icp_enabled", false, "[M] P01 p5: arm pose registers profiles in the arm frame; no ICP between sweeps");
  b.set("ground_plane", true, "[M] P01 p6: clouds still contain pot and soil");
  b.set("spacing_min_m", 0.000012, "[M] P01 p6: along-line point spacing 0.012-0.018 mm is the sensor floor for the sampling rule");
  return b;
}
}  // namespace

std::vector<std::string> profile_names() {
  return {"tls_reference", "tls_field_registered", "triangulation_pheno4d"};
}

Json resolve_scanner(const Json& scanner) {
  if (!scanner.is_object()) throw std::invalid_argument("scanner must be a JSON object");
  const std::string name = scanner.value("profile", std::string("tls_reference"));
  Builder b = name == "tls_reference"          ? tls_reference()
              : name == "tls_field_registered" ? tls_field()
              : name == "triangulation_pheno4d" ? triangulation()
                                               : throw std::invalid_argument("unknown scanner profile: " + name);
  for (const auto& [key, value] : scanner.items()) {
    if (key == "profile" || key == "id" || key == "observation_seed" || key == "provenance") continue;
    if (key == "positions") {
      b.params["positions"] = value;
      b.provenance["positions"] = "[D] user-supplied";
      continue;
    }
    if (!b.params.contains(key) && key != "target")
      throw std::invalid_argument("unknown scanner parameter: " + key);
    b.params[key] = value;
    b.provenance[key] = "[D] user-supplied";
  }
  Json out{{"profile", name}, {"params", b.params}, {"provenance", b.provenance}};
  if (scanner.contains("id")) out["id"] = scanner.at("id");
  if (scanner.contains("observation_seed")) out["observation_seed"] = scanner.at("observation_seed");
  return out;
}
}  // namespace cropsim::observe
