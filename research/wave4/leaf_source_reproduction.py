"""Reproduce the published Twiggy Red leaf gross-source arithmetic."""

import argparse
import json
import math
from decimal import Decimal, localcontext
from pathlib import Path


FIXTURE = Path(__file__).with_name("leaf_source_reference.json")
INPUT_FIELDS = (
    "absorbed_par_umol_photons_m2_s",
    "active_area_m2",
    "photoperiod_hours",
    "remaining_photosynthesis_fraction",
    "quantum_efficiency_umol_co2_per_umol_photons",
    "convexity",
    "saturation_umol_co2_m2_s",
)
RESULT_FIELDS = (
    "potential_umol_co2_m2_s",
    "adjusted_umol_co2_m2_s",
    "assimilated_co2_umol",
    "assimilated_co2_mg",
    "gross_ch2o_mg",
)
RESPONSE = ("0.06", "0.7", "27")
CO2_MG_PER_UMOL = "0.044010"
CH2O_MG_PER_CO2_MG = "0.682"
SECONDS_PER_HOUR = 3600
ORACLE_DIGITS = 420


def published_equation(inputs):
    """Evaluate the printed subtraction form independently in Decimal."""
    with localcontext() as context:
        context.prec = ORACLE_DIGITS
        light, area, hours, remaining, alpha, theta, saturation = map(Decimal, inputs)
        light_rate = alpha * light
        rate_sum = light_rate + saturation
        if theta == 0:
            potential = light_rate * saturation / rate_sum  # Linear equation at theta=0.
        else:
            discriminant = rate_sum**2 - 4 * theta * light_rate * saturation
            potential = (rate_sum - discriminant.sqrt()) / (2 * theta)
        adjusted = potential * remaining
        # Use the independent mg/mol route to check the factor in the float path.
        umol = adjusted * area * hours * SECONDS_PER_HOUR
        co2_mg = umol * Decimal("0.000001") * Decimal("44010")
        gross = co2_mg * Decimal(CH2O_MG_PER_CO2_MG)
        return potential, adjusted, umol, co2_mg, gross


def scaled_positive_product(label, factors):
    if 0 in factors:
        return 0.0
    fraction = 1.0
    exponent = 0
    for factor in factors:
        factor_fraction, factor_exponent = math.frexp(factor)
        fraction *= factor_fraction
        exponent += factor_exponent
    result = math.ldexp(fraction, exponent)
    if result == 0 or not math.isfinite(result):
        raise OverflowError(f"{label} is outside the nonzero binary64 range")
    return result


def stable_equation(inputs):
    light, area, hours, remaining, alpha, theta, saturation = inputs
    if not all(map(math.isfinite, inputs)):
        raise ValueError("Inputs must be finite")
    if light < 0 or area < 0 or saturation <= 0 or not 0 <= hours <= 24:
        raise ValueError("Light, area, hours or saturation outside its domain")
    if not all(0 <= fraction <= 1 for fraction in (remaining, alpha, theta)):
        raise ValueError("Fractions and quantum efficiency must lie in [0,1]")
    light_rate = scaled_positive_product("alpha times light", (alpha, light))
    low, high = sorted((light_rate, saturation))
    ratio = low / high
    root = math.hypot(1 - ratio, 2 * math.sqrt((1 - theta) * ratio))
    potential = min(low, low / ((1 + ratio + root) / 2))
    if potential == 0 and low != 0:
        raise OverflowError("Potential rate is outside the nonzero binary64 range")
    adjusted = scaled_positive_product("Adjusted rate", (potential, remaining))
    volume = (adjusted, area, hours, SECONDS_PER_HOUR)
    co2_factor = float(CO2_MG_PER_UMOL)
    umol = scaled_positive_product("CO2 umol", volume)
    co2 = scaled_positive_product("CO2 mg", (*volume, co2_factor))
    gross = scaled_positive_product(
        "CH2O mg", (*volume, co2_factor, float(CH2O_MG_PER_CO2_MG))
    )
    return potential, adjusted, umol, co2, gross


def decimal_string(value):
    return format(value, ".43g") if value else "0"


