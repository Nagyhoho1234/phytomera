"""Parameter-set builders: Righini 2026 Table 4 sets [M] and calibrated sets [C] on top of the Vanthoor 2011 base."""
from __future__ import annotations

import copy

from .common import PARAM_DIR, load_base_params, node, write_param_set

A2030 = "A2-030"
DATASET_ID = "4TU-10.4121/1ab846cb-c590-4220-9da7-f17e2217f96c"

# Righini 2026 Table 4 (A2-030 physical p. 7) and Table 5 (p. 9) [M]
TABLE4 = {
    "red": {"t_base": 5.04, "t_need": 756.0, "c_dev1": -8.44e-8, "c_dev2": 1.62e-8, "t_final": 1588.0,
            "rg_fruit": 0.656, "t_base_24": 15.5, "t_opt1_24": 18.0, "t_opt2_24": 21.0, "t_max_24": 30.5},
    "orange": {"t_base": 4.43, "t_need": 630.0, "c_dev1": -2.66e-8, "c_dev2": 1.39e-8, "t_final": 1323.0,
               "rg_fruit": 0.656, "t_base_24": 16.0, "t_opt1_24": 18.0, "t_opt2_24": 25.0, "t_max_24": 32.0},
}
CULTIVAR = {"red": "F12414", "orange": "F13469B"}
FITTED = ("rg_fruit", "t_sum_final", "t_base_24", "t_opt2_24", "t_max_24")


def righini_nodes(color: str) -> dict:
    """Vanthoor 2011 base + Righini Table 4/5 changes.  Every changed value cites A2-030 and a physical page."""
    _, base = load_base_params()
    t = TABLE4[color]
    n = copy.deepcopy(base)
    cv = CULTIVAR[color]
    n["t_sum_end"] = node(t["t_need"], "degC d", "M", A2030, 7, f"Table 4 T_sum^Need ({cv}); one FGP above T_base; the orange value is not reproducible from Table C1 (map section 6 gap 3)")
    n["c_dev1"] = node(t["c_dev1"], "s-1", "M", A2030, 7, f"Table 4 ({cv}), Fig. C2")
    n["c_dev2"] = node(t["c_dev2"], "s-1 degC-1", "M", A2030, 7, f"Table 4 ({cv}), Fig. C2")
    n["rg_fruit"] = node(t["rg_fruit"], "mg CH2O m-2 s-1", "M", A2030, 7, "Table 4 (best fit on dataset 1, x2 of Vanthoor)")
    for k in ("t_base_24", "t_opt1_24", "t_opt2_24", "t_max_24"):
        n[k] = node(t[k], "degC", "M", A2030, 7, f"Table 4 24 h cardinal temperature ({cv})")
    n["t_sum_final"] = node(t["t_final"], "degC d", "M", A2030, 7, f"Table 4 T_Sum^Final ({cv}); Eqs. 3-6 p. 8")
    n["sla"] = node(1.75e-5, "m2 leaf mg-1 CH2O", "M", A2030, 9, "Table 5: SLA 175 cm2 g-1 DW (both cultivars), eta_c_dm = 1; not listed in Table 4")
    n["lai_max"] = node(2.0, "m2 m-2", "M", A2030, 9, "Table 5 LAI_max chamber runs")
    n["n_plants"] = node(16.2, "plants m-2", "M", A2030, 9, "Table 5 fixed density (stage III)")
    n["h24_from_cardinals"] = node(1, "flag", "D", "A2-030", 19,
                                   "[D] smooth h_Tcan24 rebuilt from the cardinal temperatures (3 %/97 % at each), as Righini Fig. C3 p. 19 implements the trapezoid 'as the product of two smooth switches'")
    n["t_base_dev"] = node(0, "degC", "D", "A2-030", 8,
                           f"[D] Eq. 2 (p. 8) is printed WITHOUT a base temperature, so T_CanSum accumulates T_Can; Table 4 T_base ({t['t_base']}) enters only through c_dev1/c_dev2 (T_base = -c_dev1/c_dev2). Evidence: with T_CanSum0 and a T_CanSum without base, T_CanSum = 0 falls on the measured date of flowering (stage III, Table 2) within 3 d for both cultivars; the base-subtracted reading (t_base_dev = {t['t_base']}) delays it by about 12 days. Disclosed as a sensitivity")
    n["s_tsum_final"] = node(0.05, "degC-1 d-1", "D", "A2-030", 8, "[D] logistic slope of h_Tsum24Final = 1/(1+exp(s (T_Sum - T_Sum^Final))), equal to -s_Tsum_MN (M02 Table 9.2 p. 273) so the switch is 1 before and 0 after; Righini give no smoothing for Eq. 5")
    return n


def calibrated_nodes(color: str, fitted: dict, stage_ids: dict) -> dict:
    """Righini set with the five fitted parameters replaced by [C] values (dataset id + calibration folders)."""
    n = righini_nodes(color)
    cv = CULTIVAR[color]
    src = f"{DATASET_ID} {cv}"
    note_tail = "fitted by seeded differential evolution, research/yield/calibrate; held-out folders never used"
    n["rg_fruit"] = node(fitted["rg_fruit"], "mg CH2O m-2 s-1", "C", src, None, f"folders {stage_ids['stage1']} (stage 1); {note_tail}; Righini 0.656 [M]")
    n["t_sum_final"] = node(fitted["t_sum_final"], "degC d", "C", src, None, f"folders {stage_ids['stage1']} (stage 1); {note_tail}; Righini {TABLE4[color]['t_final']} [M]")
    for k, r in (("t_base_24", "T_Base_24"), ("t_opt2_24", "T_Opt2_24"), ("t_max_24", "T_Max_24")):
        n[k] = node(fitted[k], "degC", "C", src, None, f"folders {stage_ids['stage2']} (stage 2), {r}; {note_tail}; Righini {TABLE4[color][k]} [M]")
    return n


def write_set(name: str, color: str, nodes: dict, header: list[str]) -> str:
    PARAM_DIR.mkdir(parents=True, exist_ok=True)
    return write_param_set(PARAM_DIR / f"{name}.yaml", f"vanthoor2011-dwarf-{CULTIVAR[color].lower()}", header, nodes)
