"""Check the local A2-008 Eq. 12 internode example as arithmetic only."""

import json
from itertools import pairwise
from math import isclose, isfinite
from pathlib import Path


def check_reference(reference):
    parameters = reference["parameters"]
    maximum = parameters["maximum_mass_mg_structural_dm"]
    peak = parameters["peak_age_degree_days"]
    end = parameters["end_age_degree_days"]

    def mass(age):
        if not 0 <= age <= end:
            raise ValueError(f"Thermal age {age} is outside [0, {end}] degree-days")
        return maximum * (1 + (end - age) / (end - peak)) * (
            age / end
        ) ** (end / (end - peak))

    def increment(start, finish):
        if finish < start:
            raise ValueError("Thermal-age interval is reversed")
        return mass(finish) - mass(start)

    def slope(age):
        # The endpoints use the one-sided derivatives within the closed domain.
        exponent = end / (end - peak)
        return (
            (maximum / end)
            * exponent
            * (exponent + 1)
            * ((end - age) / end)
            * (age / end) ** (exponent - 1)
        )

    maximum_slope_error = 0.0
    for sample in reference["samples"]:
        age = sample["age_degree_days"]
        require_close(f"mass({age})", mass(age), sample["mass_mg_structural_dm"])
        expected_slope = sample["slope_mg_structural_dm_per_degree_day"]
        require_close(f"slope({age})", slope(age), expected_slope)
        if 0 < age < end:
            delta = 0.01  # A differentiation probe in degree-days.
            centered_slope = (mass(age + delta) - mass(age - delta)) / (2 * delta)
            error = abs(centered_slope - expected_slope)
            maximum_slope_error = max(maximum_slope_error, error)
            if error > 2e-8:
                raise AssertionError(f"Centered slope error at {age} degree-days: {error}")

    for sample in reference["increments"]:
        start, finish = sample["interval_degree_days"]
        require_close(f"increment({start}, {finish})", increment(start, finish),
                      sample["mass_change_mg_structural_dm"])

    for sample in reference["unavailable_intervals"]:
        start, finish = sample["interval_degree_days"]
        try:
            increment(start, finish)
        except ValueError:
            continue
        raise AssertionError(f"Interval {start} to {finish} should be unavailable")

    for age in (float("nan"), float("inf"), float("-inf")):
        try:
            mass(age)
        except ValueError:
            continue
        raise AssertionError(f"Nonfinite thermal age {age} should be unavailable")

    ages = [index / 8 for index in range(8 * end + 1)]
    masses = [mass(age) for age in ages]
    if masses[0] != 0 or masses[-1] != maximum:
        raise AssertionError("Mass endpoints are inconsistent")
    if any(not isfinite(value) or value < 0 for value in masses):
        raise AssertionError("Mass must be finite and nonnegative across the grid")
    if any(second <= first for first, second in pairwise(masses)):
        raise AssertionError("Mass must increase across the grid")

    slopes = [slope(age) for age in ages]
    if slopes[0] != 0 or slopes[-1] != 0:
        raise AssertionError("The one-sided endpoint derivatives must be zero")
    if any(not isfinite(value) or value <= 0 for value in slopes[1:-1]):
        raise AssertionError("Slope must be finite and positive in the interior")
    if ages[slopes.index(max(slopes))] != peak or slopes.count(max(slopes)) != 1:
        raise AssertionError("The slope must have its unique grid maximum at the peak age")

    print(f"A2-008 Eq. 12 verified on {len(ages)} thermal-age grid points.")
    print(f"Peak potential slope: {slope(peak):.12f} mg structural DM per degree-day.")
    print(f"Largest centered-slope error: {maximum_slope_error:.3e} mg per degree-day.")
    print(
        f"Verified {len(reference['samples'])} mass/slope pairs, "
        f"{len(reference['increments'])} intervals, "
        f"{len(reference['unavailable_intervals'])} unavailable intervals, "
        "and rejection of 3 nonfinite ages."
    )


def require_close(label, actual, expected):
    if not isclose(actual, expected, rel_tol=5e-14, abs_tol=5e-13):
        raise AssertionError(f"{label}: expected {expected}, got {actual}")


if __name__ == "__main__":
    fixture = Path(__file__).with_name("potential_reference.json")
    check_reference(json.loads(fixture.read_text(encoding="utf-8")))