def reference_data():
    def leaf(name, light, area="0.01", hours="16", remaining="1", response=RESPONSE):
        inputs = (light, area, hours, remaining, *response)
        return {
            "id": name,
            "input": dict(zip(INPUT_FIELDS, inputs, strict=True)),
            "expected": dict(zip(
                RESULT_FIELDS, map(decimal_string, published_equation(inputs)), strict=True
            )),
        }

    def budget(name, gross, requested, opening, paid, unpaid, net, available):
        return dict(
            id=name, gross_ch2o_mg=gross, requested_maintenance_ch2o_mg=requested,
            opening_reserve_ch2o_mg=opening, paid_maintenance_ch2o_mg=paid,
            unpaid_maintenance_ch2o_mg=unpaid, net_input_ch2o_mg=net,
            available_before_growth_ch2o_mg=available,
        )

    return {
        "id": "a2_008_leaf_source_v1",
        "provenance": {
            "mapped_response": "diaf024 p. 5 Table 1 and supplement p. 8 Table S2",
            "mapped_equation": "diaf024 p. 6 Eq. 5 and diag030 supplement p. 4 Eq. 8",
            "mapped_conversion": "diaf024 supplement p. 7 and diag030 supplement p. 5",
            "designed_inputs": "Prescribed absorbed PAR, area, light hours and feedback fraction",
            "precision": "Decimal strings rounded to at most 43 significant digits",
        },
        "conversion": {
            "co2_mg_per_umol": CO2_MG_PER_UMOL,
            "ch2o_mg_per_co2_mg": CH2O_MG_PER_CO2_MG,
            "seconds_per_hour": SECONDS_PER_HOUR,
        },
        "leaf_cases": [
            leaf("darkness", "0"),
            leaf("tiny_light", "1e-300"),
            leaf("initial_slope", "1e-12"),
            leaf("low_light", "25"),
            leaf("published_parameters_controlled_light", "200"),
            leaf("high_light", "2000"),
            leaf("saturation_limit", "1e300"),
            leaf("zero_area", "200", area="0"),
            leaf("zero_photoperiod", "200", hours="0"),
            leaf("eight_hours", "200", hours="8"),
            leaf("continuous_light", "200", hours="24"),
            leaf("double_area", "200", area="0.02"),
            leaf("half_remaining", "200", remaining="0.5"),
            leaf("fully_inhibited", "200", remaining="0"),
            leaf("zero_quantum_efficiency", "200", response=("0", "0.7", "27")),
            leaf("zero_convexity", "200", response=("0.06", "0", "27")),
            leaf("unit_convexity_at_kink", "450", response=("0.06", "1", "27")),
            leaf("exact_conversion_control", "1", area="0.01", hours="1",
                 response=("1", "1", "2")),
            leaf("representable_after_scaling", "1e300", area="1e308", hours="1e-8"),
        ],
        "plant_floor_controls": [
            budget("fully_paid", 12, 4, 3, 4, 0, 8, 11),
            budget("exhausted", 4, 4, 3, 4, 0, 0, 3),
            budget("partially_paid", 4, 10, 3, 4, 6, 0, 3),
            budget("dark_with_reserve", 0, 4, 3, 0, 4, 0, 3),
            budget("none_requested", 4, 0, 3, 0, 0, 4, 7),
        ],
    }


def require_close(label, actual, expected, tolerance=2e-13):
    if not math.isclose(actual, expected, rel_tol=tolerance, abs_tol=0.0):
        raise AssertionError(f"{label}: expected {expected}, got {actual}")


def check_leaf_cases(reference):
    results = {}
    for case in reference["leaf_cases"]:
        inputs = tuple(float(case["input"][field]) for field in INPUT_FIELDS)
        actual = stable_equation(inputs)
        for field, value in zip(RESULT_FIELDS, actual, strict=True):
            require_close(f"{case['id']}.{field}", value, float(case["expected"][field]))
        potential, adjusted, umol, co2, gross = actual
        light, area, hours, remaining, alpha, _, saturation = inputs
        require_close("CO2 amount closure", co2, umol * float(CO2_MG_PER_UMOL))
        require_close("CH2O amount closure", gross, co2 * float(CH2O_MG_PER_CO2_MG))
        if not 0 <= adjusted <= potential <= min(alpha * light, saturation):
            raise AssertionError(f"Outside the instantaneous rate bounds: {case['id']}")
        if (area == 0 or hours == 0 or remaining == 0 or light == 0) and gross != 0:
            raise AssertionError(f"Expected no gross source: {case['id']}")
        results[case["id"]] = actual

    baseline = results["published_parameters_controlled_light"][-1]
    for name in ("eight_hours", "half_remaining"):
        require_close(name, results[name][-1], baseline / 2)
    require_close("continuous light", results["continuous_light"][-1], 1.5 * baseline)
    require_close("double area", results["double_area"][-1], 2 * baseline)
    require_close("initial right slope", results["initial_slope"][0] / 1e-12, 0.06)
    require_close("saturation limit", results["saturation_limit"][0], 27)
    require_close("zero convexity", results["zero_convexity"][0], 12 * 27 / 39)
    require_close("unit convexity at kink", results["unit_convexity_at_kink"][0], 27)
    require_close("conversion CO2 umol", results["exact_conversion_control"][2], 36)
    require_close("conversion CO2 mg", results["exact_conversion_control"][3], 1.58436)
    require_close("conversion CH2O mg", results["exact_conversion_control"][4], 1.08053352)

    subnormal_rate = math.ldexp(1.0, -1023)
    potential, adjusted, umol, _, _ = stable_equation((subnormal_rate, 1, 1, 1, 1, 1, 2))
    if potential != subnormal_rate or adjusted != subnormal_rate:
        raise AssertionError("Expected the positive representable subnormal rates")
    require_close("Integrated subnormal rate", umol, subnormal_rate * 3600)

    def patch_gross(light, area):
        return stable_equation((light, area, 16, 1, 0.06, 0.7, 27))[-1]

    require_close("equal light patch sum", baseline, patch_gross(200, 0.004) +
                  patch_gross(200, 0.006))
    if patch_gross(100, 0.005) + patch_gross(300, 0.005) >= baseline:
        raise AssertionError("Averaging different absorbed fluxes changes assimilation")

    control = (200, 0.01, 16, 1, 0.06, 0.7, 27)
    rates = [stable_equation((light, *control[1:]))[0] for light in range(0, 2001)]
    if any(right <= left for left, right in zip(rates, rates[1:])):
        raise AssertionError("Expected strict monotonicity on the interior grid")
    return len(rates)


