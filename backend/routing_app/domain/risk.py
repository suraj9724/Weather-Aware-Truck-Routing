from __future__ import annotations

from .models import Assessment, Risk


def classify_wind(mph: float) -> Risk:
    if mph < 25:
        return Risk.LOW
    if mph < 35:
        return Risk.MODERATE
    if mph < 45:
        return Risk.HIGH
    if mph < 55:
        return Risk.SEVERE
    return Risk.NO_TRAVEL


def classify_rain(in_hr: float) -> Risk:
    if in_hr < 0.10:
        return Risk.LOW
    if in_hr < 0.25:
        return Risk.MODERATE
    if in_hr < 0.50:
        return Risk.HIGH
    if in_hr <= 1.00:
        return Risk.SEVERE
    return Risk.NO_TRAVEL


def classify_snow(in_hr: float) -> Risk:
    if in_hr < 0.5:
        return Risk.LOW
    if in_hr < 1.0:
        return Risk.MODERATE
    if in_hr < 2.0:
        return Risk.HIGH
    if in_hr <= 3.0:
        return Risk.SEVERE
    return Risk.NO_TRAVEL


def apply_load_rules(base: Risk, wind_mph: float, load_lbs: float) -> Risk:
    """Apply load-weight wind floors; never lowers an existing risk level."""
    floor = Risk.LOW
    if wind_mph >= 55:
        floor = Risk.NO_TRAVEL
    elif 45 <= wind_mph < 55 and load_lbs > 30_000:
        floor = Risk.NO_TRAVEL
    elif 35 <= wind_mph < 45 and load_lbs > 40_000:
        floor = Risk.SEVERE
    return max(base, floor)


def assess(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_lbs: float,
) -> Assessment:
    wind_risk = classify_wind(wind_mph)
    rain_risk = classify_rain(rain_in_hr)
    snow_risk = classify_snow(snow_in_hr)

    base = max(wind_risk, rain_risk, snow_risk)
    level = apply_load_rules(base, wind_mph, load_lbs)

    reasons: list[str] = []
    if 45 <= wind_mph < 55 and load_lbs > 30_000:
        reasons.append(
            f"Wind {wind_mph:g} mph with {load_lbs:,.0f} lb load: No Travel"
        )
    elif 35 <= wind_mph < 45 and load_lbs > 40_000:
        reasons.append(
            f"Wind {wind_mph:g} mph with {load_lbs:,.0f} lb load: Severe"
        )
    elif wind_risk > Risk.LOW:
        reasons.append(f"Wind {wind_mph:g} mph: {wind_risk.display_name}")

    if rain_risk > Risk.LOW:
        reasons.append(f"Rain {rain_in_hr:.2f} in/hr: {rain_risk.display_name}")

    if snow_risk > Risk.LOW:
        reasons.append(f"Snow {snow_in_hr:.1f} in/hr: {snow_risk.display_name}")

    return Assessment(
        level=level,
        wind=wind_risk,
        rain=rain_risk,
        snow=snow_risk,
        reasons=reasons,
    )