def check_plant_floor(reference):
    for case in reference["plant_floor_controls"]:
        gross = case["gross_ch2o_mg"]
        requested = case["requested_maintenance_ch2o_mg"]
        opening = case["opening_reserve_ch2o_mg"]
        net = max(0, gross - requested)
        paid = min(gross, requested)
        unpaid = requested - paid
        values = (
            ("paid_maintenance_ch2o_mg", paid), ("unpaid_maintenance_ch2o_mg", unpaid),
            ("net_input_ch2o_mg", net), ("available_before_growth_ch2o_mg", opening + net),
        )
        for field, actual in values:
            require_close(f"{case['id']}.{field}", actual, case[field])
        if gross != paid + net or requested != paid + unpaid:
            raise AssertionError(f"Plant floor closure: {case['id']}")


def check_invalid():
    control = (200, 0.01, 16, 1, 0.06, 0.7, 27)
    invalid = ((0, -1), (1, -1), (2, -1), (2, 25), (3, -1), (3, 1.01),
               (4, -1), (4, 1.01), (5, -1), (5, 1.01), (6, 0), (6, -1))
    invalid += tuple((index, bad) for index in range(len(control))
                     for bad in (float("nan"), float("inf"), float("-inf")))
    for index, value in invalid:
        inputs = list(control)
        inputs[index] = value
        try:
            stable_equation(tuple(inputs))
        except ValueError:
            continue
        raise AssertionError(f"Expected invalid input in {INPUT_FIELDS[index]}: {value}")
    try:
        stable_equation((0, -1, *control[2:]))
    except ValueError:
        pass
    else:
        raise AssertionError("Expected zero-light input to validate the area")
    numeric_failures = (
        (1e300, 1e308, *control[2:]),
        (1e-323, *control[1:]),
        (*control[:3], 1e-323, *control[4:6], 1e-323),
        (*control[:1], 1e-323, 1e-323, *control[3:]),
    )
    for inputs in numeric_failures:
        try:
            stable_equation(inputs)
        except OverflowError:
            continue
        raise AssertionError(f"Expected a numerical range failure: {inputs}")
    return len(invalid) + 1, len(numeric_failures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate the Decimal fixture")
    options = parser.parse_args()
    generated = reference_data()
    if options.write:
        FIXTURE.write_text(json.dumps(generated, indent=2) + "\n", encoding="utf-8", newline="\n")
    reference = json.loads(FIXTURE.read_text(encoding="utf-8"))
    if reference != generated:
        raise AssertionError("Reference fixture differs from independent Decimal regeneration")
    grid_count = check_leaf_cases(reference)
    check_plant_floor(reference)
    invalid_count, range_count = check_invalid()
    print(f"Verified five outputs for {len(reference['leaf_cases'])} leaf cases against "
          f"the {ORACLE_DIGITS}-digit Decimal equation.")
    print(f"Verified {grid_count} monotonic grid points, area/time scaling, patch addition "
          "and nonlinear averaging, conversion, rate bounds and a subnormal-rate control.")
    print(f"Verified {len(reference['plant_floor_controls'])} plant-floor controls, "
          f"{invalid_count} invalid inputs and {range_count} range failures.")


if __name__ == "__main__":
    main()
